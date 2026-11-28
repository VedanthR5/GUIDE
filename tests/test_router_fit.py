import numpy as np
import pytest

from guide.data import problem_ids
from guide.router import fit_router, predict_router


def _draft(pid, text, gold, entropy):
    lines = text.split("\n")
    offsets = [0, len(lines[0]) + 1]
    spans = [[start, start + len(value)] for start, value in zip(offsets, lines)]
    return {
        "id": pid,
        "draft": text,
        "question": "How many?",
        "gold": gold,
        "line_spans": spans,
        "token_ids": [10, 11],
        "token_spans": spans,
        "entropy_norm": entropy,
        "logprob": [-1, -1],
        "top2_gap": [0.5, 0.5],
    }


def test_router_fits_only_qualified_train_labels_and_preserves_prediction_order():
    positive_id, negative_id = problem_ids("train")[:2]
    positive = _draft(positive_id, "2 + 3 = 4.\nSo 4.", "5", [0.9, 0.2])
    negative = _draft(negative_id, "2 + 3 = 5.\nSo 5.", "5", [0.1, 0.2])
    model, stats = fit_router(
        [positive, negative], {positive_id: {"L001"}}, l2=0.1, include_checker=False,
    )
    assert stats["positive_lines"] == 1
    assert stats["negative_lines"] == 2
    assert stats["negative_weight"] == 1.5
    dev = _draft(problem_ids("dev")[0], "A number.\nAnother number.", None, [0.9, 0.1])
    decisions = predict_router(model, dev)
    assert [row["line_id"] for row in decisions] == ["L001", "L002"]
    assert decisions[0]["probability"] > decisions[1]["probability"]
    with pytest.raises(ValueError, match="train"):
        fit_router([positive, dev], {positive_id: {"L001"}}, l2=0.1, include_checker=False)
    with pytest.raises(ValueError, match="both classes"):
        fit_router([positive, negative], {}, l2=0.1, include_checker=False)


def test_hidden_pca_fit_uses_the_aligned_rows():
    p, n = problem_ids("train")[:2]
    positive = _draft(p, "2 + 3 = 4.\nSo 4.", "5", [0.5, 0.5])
    negative = _draft(n, "2 + 3 = 5.\nSo 5.", "5", [0.5, 0.5])
    hidden = {p: np.array([[9., 0.], [100., 100.]]), n: np.array([[0., 0.], [1., 0.]])}
    model, _ = fit_router([positive, negative], {p: {"L001"}}, l2=0.1, include_checker=False,
                          hidden=hidden, pca_components=1)
    assert model.hidden_mean.tolist() == pytest.approx([10 / 3, 0])
    assert model.hidden_components.shape == (1, 2)
    assert predict_router(model, positive, hidden[p])[0]["probability"] > predict_router(model, negative, hidden[n])[0]["probability"]


def test_cross_validation_scores_every_penalty_on_held_out_drafts_only():
    from guide.router import cross_validate_l2

    ids = problem_ids("train")[:10]
    drafts, verified = [], {}
    for i, pid in enumerate(ids):
        if i % 2:
            drafts.append(_draft(pid, "2 + 3 = 4.\nSo 4.", "5", [0.8 + 0.01 * i, 0.2]))
            verified[pid] = {"L001"}
        else:
            drafts.append(_draft(pid, "2 + 3 = 5.\nSo 5.", "5", [0.1 + 0.01 * i, 0.2]))
    result = cross_validate_l2(drafts, verified, (0.01, 1.0, 100.0), folds=5, seed=3, include_checker=False)
    assert set(result["loss_by_l2"]) == {"0.01", "1.0", "100.0"}
    assert result["best_l2"] in (0.01, 1.0, 100.0)
    assert result["folds"] == 5
    assert all(sorted(fold) == sorted(set(fold)) for fold in result["fold_ids"])
    assert sorted(pid for fold in result["fold_ids"] for pid in fold) == sorted(ids)
    # Heavy shrinkage should not beat a moderate penalty on this separable signal.
    assert result["loss_by_l2"]["100.0"] >= result["loss_by_l2"]["1.0"]


