"""Metrics (proposal §2 Metrics, §5 Analysis).

A0: share of drafts correct. F: share of wrong drafts fixed. B: share of
correct drafts broken. Eq. 1: A = A0 + (1 - A0) F - A0 B.
Outcomes may be fractional (seed-averaged per problem).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from math import comb

import numpy as np


@dataclass
class FixBreak:
    n: int
    a0: float
    a: float
    fix_rate: float
    break_rate: float
    n_wrong: int
    n_right: int

    def as_dict(self) -> dict:
        return asdict(self)


def fix_break(before: np.ndarray, after: np.ndarray) -> FixBreak:
    """before: 0/1 draft correctness. after: correctness after editing, in [0, 1]
    (fractional when averaged over seeds)."""
    before = np.asarray(before, dtype=float)
    after = np.asarray(after, dtype=float)
    assert before.shape == after.shape
    wrong, right = before == 0, before == 1
    f = float(after[wrong].mean()) if wrong.any() else float("nan")
    b = float((1 - after[right]).mean()) if right.any() else float("nan")
    return FixBreak(len(before), float(before.mean()), float(after.mean()), f, b,
                    int(wrong.sum()), int(right.sum()))


def check_eq1(fb: FixBreak, tol: float = 1e-9) -> bool:
    if np.isnan(fb.fix_rate) or np.isnan(fb.break_rate):
        return True
    return abs(fb.a - (fb.a0 + (1 - fb.a0) * fb.fix_rate - fb.a0 * fb.break_rate)) < tol


def bootstrap_ci(values: np.ndarray, n_boot: int = 2000, alpha: float = 0.05, seed: int = 0) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    values = np.asarray(values, dtype=float)
    idx = rng.integers(0, len(values), size=(n_boot, len(values)))
    means = values[idx].mean(axis=1)
    return float(np.quantile(means, alpha / 2)), float(np.quantile(means, 1 - alpha / 2))


def mcnemar_exact(a_correct: np.ndarray, b_correct: np.ndarray) -> dict:
    """Paired exact McNemar test on 0/1 outcomes (round seed averages first)."""
    a = np.asarray(a_correct).round().astype(int)
    b = np.asarray(b_correct).round().astype(int)
    n01 = int(((a == 0) & (b == 1)).sum())
    n10 = int(((a == 1) & (b == 0)).sum())
    n = n01 + n10
    if n == 0:
        return {"n01": 0, "n10": 0, "p": 1.0}
    k = min(n01, n10)
    p = min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)
    return {"n01": n01, "n10": n10, "p": p}
