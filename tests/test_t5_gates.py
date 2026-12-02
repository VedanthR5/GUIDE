"""CPU tests for the T5 draft-gates code (docs/tasks/T5-draft-gates.md)."""
import json

import numpy as np
import pytest

from t5_gates import common, inputs, launch, models, refill, replay, score
from t5_gates.fit import break_even


# ---------------------------------------------------------------- inputs
def _draft(pid, text, ids=(1, 2)):
    return {"id": pid, "question": "q", "draft": text, "draft_sha256": common.sha256_text(text),
            "token_ids": list(ids) if text else [], "stop_reason": "eos"}


def test_verify_accepts_matching_texts_and_rejects_changes(monkeypatch):
    monkeypatch.setitem(common.SPLIT_SIZES, "dev", 2)
    monkeypatch.setattr(inputs, "SPLIT_SIZES", common.SPLIT_SIZES)
    ref = {"a": "one", "b": ""}
    drafts = [_draft("a", "one"), _draft("b", "")]
    assert inputs.verify("dev", drafts, ref, "text") == {"split": "dev", "drafts": 2, "reference": "text",
                                                         "empty_drafts": 1}
    with pytest.raises(ValueError, match="differs"):
        inputs.verify("dev", [_draft("a", "two"), _draft("b", "")], ref, "text")
    with pytest.raises(ValueError, match="duplicate"):
        inputs.verify("dev", [_draft("a", "one"), _draft("a", "one")], ref, "text")
    with pytest.raises(ValueError, match="token IDs"):
        inputs.verify("dev", [{**_draft("a", "one"), "token_ids": []}, _draft("b", "")], ref, "text")


def test_verify_train_by_sha256(monkeypatch):
    monkeypatch.setitem(common.SPLIT_SIZES, "train", 1)
    monkeypatch.setattr(inputs, "SPLIT_SIZES", common.SPLIT_SIZES)
    d = _draft("t", "text")
    assert inputs.verify("train", [d], {"t": common.sha256_text("text")}, "sha256")["drafts"] == 1
    with pytest.raises(ValueError):
        inputs.verify("train", [d], {"t": common.sha256_text("other")}, "sha256")


def test_saved_dev_cohorts_are_disjoint_and_cover_dev():
    d100, d400 = inputs.dev100_ids(), inputs.dev400_ids()
    assert len(d100) == 100 and len(d400) == 400 and not set(d100) & set(d400)


def test_folds_are_fixed_and_cover_every_id():
    ids = [f"gsm8k-train-{i}" for i in range(23)]
    folds = common.folds_of(ids)
    assert folds == common.folds_of(list(reversed(ids)))
    assert sorted(p for f in folds for p in f) == sorted(ids) and len(folds) == 5


# ---------------------------------------------------------------- gate inputs and cutoffs
def _feat(lid, ent=0.2, flag=False, tokens=5):
    return {"line_id": lid, "tokens": tokens, "checker_flag": flag, "entropy_max": ent, "entropy_mean": ent / 2,
            "logprob_min": -1.0, "top2_gap_min": 0.1, "numeric_tokens": 1}


def test_summary_has_16_draft_level_inputs_and_no_router_scores():
    row = {"token_ids": list(range(381)), "extracted_answer": None, "extract_method": "last_number"}
    feats = [_feat("L001", 0.3), _feat("L002", 0.9, flag=True)]
    v = models.summary(row, feats, ["conclusion", "last_number", "boxed"])
    assert len(v) == 16 == len(models.SUMMARY_NAMES) + 3
    named = dict(zip(models.SUMMARY_NAMES, v))
    assert named["entropy_max"] == 0.9 and named["entropy_max_last_line"] == 0.9
    assert named["checker_any"] == 1.0 and named["checker_count"] == 1.0 and named["near_token_cap"] == 1.0
    assert named["no_answer"] == 1.0 and v[-3:] == [0.0, 1.0, 0.0]
    assert len(models.summary({"token_ids": []}, [], ["x", "y", "z"])) == 16