def test_entropy_only_router_uses_only_the_named_token_features():
    positive_id, negative_id = problem_ids("train")[:2]
    positive = _draft(positive_id, "2 + 3 = 4.\nSo 4.", "5", [0.9, 0.2])
    negative = _draft(negative_id, "2 + 3 = 5.\nSo 5.", "5", [0.1, 0.2])
    model, _ = fit_router([positive, negative], {positive_id: {"L001"}}, l2=0.1, include_checker=False,
                          token_features=("entropy_mean", "entropy_max"))
    assert model.feature_names == ("entropy_mean", "entropy_max")
    assert model.weights.shape == (2,)


def _three_line(pid, text, gold):
    spans, start = [], 0
    for value in text.split("\n"):
        spans.append([start, start + len(value)])
        start += len(value) + 1
    return {"id": pid, "draft": text, "question": "How many?", "gold": gold, "line_spans": spans,
            "token_ids": list(range(len(spans))), "token_spans": spans, "entropy_norm": [0.5] * len(spans),
            "logprob": [-1.0] * len(spans), "top2_gap": [0.5] * len(spans)}


def _judge(status, line=None, kind=None):
    return {"status": status, "first_wrong_line_id": line, "error_type": kind, "rationale": "r"}


def test_judge_labels_mark_the_first_line_and_leave_later_lines_unlabeled():
    from guide.router_data import judge_training_labels

    wrong = _three_line(problem_ids("train")[0], "Each costs 3.\nTwo cost 3 + 3 = 7.\nSo 7.", "6")
    labels = judge_training_labels(wrong, _judge("localized", "L002", "arithmetic"), set())
    assert labels == {"L001": (0, 1.0), "L002": (1, 1.0)}


def test_judge_labels_use_protocol_negatives_on_agreeing_clean_drafts_only():
    from guide.router_data import judge_training_labels, qualified_training_labels

    right = _three_line(problem_ids("train")[1], "2 + 3 = 5.\nx = 5.\nTherefore the answer is 5.", "5")
    assert judge_training_labels(right, _judge("no_error"), set()) == qualified_training_labels(right, set())
    assert judge_training_labels(right, _judge("localized", "L001", "other"), set()) == {}
    assert judge_training_labels(right, _judge("unlocalizable"), set()) == {}
    wrong = _three_line(problem_ids("train")[0], "2 + 3 = 4.\nSo 4.\nDone.", "5")
    assert judge_training_labels(wrong, _judge("no_error"), {"L001"}) == {"L001": (1, 1.0)}
    with pytest.raises(ValueError, match="train"):
        judge_training_labels({**wrong, "id": problem_ids("dev")[0]}, _judge("no_error"), set())


def test_router_fit_accepts_judge_labels_through_a_labeler():
    from guide.router import cross_validate_l2

    drafts = [_three_line(pid, "Each costs 3.\nTwo cost 3 + 3 = 7.\nSo 7.", "6") for pid in problem_ids("train")[:4]]
    for row, entropy in zip(drafts, ([0.1, 0.9, 0.2], [0.2, 0.8, 0.1], [0.1, 0.7, 0.3], [0.3, 0.9, 0.2])):
        row["entropy_norm"] = entropy
    labels = {row["id"]: {"L001": (0, 1.0), "L002": (1, 1.0)} for row in drafts}
    model, stats = fit_router(drafts, {}, l2=0.1, include_checker=False, labels_for=lambda row: labels[row["id"]])
    assert stats["positive_lines"] == 4 and stats["negative_lines"] == 4
    cv = cross_validate_l2(drafts, {}, [0.1, 1.0], folds=2, include_checker=False,
                           labels_for=lambda row: labels[row["id"]])
    assert set(cv["loss_by_l2"]) == {"0.1", "1.0"}
