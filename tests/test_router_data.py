import pytest

from guide.data import problem_ids
from guide.router_data import line_features, qualified_training_labels


def test_router_features_preserve_line_ids_and_ignore_outcomes():
    draft = {
        "id": "gsm8k-dev-1",
        "draft": "2 + 3 = 5.\nDone.",
        "question": "How many?",
        "line_spans": [[0, 10], [11, 16]],
        "token_ids": [1, 2, 3],
        "token_spans": [[0, 2], [2, 10], [10, 16]],
        "entropy_norm": [0.3, 0.5, 0.6],
        "logprob": [-1, -3, -2],
        "top2_gap": [0.4, 0.2, 0.9],
        "draft_correct": True,
        "gold": "5",
    }
    features = line_features(draft)
    assert features == line_features({**draft, "draft_correct": False, "gold": "999"})
    assert features[0]["line_id"] == "L001"
    assert features[0]["entropy_mean"] == pytest.approx(0.4)
    assert features[0]["entropy_max"] == pytest.approx(0.5)
    assert features[0]["logprob_min"] == -3
    assert features[0]["top2_gap_min"] == pytest.approx(0.2)
    assert features[0]["numeric_tokens"] == 2
    assert features[1]["line_id"] == "L002"
    assert features[1]["relative_position"] == 1.0


def _train_draft(text, gold):
    return {"id": problem_ids("train")[0], "question": "How many?", "draft": text, "gold": gold}


def test_training_labels_exclude_wrong_draft_negatives_and_unverified_flags():
    draft = _train_draft("2 + 3 = 5.\n5 + 3 = 7.\nSo 7.", "8")
    assert qualified_training_labels(draft, set()) == {}
    assert qualified_training_labels(draft, {"L002"}) == {"L002": (1, 1.0)}
    with pytest.raises(ValueError, match="flagged"):
        qualified_training_labels(draft, {"L001"})
    with pytest.raises(ValueError, match="train"):
        qualified_training_labels({**draft, "id": problem_ids("dev")[0]}, {"L002"})


def test_training_labels_only_weight_supported_correct_draft_lines():
    draft = _train_draft("2 + 3 = 5.\nx = 5.\nTherefore the answer is 5.", "5")
    assert qualified_training_labels(draft, set()) == {"L001": (0, 1.0), "L003": (0, 0.5)}


def test_training_labels_leave_checker_dependencies_unlabeled():
    draft = _train_draft("2 + 3 = 4.\n4 + 2 = 6.\nThe answer is 6.", "6")
    assert qualified_training_labels(draft, {"L001"}) == {"L001": (1, 1.0)}


def test_hidden_states_follow_frozen_line_indices():
    import numpy as np

    from guide.router_data import hidden_for_features

    row = {
        "id": "gsm8k-dev-1",
        "draft": "One line.\nTwo lines.",
        "line_spans": [[0, 9], [10, 20]],
    }
    features = [{"line_id": "L002", "line_index": 1}]
    hidden = np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float16)
    assert hidden_for_features(row, features, hidden).tolist() == [[3.0, 4.0]]
    with pytest.raises(ValueError, match="line count"):
        hidden_for_features(row, features, hidden[:1])
    with pytest.raises(ValueError, match="line identity"):
        hidden_for_features(row, [{"line_id": "L001", "line_index": 1}], hidden)


def test_arithmetic_candidates_list_scoring_prefix_flags_with_discrepancy():
    from guide.router_data import arithmetic_candidates

    draft = _train_draft("2 + 3 = 5.\n5 + 3 = 7.\nSo 7.\nQuestion: 1 + 1 = 3", "8")
    candidates = arithmetic_candidates(draft)
    assert [c["line_id"] for c in candidates] == ["L002"]
    assert candidates[0]["equations"] == [{"text": "5 + 3 = 7", "stated": "7", "computed": "8"}]
    assert candidates[0]["dependent"] is False


def test_review_records_accept_only_named_arithmetic_confirmations():
    import hashlib

    from guide.router_data import arithmetic_candidates, arithmetic_review_records

    draft = _train_draft("2 + 3 = 5.\n5 + 3 = 7.\nSo 7.", "8")
    sha = hashlib.sha256(draft["draft"].encode()).hexdigest()
    review = {"id": draft["id"], "draft_sha256": sha, "line_id": "L002",
              "verdict": "arithmetic_error", "rationale": "5 + 3 is 8"}
    records = arithmetic_review_records([draft], [review], reviewer="A Reader")
    assert records == [{
        "id": draft["id"], "draft_sha256": sha, "line_id": "L002", "error_type": "arithmetic",
        "verification": "human_verified", "reviewer": "A Reader", "rationale": "5 + 3 is 8",
        "equations": arithmetic_candidates(draft)[0]["equations"],
    }]
    assert arithmetic_review_records([draft], [{**review, "verdict": "not_an_error"}], reviewer="A Reader") == []
    with pytest.raises(ValueError, match="every candidate"):
        arithmetic_review_records([draft], [], reviewer="A Reader")
    with pytest.raises(ValueError, match="verdict"):
        arithmetic_review_records([draft], [{**review, "verdict": ""}], reviewer="A Reader")
    with pytest.raises(ValueError, match="rationale"):
        arithmetic_review_records([draft], [{**review, "rationale": " "}], reviewer="A Reader")
    with pytest.raises(ValueError, match="reviewer"):
        arithmetic_review_records([draft], [review], reviewer="")
    with pytest.raises(ValueError, match="draft"):
        arithmetic_review_records([draft], [{**review, "draft_sha256": "0" * 64}], reviewer="A Reader")