def test_break_even_cutoff_is_break_over_fix_plus_break():
    spec = [{"before": 0, "after": 1}, {"before": 0, "after": 0}, {"before": 1, "after": 0},
            {"before": 1, "after": 1}, {"before": 1, "after": 1}, {"before": 1, "after": 1}]
    be = break_even(spec)
    assert be["fix_rate"] == 0.5 and be["break_rate"] == 0.25
    assert be["cutoff"] == pytest.approx(0.25 / 0.75)


def test_gate_flags_are_strict_and_edit_unscored_drafts():
    ids = ["a", "b", "c"]
    assert score.flags({"a": 0.3, "b": 0.31, "c": None}, ids, 0.3).tolist() == [False, True, True]
    assert score.ranked({"a": 0.1, "b": None, "c": 0.5}, ids).tolist() == [1, 2, 0]


@pytest.mark.parametrize("answers,expected", [
    (("1", "2", "2"), "2"), (("1", "1", "3"), "1"), (("1", "2", "3"), "2"), ((None, None, "3"), None),
    (("4", None, None), "4"), ((None, "5", None), "5"), (("1", None, "1"), "1"),
])
def test_vote_rule(answers, expected):
    assert score.vote(*answers) == expected


# ---------------------------------------------------------------- line plus tail
def test_first_flagged_skips_lines_without_tokens():
    lines = [["L001", 0.9], ["L002", 0.2], ["L003", 0.8]]
    assert refill.first_flagged(lines, 0.5, {"L001": None, "L002": 3, "L003": 7}) == "L003"
    assert refill.first_flagged(lines, 0.95, {"L001": 0, "L002": 3, "L003": 7}) is None


def test_line_tail_arms_match_counts_and_abstain():
    scores = np.array([0.9, 0.1, 0.8, 0.2, 0.7, 0.3])
    arms = refill.line_tail_arms("router", "L002", {"L001": 0, "L002": 3}, 6, scores)
    assert arms["router_tail"] == [3, 4, 5]
    assert arms["router_tail_entropy"] == [0, 2, 4]
    assert refill.line_tail_arms("router", None, {}, 6, scores) == {"router_tail": [], "router_tail_entropy": []}
    from guide.t5_refine import checked
    checked(arms, 6)


# ---------------------------------------------------------------- scoring and replay
def _pp(before, after, draft_ans, ans, share=0.5):
    return {"before": before, "after": float(after), "draft_extracted_answer": draft_ans, "extracted_answer": ans,
            "masked_share": share}


def _toy():
    ids = ["p1", "p2", "p3", "p4"]
    gold = {"p1": "1", "p2": "2", "p3": "3", "p4": "4"}
    s64 = {"p1": _pp(0, 1, "9", "1"), "p2": _pp(1, 0, "2", "8"), "p3": _pp(0, 0, "9", "7"), "p4": _pp(1, 1, "4", "4")}
    s8 = {"p1": _pp(0, 0, "9", "5"), "p2": _pp(1, 1, "2", "2"), "p3": _pp(0, 1, "9", "3"), "p4": _pp(1, 1, "4", "4")}
    gates = {g: {"p1": 0.9, "p2": 0.1, "p3": None, "p4": 0.2} for g in common.GATES}
    lines = {name: {p: [["L001", 0.1]] for p in ids} for name in ("router", "entropy_router")}
    preds = {"gates": gates, "lines": lines, "gold": gold}
    frozen = {"gate_cutoffs": {"break_even": 0.3, "0.5": 0.5}, "line_cutoffs_0.25": {"router": 0.05}}
    return ids, gold, s64, s8, preds, frozen


def test_score_set_counts_arms():
    ids, gold, s64, s8, preds, frozen = _toy()
    out = score.score_set(ids, gold, s64, s8, preds, frozen)
    arms = out["arms"]
    assert arms["specref_s64"]["correct"] == 2 and arms["draft"]["correct"] == 2
    gru = arms["gru_gate@break_even"]  # edits p1 (0.9) and p3 (unscored): p1 fixed, p3 stays wrong
    assert (gru["correct"], gru["fixes"], gru["breaks"], gru["edited"]) == (3, 1, 0, 2)
    assert arms["perfect_gate"]["correct"] == 3 and arms["perfect_gate"]["breaks"] == 0
    assert arms["vote_s8"]["correct"] == 3  # p1 no majority -> S64 "1", p2 draft and S8 "2", p3 none -> S64 "7"
    assert arms["gru_gate_plus_vote"]["correct"] == 3
    assert arms["router_gate@0.25"]["edited"] == 4
    assert out["random_gate_same_count"]["k"] == 2
    assert out["outcomes"]["ids"] == ids and out["outcomes"]["gru_gate@break_even"] == [1, 1, 0, 1]
    assert out["curves"]["gru"]["100"] == arms["specref_s64"]["correct"]


