"""Line-localization metrics for comparing error finders on the same human-labeled drafts.

A finder's output for one draft is the list of line IDs it flags, in draft order, or None when the
finder has no prediction for that draft. Its decision is the first flagged line.
"""

from __future__ import annotations

from math import sqrt

import numpy as np

from .evaluate import bootstrap_ci, mcnemar_exact


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """95% Wilson score interval for k successes in n trials, or None when n is 0."""
    if n == 0:
        return None
    p = k / n
    denominator = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denominator
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return max(0.0, center - half), min(1.0, center + half)


def _fraction(k: int, n: int) -> dict:
    return {"numerator": k, "denominator": n, "rate": k / n if n else None, "wilson_ci95": wilson(k, n)}


def threshold_flags(scores: list[tuple[str, float]], threshold: float) -> list[str]:
    """Lines whose score is strictly above the threshold, in draft order."""
    return [line for line, score in scores if score > threshold]


def calibrate_threshold(draft_maxima: list[float], target_rate: float) -> float:
    """Smallest observed cutoff at which at most target_rate of drafts have any line above it."""
    if not draft_maxima or not 0 <= target_rate < 1:
        raise ValueError("Calibration needs drafts and a target fire rate in [0, 1)")
    ordered = sorted(draft_maxima, reverse=True)
    allowed = int(target_rate * len(ordered) + 1e-9)
    return float(ordered[allowed])


def localization_metrics(cases: list[dict], method: str) -> dict:
    """Exact first-error detection, coverage, timing and false alarms for one finder."""
    used = [case for case in cases if case["predictions"].get(method) is not None]
    counts = dict.fromkeys(("exact", "catch", "at_or_before", "early", "silent", "localized", "clean",
                            "clean_fire", "correct_lines", "correct_flags", "unloc", "unloc_fire",
                            "extraction", "extraction_fire", "flagged"), 0)
    for case in used:
        flagged = case["predictions"][method]
        lines = case["lines"]
        status = case["gold"]["status"]
        counts["flagged"] += len(flagged)
        if status == "localized":
            first = case["gold"]["first_wrong_line_id"]
            index = lines.index(first)
            counts["localized"] += 1
            counts["catch"] += first in flagged
            counts["correct_lines"] += index
            counts["correct_flags"] += sum(line in flagged for line in lines[:index])
            if not flagged:
                counts["silent"] += 1
                continue
            position = lines.index(flagged[0])
            counts["exact"] += position == index
            counts["at_or_before"] += position <= index
            counts["early"] += position < index
        elif status == "no_error":
            counts["clean"] += 1
            counts["clean_fire"] += bool(flagged)
            counts["correct_lines"] += len(lines)
            counts["correct_flags"] += sum(line in flagged for line in lines)
        elif status == "unlocalizable":
            counts["unloc"] += 1
            counts["unloc_fire"] += bool(flagged)
        elif status == "extraction_only":
            counts["extraction"] += 1
            counts["extraction_fire"] += bool(flagged)
    localized = counts["localized"]
    return {
        "n": len(used),
        "exact_first": _fraction(counts["exact"], localized),
        "catch": _fraction(counts["catch"], localized),
        "at_or_before": _fraction(counts["at_or_before"], localized),
        "early": _fraction(counts["early"], localized),
        "silent_on_localized": _fraction(counts["silent"], localized),
        "clean_draft_fire": _fraction(counts["clean_fire"], counts["clean"]),
        "verified_correct_line_flag": _fraction(counts["correct_flags"], counts["correct_lines"]),
        "unlocalizable_fire": _fraction(counts["unloc_fire"], counts["unloc"]),
        "extraction_only_fire": _fraction(counts["extraction_fire"], counts["extraction"]),
        "flagged_lines_per_draft": counts["flagged"] / len(used) if used else None,
    }


def paired_exact(cases: list[dict], a: str, b: str) -> dict:
    """Paired exact first-error detection of two finders on localized drafts both cover."""
    both = [case for case in cases if case["gold"]["status"] == "localized"
            and case["predictions"].get(a) is not None and case["predictions"].get(b) is not None]

    def exact(case, method):
        flagged = case["predictions"][method]
        return float(bool(flagged) and flagged[0] == case["gold"]["first_wrong_line_id"])

    x = np.array([exact(case, a) for case in both])
    y = np.array([exact(case, b) for case in both])
    test = mcnemar_exact(x, y)
    return {
        "n": len(both),
        "a": a, "b": b,
        "a_exact": int(x.sum()), "b_exact": int(y.sum()),
        "a_only": test["n10"], "b_only": test["n01"],
        "difference": float(x.mean() - y.mean()) if both else None,
        "bootstrap_ci95": list(bootstrap_ci(x - y)) if both else None,
        "mcnemar_p": test["p"],
    }
