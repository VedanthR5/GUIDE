"""Masking rules (proposal §4 "Main method" and "Budget control").

Every rule maps per-token scores in [0, 1] to a mask over the draft.
Hard rules return a boolean array. Soft returns blend strengths p_i in [0, 1].

SpecRef's extra masking ("expansion") is applied by `specref_expand` and counts
toward the budget, so all rules are compared at the same final masked share rho.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np

MATH_CHARS = set("0123456789+-*/=×÷%$.")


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
    without replacement with probability proportional to p_i.
    """
    n = len(scores)
    n_mask = min(n_mask, n)
    m = np.zeros(n, dtype=bool)
    if n_mask == 0:
        return m
    if rule == "graded":
        p = graded_probs(scores, tau_lo, w) + 1e-9
        idx = rng.choice(n, size=n_mask, replace=False, p=p / p.sum())
    else:
        idx = np.argsort(-scores, kind="stable")[:n_mask]
    m[idx] = True
    return m


def specref_expand(mask: np.ndarray, token_texts: Sequence[str], window: int = 2,
                   position_cutoff: int | None = 150) -> np.ndarray:
    """SpecRef's fixed rules: +/- `window` tokens around math characters, and
    everything after `position_cutoff`. Set position_cutoff=None to disable."""
    out = mask.copy()
    n = len(mask)
    for i, t in enumerate(token_texts):
        if any(c in MATH_CHARS for c in t):
            out[max(0, i - window): min(n, i + window + 1)] = True
    if position_cutoff is not None and n > position_cutoff:
        out[position_cutoff:] = True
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