def test_replay_mcnemar_matches_upstream():
    from guide.evaluate import mcnemar_exact
    rng = np.random.default_rng(0)
    a, b = rng.integers(0, 2, 50), rng.integers(0, 2, 50)
    wins, losses, p = replay._mcnemar(a.tolist(), b.tolist())
    up = mcnemar_exact(a, b)
    assert (wins, losses) == (up["n10"], up["n01"]) and p == pytest.approx(up["p"])


def test_replay_rebuilds_the_toy_arms():
    ids, gold, s64, s8, preds, frozen = _toy()
    out = score.score_set(ids, gold, s64, s8, preds, frozen)
    rebuilt = replay._arms(ids, gold, s64, s8, preds, frozen, None, None)
    for arm, values in rebuilt.items():
        assert out["outcomes"][arm] == values, arm


# ---------------------------------------------------------------- launch approvals
def test_launch_refuses_without_a_bound_named_approval(tmp_path, monkeypatch):
    monkeypatch.setenv("GUIDE_COMPUTE_LOG", str(tmp_path / "ledger.csv"))
    monkeypatch.setattr(launch, "RESULTS", tmp_path)
    monkeypatch.setattr(launch, "LEDGER", tmp_path / "ledger.csv")
    monkeypatch.setattr(launch, "code_commit", lambda: "abc")
    monkeypatch.setattr(launch, "code_unchanged_since", lambda commit: True)
    out = launch.write_plan("fit", "t5g_test_run", {"x": 1}, 100.0)
    template = json.loads((out / "approval_template.json").read_text())
    (out / "approval.json").write_text(json.dumps(template))
    with pytest.raises(ValueError, match="approver"):
        launch.check_launch("t5g_test_run")
    (out / "approval.json").write_text(json.dumps({**template, "approver": "Reviewer", "plan_sha256": "0" * 64}))
    with pytest.raises(ValueError, match="bind"):
        launch.check_launch("t5g_test_run")
    (out / "approval.json").write_text(json.dumps({**template, "approver": "Reviewer"}))
    checked = launch.check_launch("t5g_test_run")
    assert checked["launch"]["approver"] == "Reviewer" and (out / "launch.json").exists()
    (out / "approval.json").write_text(json.dumps({**template, "approver": "Reviewer", "max_usd": 0.0}))
    with pytest.raises(ValueError, match="cap"):
        launch.check_launch("t5g_test_run")


def test_cost_counts_gpu_only_for_gpu_kinds():
    assert launch.cost_for("fit", 100)["budget_check_usd"] > launch.cost_for("mask_check", 100)["budget_check_usd"]


