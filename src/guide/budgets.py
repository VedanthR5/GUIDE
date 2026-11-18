"""Matched budgets: calibrate each rule's parameter on dev drafts, then reuse it frozen.

A config sets `target_share` and writes `auto` for the rule parameter it should tune
(k for TopK, tau for Thresh, tau_lo for Graded and Soft, frac for Random).
`scripts/calibrate_budgets.py` bisects that parameter on cached dev drafts so the mean
masked share hits the target, and writes configs/budgets_dev.yaml. The refine stage reads
the value from there, so dev and later test runs use the same frozen parameter.

Shares are expectations, so calibration is deterministic: Graded and Soft use the mean of
p_i, TopK and Random the per-draft counts they would hide. In the selective-math arena the
share is over all draft tokens. In the all-math-hidden arena it is over the tokens SpecRef's
fixed rules leave visible (rho_free), averaged over drafts that have any.
"""
from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import yaml

from . import mask as M

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FILE = ROOT / "configs" / "budgets_dev.yaml"

# rule -> (parameter, search range, does a larger value hide more?)
TUNED = {"topk": ("k", (0.0, 1.0), True), "thresh": ("tau", (0.0, 1.0), False),
         "graded": ("tau_lo", (-1.0, 1.0), False), "soft": ("tau_lo", (-1.0, 1.0), False),
         "random": ("frac", (0.0, 1.0), True)}


def arena(rule: dict) -> str:
    return "non_math" if rule.get("choose_from", "all") == "non_math" else "selective"


def budget_key(rule: dict, target) -> str:
    t = target if isinstance(target, str) else f"{float(target):.2f}"
    return f"{arena(rule)}/{rule['name']}/{t}"


def needs_calibration(cfg: dict) -> bool:
    return any(v == "auto" for v in cfg.get("mask", {}).values())


def resolve(cfg: dict, path: Path | str | None = None) -> dict:
    """Return the mask block with `auto` replaced by the calibrated value (unchanged if none)."""
    rule = dict(cfg["mask"])
    autos = [k for k, v in rule.items() if v == "auto"]
    if not autos:
        return rule
    target = cfg.get("target_share")
    if target is None:
        raise ValueError(f"{cfg.get('run_name')}: an `auto` parameter needs target_share")
    path = Path(path) if path else DEFAULT_FILE
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing. Run `python scripts/calibrate_budgets.py` on the dev drafts first.")
    table = yaml.safe_load(path.read_text()) or {}
    data = cfg.get("data", {})
    if data.get("split") == "dev" and data.get("cache_tag") != table.get("meta", {}).get("cache_tag"):
        raise ValueError(f"{path} was calibrated with a different dev cache tag. "
                         "Rerun `python scripts/calibrate_budgets.py`.")
    key = budget_key(rule, target)
    if key not in table:
        raise KeyError(f"{key} is not in {path}. Rerun `python scripts/calibrate_budgets.py`.")
    for k in autos:
        rule[k] = table[key][k]
    return rule


class Draft:
    """One draft prepared for calibration: transferred scores and LLaDA token texts."""

    def __init__(self, scores: np.ndarray, texts: Sequence[str]):
        self.scores = np.asarray(scores, dtype=float)
        self.texts = list(texts)

    def candidates(self, rule: dict) -> np.ndarray:
        n = len(self.scores)
        if arena(rule) == "selective":
            return np.arange(n)
        fixed = M.specref_expand(np.zeros(n, dtype=bool), self.texts, window=rule.get("window", 2),
                                 position_cutoff=rule.get("position_cutoff", 150), math=rule.get("math_expand", True),
                                 math_chars=M.MATH_CHAR_SETS[rule.get("math_chars", "strict")])
        return np.flatnonzero(~fixed)


def expected_hidden(name: str, s: np.ndarray, param: float, w: float) -> float:
    """Expected number of candidate tokens a rule hides."""
    if name == "topk":
        return float(M.topk(s, param).sum())
    if name == "thresh":
        return float(M.thresh(s, param).sum())
    if name in {"graded", "soft"}:
        return float(M.graded_probs(s, param, w).sum())
    if name == "random":
        return float(round(param * len(s)))
    raise ValueError(f"rule {name} has no tuned parameter")


def mean_share(drafts: Sequence[Draft], rule: dict, param: float) -> float:
    shares = []
    for d in drafts:
        c = d.candidates(rule)
        if len(c) == 0:
            continue
        shares.append(expected_hidden(rule["name"], d.scores[c], param, rule.get("w", 1.0)) / len(c))
    return float(np.mean(shares)) if shares else 0.0


def specref_target(drafts: Sequence[Draft], rule: dict) -> float:
    """rho_SpecRef (selective) or rho_free,SpecRef (all math hidden) on these drafts."""
    key = "specref_share_of_free" if arena(rule) == "non_math" else "specref"
    vals = [M.share_breakdown(d.scores, d.texts)[key] for d in drafts
            if arena(rule) == "selective" or len(d.candidates(rule))]
    return float(np.mean(vals))


def calibrate(drafts: Sequence[Draft], rule: dict, target) -> dict:
    """Bisect the rule's parameter so the mean expected share hits the target."""
    name = rule["name"]
    if name not in TUNED:
        raise ValueError(f"rule {name} has no tuned parameter")
    param, (lo, hi), increasing = TUNED[name]
    goal = specref_target(drafts, rule) if target == "specref" else float(target)
    value = M.bisect_param(lambda p: mean_share(drafts, rule, p), goal, lo, hi, increasing)
    return {param: round(float(value), 6), "target": round(goal, 6),
            "achieved": round(mean_share(drafts, rule, value), 6)}
