import pytest

from guide.finder_metrics import (
    calibrate_threshold,
    localization_metrics,
    paired_exact,
    threshold_flags,
    wilson,
)

LINES = ["L001", "L002", "L003", "L004"]


def _case(status, first=None, flagged=(), lines=LINES):
    return {
        "gold": {"status": status, "first_wrong_line_id": first},
        "lines": list(lines),
        "predictions": {"f": list(flagged), "g": None},
    }


def test_wilson_interval_matches_known_value_and_handles_empty():
    lo, hi = wilson(13, 16)
    assert lo == pytest.approx(0.570, abs=1e-3)
    assert hi == pytest.approx(0.934, abs=1e-3)
    assert wilson(0, 0) is None


def test_threshold_flags_keeps_draft_order_and_uses_strict_cutoff():
    scores = [("L001", 0.2), ("L002", 0.9), ("L003", 0.5), ("L004", 0.9)]
    assert threshold_flags(scores, 0.5) == ["L002", "L004"]
    assert threshold_flags(scores, 0.95) == []


def test_calibration_threshold_bounds_draft_fire_rate():
    maxima = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    t = calibrate_threshold(maxima, 0.2)
    assert sum(m > t for m in maxima) == 2
    # Ties at the cutoff cannot push the fire rate above the target.
    tied = [0.5] * 5 + [0.1] * 5
    t = calibrate_threshold(tied, 0.2)
    assert sum(m > t for m in tied) <= 2
    with pytest.raises(ValueError):
        calibrate_threshold([], 0.1)


def test_localization_metrics_separate_exact_catch_early_and_false_alarms():
    cases = [
        _case("localized", "L002", flagged=["L002", "L004"]),   # exact, catch
        _case("localized", "L003", flagged=["L001", "L003"]),   # early first flag, catch, not exact
        _case("localized", "L002", flagged=["L004"]),           # late: misses
        _case("localized", "L003", flagged=[]),                 # silent
        _case("no_error", flagged=["L001"]),                    # clean false alarm
        _case("no_error", flagged=[]),
        _case("unlocalizable", flagged=["L001"]),
    ]
    m = localization_metrics(cases, "f")
    assert (m["exact_first"]["numerator"], m["exact_first"]["denominator"]) == (1, 4)
    assert m["catch"]["numerator"] == 2
    assert m["at_or_before"]["numerator"] == 2
    assert m["early"]["numerator"] == 1
    assert m["silent_on_localized"]["numerator"] == 1
    assert (m["clean_draft_fire"]["numerator"], m["clean_draft_fire"]["denominator"]) == (1, 2)
    # Verified-correct lines: lines before the first error in localized drafts, all lines in clean drafts.
    # Before-first lines: 1 + 2 + 1 + 2 = 6; clean drafts: 8. Flagged among them: L001 (case 2) + L001 (case 5).
    assert (m["verified_correct_line_flag"]["numerator"], m["verified_correct_line_flag"]["denominator"]) == (2, 14)
    assert m["unlocalizable_fire"]["numerator"] == 1
    assert m["flagged_lines_per_draft"] == pytest.approx(7 / 7)
    assert m["exact_first"]["wilson_ci95"] is not None


def test_metrics_skip_cases_without_predictions():
    m = localization_metrics([_case("localized", "L002", flagged=["L002"])], "g")
    assert m["n"] == 0
    assert m["exact_first"]["rate"] is None


def test_paired_exact_counts_discordant_drafts_only_on_localized():
    cases = [
        {"gold": {"status": "localized", "first_wrong_line_id": "L002"}, "lines": LINES,
         "predictions": {"a": ["L002"], "b": ["L001"]}},
        {"gold": {"status": "localized", "first_wrong_line_id": "L003"}, "lines": LINES,
         "predictions": {"a": ["L003"], "b": ["L003"]}},
        {"gold": {"status": "localized", "first_wrong_line_id": "L001"}, "lines": LINES,
         "predictions": {"a": ["L004"], "b": ["L001"]}},
        {"gold": {"status": "no_error", "first_wrong_line_id": None}, "lines": LINES,
         "predictions": {"a": ["L001"], "b": []}},
    ]
    p = paired_exact(cases, "a", "b")
    assert p["n"] == 3
    assert (p["a_only"], p["b_only"]) == (1, 1)
    assert p["difference"] == pytest.approx(0.0)
    assert p["mcnemar_p"] == pytest.approx(1.0)
    assert len(p["bootstrap_ci95"]) == 2