# ---------------------------------------------------------------- features from saved token IDs
def test_features_from_ids_match_upstream_generation():
    torch = pytest.importorskip("torch")
    pytest.importorskip("transformers")
    from tokenizers import Tokenizer, decoders
    from tokenizers import models as tok_models
    from transformers import PhiConfig, PhiForCausalLM, PreTrainedTokenizerFast

    from guide.draft import PROMPTS, _token_spans, generate_features
    from t5_gates.features import features_from_ids

    pieces = ["<end>", "<unk>", "\n", *(chr(i) for i in range(32, 127))]
    vocab = {piece: index for index, piece in enumerate(pieces)}
    backend = Tokenizer(tok_models.BPE(vocab, [], unk_token="<unk>"))
    backend.decoder = decoders.Fuse()
    tok = PreTrainedTokenizerFast(tokenizer_object=backend, eos_token="<end>", pad_token="<end>")
    torch.manual_seed(0)
    model = PhiForCausalLM(PhiConfig(vocab_size=len(vocab), hidden_size=16, intermediate_size=32,
                                     num_hidden_layers=2, num_attention_heads=2, num_key_value_heads=2,
                                     eos_token_id=tok.eos_token_id, pad_token_id=tok.pad_token_id)).eval()
    question = "What is 3 + 4?"
    planned = tok.encode("3 + 4 = 7\nSo the answer is 7.")

    class Planned:
        device = model.device

        def generate(self, p_ids, **_):
            return torch.cat([p_ids, torch.tensor([planned])], dim=1)

        def __call__(self, *a, **k):
            return model(*a, **k)

    def retain(tok_, ids, n, prompt=""):
        text, spans = _token_spans(tok_, ids)
        return ids, text, spans, "max_tokens"

    prompt = PROMPTS["current"].format(question=question)
    want = generate_features(Planned(), tok, prompt, len(planned), retain)
    got = features_from_ids(model, tok, question, want["token_ids"], "max_tokens", want["draft"])
    for key in ("draft", "token_ids", "token_spans", "line_spans", "entropy_norm", "logprob", "top2_gap", "stop_reason"):
        assert got[key] == want[key], key
    assert np.array_equal(got["_line_hidden"], want["_line_hidden"])
    with pytest.raises(ValueError, match="decode"):
        features_from_ids(model, tok, question, want["token_ids"], "max_tokens", want["draft"] + "x")
    empty = features_from_ids(model, tok, question, [], "stop_string", "")
    assert empty["draft"] == "" and empty["entropy_norm"] == [] and empty["_line_hidden"].shape[0] == 0


# ---------------------------------------------------------------- test plan helpers
def test_pin_check_ids_are_fixed_and_drawn_from_the_saved_test_drafts():
    ids = inputs.pin_check_ids()
    assert ids == inputs.pin_check_ids() == sorted(ids)
    assert len(ids) == len(set(ids)) == common.PIN_CHECK_N
    assert set(ids) <= set(inputs.saved_test_ids())
    assert len(inputs.saved_test_ids()) == common.SPLIT_SIZES["test"]


def test_compare_edits_counts_identical_edits():
    row = lambda edited, after: {"masked_view": "m", "edited": edited, "extracted_answer": "3", "after": after}  # noqa: E731
    pinned = {"a": row("x", 1.0), "b": row("y", 0.0)}
    saved = {"a": row("x", 1.0), "b": row("z", 1.0)}
    out = score.compare_edits(pinned, saved, ["a", "b"])
    assert out["identical_edits"] == 1 and out["differ"]["edited"] == ["b"] and out["differ"]["after"] == ["b"]
    assert (out["pinned_correct"], out["saved_correct"]) == (1, 2)


def test_dev_summary_replays_and_scores_identically():
    from t5_gates import cli
    saved = json.loads((common.RESULTS / "t5g_dev_eval/summary.json").read_text())
    assert cli.cmd_replay("dev")["agrees"]
    sets, preds, s64, s8, linetail, soft = cli.sources("dev")
    frozen = json.loads((cli.FIT / "frozen.json").read_text())
    again = score.score_set(sets["dev100"], preds["gold"], s64, s8, preds, frozen, linetail)
    assert again["arms"] == saved["sets"]["dev100"]["arms"]


def test_reports_are_written_from_the_saved_summaries(tmp_path):
    from t5_gates import report
    for which in ("dev", "test"):
        src = common.RESULTS / f"t5g_{which}_eval/summary.json"
        if not src.exists():
            continue
        (tmp_path / which).mkdir()
        dst = tmp_path / which / "summary.json"
        dst.write_text(src.read_text())
        text = report.write_report(dst, which).read_text()
        assert "GRU gate at break-even (primary)" in text and "-0.0" not in text and "+0.0" not in text
        assert text == (src.parent / "report.md").read_text()
    assert report.p_text(0.00009) == "< 0.001" and report.p_text(0.046) == "0.046" and report.p_text(0.51) == "0.51"
    assert report.points(-0.0004) == "0.0" and report.points(0.0175) == "+1.8"
