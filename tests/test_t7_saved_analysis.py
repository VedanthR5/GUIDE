import hashlib
import importlib
import json
from pathlib import Path

import numpy as np
import pytest


@pytest.fixture
def analysis(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    return importlib.import_module("t7_saved_analysis")


def test_joint_rates_average_seeds_before_bootstrap(analysis):
    results = analysis.coverage_summary([
        [{"fully_touched": True, "correct": 1}, {"fully_touched": False, "correct": 1}],
        [{"fully_touched": True, "correct": 0}, {"fully_touched": True, "correct": 0}],
    ])
    assert results["n_drafts"] == 2
    assert results["joint_draft_equivalent_counts"] == {
        "covered_fixed": 0.5, "covered_wrong": 1.0, "missed_fixed": 0.5, "missed_wrong": 0.0,
    }
    assert results["given_coverage"]["rate"] == pytest.approx(1 / 3)
    assert results["without_coverage"]["rate"] == 1.0
    assert results == analysis.coverage_summary([
        [{"fully_touched": True, "correct": 1}, {"fully_touched": False, "correct": 1}],
        [{"fully_touched": True, "correct": 0}, {"fully_touched": True, "correct": 0}],
    ])


def test_soft_reports_strength_and_touch_separately(analysis):
    measured = analysis.error_coverage([1, 2], np.array([False, True, True]), np.array([0.0, 0.2, 1.0]))
    assert measured == {"fully_touched": True, "positive_share": 1.0, "mean_strength": 0.6,
                        "minimum_strength": 0.2}
    hard = analysis.error_coverage([0, 1], np.array([False, True, True]), None)
    assert hard == {"fully_touched": False, "positive_share": 0.5}
    with pytest.raises(ValueError, match="first-error token"):
        analysis.error_coverage([0, 3], np.array([False, True, True]), None)


def test_empty_or_uncovered_cohorts_report_unavailable(analysis):
    assert analysis.coverage_summary([]) is None
    results = analysis.coverage_summary([[{"fully_touched": False, "correct": 0}]])
    assert results["given_coverage"] == {"fixed": 0.0, "denominator": 0.0, "rate": None, "ci95": None}
    assert results["without_coverage"]["rate"] == 0.0


def test_replay_checks_each_seed_and_saved_scoring(analysis):
    draft = {"id": "p", "draft": "The answer is 2", "gold": "3", "token_spans": [(0, 15)], "entropy_norm": [0.3]}
    rule = {"name": "topk", "k": 1.0}
    before, value, method = analysis.score(draft["draft"], analysis.normalize_number("3"))
    correct, fixed, fixed_method = analysis.score("The answer is 3", analysis.normalize_number("3"))
    store = {"id": "p", "before": before, "draft_extracted_answer": value, "draft_extract_method": method,
             "after": correct, "edited": "The answer is 3", "masked_view": "[[The answer is 2]]",
             "masked_share": 1.0, "touched_share": 1.0, "forward_passes": 1.0, "free_masked_share": None,
             "counts": {"tokens": 1, "fixed_rules": 1, "candidates": 1, "picked": 1, "hidden": 1, "count_target": None},
             "seed_edits": [{"seed": 0, "correct": correct, "edited": "The answer is 3",
                              "extracted_answer": fixed, "extract_method": fixed_method,
                              "scorer_version": "gsm8k-v3"}]}
    assert analysis.replay_record(draft, store, [(0, 15)], rule, [0], 64, [0])[0]["correct"] == 1
    with pytest.raises(ValueError, match="edit outcome"):
        analysis.replay_record(draft, {**store, "seed_edits": [{**store["seed_edits"][0], "correct": 0}]},
                               [(0, 15)], rule, [0], 64, [0])
    two_seeds = {**store, "after": 0.5, "counts": [store["counts"]] * 2, "seed_edits": [
        store["seed_edits"][0], {"seed": 1, "correct": 0, "edited": draft["draft"],
                               "extracted_answer": value, "extract_method": method, "scorer_version": "gsm8k-v3"},
    ]}
    assert [s["correct"] for s in analysis.replay_record(draft, two_seeds, [(0, 15)], rule, [0, 1], 64)] == [1, 0]
    two_seeds["counts"][1] = {**store["counts"], "hidden": 0}
    with pytest.raises(ValueError, match="seed 1: saved mask counts"):
        analysis.replay_record(draft, two_seeds, [(0, 15)], rule, [0, 1], 64)
    with pytest.raises(ValueError, match="masked view"):
        analysis.replay_record(draft, {**store, "masked_view": "unexpected"}, [(0, 15)], rule, [0], 64, [0])


def test_plan_first_error_must_match_frozen_alignment(analysis, tmp_path):
    drafts = {"p": {"draft": "fixture"}}
    draft_hash = hashlib.sha256(b"fixture").hexdigest()
    alignment = tmp_path / "alignment.json"
    alignment.write_text(json.dumps({"packet_sha256": "packet", "records": [
        {"id": "p", "draft_sha256": draft_hash, "lines": [{"tokens_half_open": [1, 3]}]},
    ]}))
    record = {"id": "p", "draft_sha256": draft_hash, "masks": {"first_error": [1, 2]}}
    plan = {"source_sha256": {"drafts": "cache", "packet": "packet", "alignment": analysis.digest(alignment)},
            "scorer": "gsm8k-v3", "llada_revision": "revision", "records": [record], "eligible": 1}
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps(plan))
    assert analysis.reviewed_spans(plan_path, "cache", "revision", drafts, alignment) == {"p": [1, 2]}
    record["masks"]["first_error"] = [1]
    plan_path.write_text(json.dumps(plan))
    with pytest.raises(ValueError, match="does not map to a frozen pilot line"):
        analysis.reviewed_spans(plan_path, "cache", "revision", drafts, alignment)
