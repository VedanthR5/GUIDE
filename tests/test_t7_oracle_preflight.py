import importlib
import json
from pathlib import Path

import numpy as np
import pytest


@pytest.fixture
def preflight(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    return importlib.import_module("t7_oracle_preflight")


def test_per_arm_exact_counts_and_unknown_dependencies(preflight):
    alignment = {"lines": [
        {"line_id": "L001", "tokens_half_open": [0, 1]},
        {"line_id": "L002", "tokens_half_open": [1, 3]},
        {"line_id": "L003", "tokens_half_open": [3, 4]},
    ]}
    label = {"first_wrong_line_id": "L002", "dependencies_reviewed": True, "dependent_line_ids": ["L003"]}
    scores = np.array([0.9, 0.1, 0.5, 0.5])
    result = preflight.arm_masks(label, alignment, scores)
    assert result == {"first_error": [1, 2], "first_error_entropy": [0, 2],
                      "first_error_and_dependencies": [1, 2, 3], "expanded_entropy": [0, 2, 3]}
    unknown = preflight.arm_masks({**label, "dependencies_reviewed": False}, alignment, scores)
    assert unknown == {key: result[key] for key in ("first_error", "first_error_entropy")}
    checked_empty = preflight.arm_masks({**label, "dependent_line_ids": []}, alignment, scores)
    assert checked_empty["first_error_and_dependencies"] == checked_empty["first_error"]
    assert checked_empty["expanded_entropy"] == checked_empty["first_error_entropy"]


def test_preflight_rejects_missing_alignment_review_before_token_replay(preflight, tmp_path, monkeypatch):
    frozen_dir = tmp_path / "results/rq9_oracle_prep"
    frozen_dir.mkdir(parents=True)
    frozen = frozen_dir / "pilot_alignment.json"
    frozen.write_text(json.dumps({"records": [{"id": "toy"}]}))
    packet = tmp_path / "packet.jsonl"
    packet.write_text(json.dumps({"id": "toy"}))
    labels = tmp_path / "labels.jsonl"
    labels.write_text(json.dumps({"id": "toy", "verification": "human_adjudicated",
                                  "adjudicator": "fixture", "status": "no_error", "dependent_line_ids": []}))
    review = tmp_path / "alignment_review.json"
    review.write_text(json.dumps({"approved_problem_ids": [], "reviewer": "", "reviewed_at": "",
                                  "alignment_sha256": preflight.digest(frozen)}))
    monkeypatch.setattr(preflight, "ROOT", tmp_path)
    monkeypatch.setattr(preflight, "validate_line_decision", lambda _p, _l: None)
    monkeypatch.setattr(preflight, "pilot_map", lambda *_: pytest.fail("Alignment replay called before review"))
    with pytest.raises(ValueError, match="named manual alignment check"):
        preflight.prepare(packet, tmp_path / "not-read", labels, review)


def test_alignment_review_requires_the_fixed_packet(preflight):
    records = [{"id": str(i), "lines": [{"boundary_crossing_tokens": [1] if i < 6 else []}]}
               for i in range(12)]
    selected = preflight.alignment_review_ids(records)
    assert len(selected) == 10
    assert len(set(selected) & {str(i) for i in range(6)}) == 5
    receipt = {"reviewer": "Fixture", "reviewed_at": "2026-11-27", "alignment_sha256": "sha",
               "approved_problem_ids": selected}
    preflight.validate_alignment_review(receipt, records, "sha")
    receipt["approved_problem_ids"] = [str(i) for i in range(10)]
    with pytest.raises(ValueError, match="named manual alignment check"):
        preflight.validate_alignment_review(receipt, records, "sha")


def test_cost_deduplicates_masks_within_draft(preflight):
    cost = importlib.import_module("t7_cost")
    plan = {"steps": 64, "eligible": 2, "eligible_with_reviewed_dependencies": 1, "records": [
        {"id": "a", "masks": {"first_error": [0], "first_error_entropy": [1],
                              "first_error_and_dependencies": [0], "expanded_entropy": [1]}},
        {"id": "b", "masks": {"first_error": [0], "first_error_entropy": [0]}},
    ]}
    result = cost.estimate(plan)
    assert result["arm_requests"] == 6
    assert result["distinct_masks"] == result["forward_passes"] == 3
    assert result["estimated_usd"] < result["budget_check_usd"]


def test_packet_exposes_boundary_without_approving_it(preflight):
    packet = importlib.import_module("t7_alignment_packet")
    row = {"id": "example", "lines": [{"line_id": "L001", "text": "ab",
           "start": 0, "end": 2}, {"line_id": "L002", "text": "cd", "start": 2, "end": 4}]}
    mapping = {"lines": [{"line_id": "L001", "tokens_half_open": [0, 1], "boundary_crossing_tokens": [0]},
                         {"line_id": "L002", "tokens_half_open": [1, 2], "boundary_crossing_tokens": []}]}
    text = packet.case_text(row, mapping, "abcd", [12, 13], [(0, 3), (3, 4)])
    assert 'token 0 (ID 12) [0,3): "abc" → L001' in text
    assert "Decision (pass / flag): ____" in text
