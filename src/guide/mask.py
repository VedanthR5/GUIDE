"""Masking rules (proposal §4 "Main method" and "Budget control").

Every rule maps per-token scores in [0, 1] to a mask over the draft.
Hard rules return a boolean array. Soft returns blend strengths p_i in [0, 1].

SpecRef's fixed rules ("expansion": +/-2 tokens around math characters, and every
token past position 150) are applied by `specref_expand` and count toward the
budget. Rules are compared in two arenas (docs/protocol.md rule 2): selective math
(fixed rules off, every token a candidate) and all math hidden (fixed rules on, the
rule chooses only among the remaining tokens, `choose_from: non_math`).
"""
from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np

# SpecRef's paper says "numeric or math-operator characters" and its code is not public.
# Default: digits and operators. "with_punct" adds . $ % as a sensitivity check.
MATH_CHAR_SETS = {
    "strict": frozenset("0123456789+-*/=×÷"),
    "with_punct": frozenset("0123456789+-*/=×÷.$%"),
}
MATH_CHARS = MATH_CHAR_SETS["strict"]


def topk(scores: np.ndarray, k_frac: float) -> np.ndarray:
    """Mask the highest k fraction of tokens (SpecRef uses k=0.6)."""
    n = len(scores)
    m = np.zeros(n, dtype=bool)
    n_mask = int(round(k_frac * n))
    if n_mask > 0:
        m[np.argsort(-scores, kind="stable")[:n_mask]] = True
    return m


def thresh(scores: np.ndarray, tau: float) -> np.ndarray:
    return scores > tau


def graded_probs(scores: np.ndarray, tau_lo: float, w: float) -> np.ndarray:
    """Eq. 2: p_i = clip((s_i - tau_lo) / w, 0, 1)."""
    return np.clip((scores - tau_lo) / w, 0.0, 1.0)


def graded(scores: np.ndarray, tau_lo: float, w: float, rng: np.random.Generator) -> np.ndarray:
    return rng.random(len(scores)) < graded_probs(scores, tau_lo, w)


def soft(scores: np.ndarray, tau_lo: float, w: float) -> np.ndarray:
    """Blend strengths for Soft: LLaDA gets (1-p) e(d_i) + p e([M])."""
    return graded_probs(scores, tau_lo, w)


def random_mask(n: int, frac: float, rng: np.random.Generator) -> np.ndarray:
    m = np.zeros(n, dtype=bool)
    k = int(round(frac * n))
    if k > 0:
        m[rng.choice(n, size=k, replace=False)] = True
    return m


def fixed_count(scores: np.ndarray, n_mask: int, rule: str, rng: np.random.Generator,
                tau_lo: float = 0.0, w: float = 1.0) -> np.ndarray:
    """Fixed-count control: hide exactly n_mask tokens per draft (SpecRef's n_i).

    TopK/Thresh take the n_mask highest scores. Graded samples n_mask tokens
    without replacement with probability proportional to p_i. Random picks n_mask
    tokens uniformly.
    """
    n = len(scores)
    n_mask = min(n_mask, n)
    m = np.zeros(n, dtype=bool)
    if n_mask == 0:
        return m
    if rule == "graded":
        p = graded_probs(scores, tau_lo, w) + 1e-9
        idx = rng.choice(n, size=n_mask, replace=False, p=p / p.sum())
    elif rule == "random":
        idx = rng.choice(n, size=n_mask, replace=False)
    else:
        idx = np.argsort(-scores, kind="stable")[:n_mask]
    m[idx] = True
    return m


def specref_expand(mask: np.ndarray, token_texts: Sequence[str], window: int = 2,
                   position_cutoff: int | None = 150, math: bool = True,
                   math_chars: frozenset[str] | set[str] | None = None) -> np.ndarray:
    """SpecRef's fixed rules: +/- `window` tokens around math characters (if `math`),
    and everything after `position_cutoff` (None disables it)."""
    chars = MATH_CHARS if math_chars is None else math_chars
    out = mask.copy()
    n = len(mask)
    if math:
        for i, t in enumerate(token_texts):
            if any(c in chars for c in t):
                out[max(0, i - window): min(n, i + window + 1)] = True
    if position_cutoff is not None and n > position_cutoff:
        out[position_cutoff:] = True
    return out


def share_breakdown(scores: np.ndarray, token_texts: Sequence[str], k: float = 0.6, window: int = 2,
                    position_cutoff: int = 150) -> dict[str, float]:
    """Share of one draft hidden by each part of SpecRef's mask, alone and combined."""
    n = len(scores)
    zero = np.zeros(n, dtype=bool)
    top = topk(scores, k)
    strict, punct = MATH_CHAR_SETS["strict"], MATH_CHAR_SETS["with_punct"]
    math_s = specref_expand(zero, token_texts, window, None, math_chars=strict)
    math_p = specref_expand(zero, token_texts, window, None, math_chars=punct)
    tail = specref_expand(zero, token_texts, window, position_cutoff, math=False)
    free = ~(math_s | tail)
    parts = {"topk_alone": top, "math_window": math_s, "math_window_with_punct": math_p, "tail": tail,
             "fixed_rules": math_s | tail, "fixed_rules_with_punct": math_p | tail,
             "specref": top | math_s | tail, "specref_with_punct": top | math_p | tail}
    out = {name: float(m.mean()) if n else 0.0 for name, m in parts.items()}
    # Share of the tokens the fixed rules leave visible that SpecRef's TopK hides (rho_free for SpecRef).
    out["specref_share_of_free"] = float(top[free].mean()) if free.any() else 0.0
    out["free_tokens"] = float(free.mean()) if n else 0.0
    return out


def masked_share(masks: Sequence[np.ndarray]) -> float:
    """Mean fraction hidden across drafts. Works for bool masks and Soft strengths."""
    return float(np.mean([np.asarray(m, dtype=float).mean() if len(m) else 0.0 for m in masks]))


def bisect_param(share_of: Callable[[float], float], target: float, lo: float, hi: float,
                 increasing: bool, iters: int = 40, tol: float = 1e-3) -> float:
    """Find a rule parameter so the mean masked share hits `target` on dev.

    share_of(param) -> mean masked share. `increasing` says whether a larger
    param hides more (True for k, False for tau and tau_lo).
    """
    a, b = lo, hi
    mid = (a + b) / 2
    for _ in range(iters):
        mid = (a + b) / 2
        s = share_of(mid)
        if abs(s - target) <= tol:
            return mid
        if (s < target) == increasing:
            a = mid
        else:
            b = mid
    return mid
