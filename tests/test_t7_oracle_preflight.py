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
