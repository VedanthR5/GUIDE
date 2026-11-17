"""Guards for results/index.csv and the report tables (protocol rules 1, 2, and 6)."""
import csv
import io
import json

import numpy as np
import pytest

from guide import mask as M
from guide import tables
from guide.pipeline import masked_view
from guide.results_index import COLUMNS, index_csv, load_runs
from guide.tracking import Tracker

REF = {"specref": {"gsm8k": {"phi2_draft_a": 47.38, "specref_s64_a": 54.28}}}


def make_run(root, name, split="test", final=True, rq="RQ1", rule="topk", steps=64, target=None, a=0.55,
             drafts="abc123", seeds=1, expand=True):
    d = root / "results" / name
    d.mkdir(parents=True)
    cfg = {"run_name": name, "rq": rq, "final": final, "score": "entropy", "target_share": target,
           "data": {"split": split}, "mask": {"name": rule, "k": 0.6, "specref_expand": expand},
           "refine": {"steps": steps, "seeds": list(range(seeds)), "temperature": 0.0}}
    metrics = {"n": 100, "a0": 0.47, "a": a, "fix_rate": 0.3, "break_rate": 0.1, "n_wrong": 53, "n_right": 47,
               "a0_ci95": [0.40, 0.54], "a_ci95": [a - 0.05, a + 0.05], "f_ci95": [0.2, 0.4], "b_ci95": [0.05, 0.15],
               "masked_share": 0.62, "seconds": 120.0, "seconds_per_problem": 1.2}
    (d / "metrics.json").write_text(json.dumps(metrics))
    (d / "manifest.json").write_text(json.dumps({"config": cfg, "git_sha": "deadbee", "date": f"2026-11-1{steps % 9}",
                                                 "n": 100, "seeds": seeds, "drafts_sha256": drafts}))
    return d


def test_index_has_one_row_per_run_with_costs(tmp_path):
    make_run(tmp_path, "s64", steps=64)
    make_run(tmp_path, "pilot", split="dev", final=False, rq="RQ2", rule="graded", target=0.3)
    (tmp_path / "results" / "half_done").mkdir()  # no metrics.json: skipped
    log = tmp_path / "compute_log.csv"
    log.write_text("date,user,platform,gpu,job,config,run_name,seconds,gpu_hours,usd_estimate,notes\n"
                   "2026-11-17,a,modal,A10G,refine,c.yaml,s64,3600,1.0,1.1,\n"
                   "2026-11-18,a,modal,A10G,refine,c.yaml,s64,1800,0.5,0.55,\n")
    rows = load_runs(tmp_path / "results", log)
    assert {r["run_name"] for r in rows} == {"s64", "pilot"}
    s64 = next(r for r in rows if r["run_name"] == "s64")
    assert s64["gpu_hours"] == pytest.approx(1.5) and s64["usd"] == pytest.approx(1.65)
    parsed = list(csv.DictReader(io.StringIO(index_csv(rows))))
    assert list(parsed[0].keys()) == COLUMNS
    assert next(p for p in parsed if p["run_name"] == "pilot")["split"] == "dev"


def test_replication_uses_only_final_test_runs(tmp_path):
    make_run(tmp_path, "s64", steps=64, a=0.5428)
    make_run(tmp_path, "s64_dev", split="dev", steps=64, a=0.99)        # dev never enters a test table
    make_run(tmp_path, "s64_draft", final=False, steps=64, a=0.11)      # not final
    tex = tables.replication(load_runs(tmp_path / "results"), REF)
    assert "% Runs: s64\n" in tex
    assert "54.3 {\\scriptsize [49.3, 59.3]}" in tex and "99.0" not in tex and "11.0" not in tex
    assert "SpecRef, $S = 8$ & -- & -- & -- & -- & -- & -- \\\\" in tex
    assert "Do not edit" in tex


def test_two_final_runs_for_one_cell_is_an_error(tmp_path):
    make_run(tmp_path, "a", steps=64)
    make_run(tmp_path, "b", steps=64)
    with pytest.raises(tables.TableError, match="More than one"):
        tables.replication(load_runs(tmp_path / "results"), REF)


def test_replication_rejects_mixed_drafts(tmp_path):
    make_run(tmp_path, "s64", steps=64, drafts="aaa")
    make_run(tmp_path, "s8", steps=8, drafts="bbb")
    with pytest.raises(tables.TableError, match="different cached drafts"):
        tables.replication(load_runs(tmp_path / "results"), REF)


def test_masking_table_matches_rule_and_share(tmp_path):
    make_run(tmp_path, "graded30", rq="RQ2", rule="graded", target=0.3, expand=False)
    make_run(tmp_path, "topk_specref", rq="RQ2", rule="topk", target="specref", expand=False)
    rows = load_runs(tmp_path / "results")
    tex = tables.masking(rows, "test")
    assert "Graded & -- & 30.0 / 10.0 & -- & -- \\\\" in tex
    assert "TopK & -- & -- & -- & 30.0 / 10.0 \\\\" in tex
    assert "30.0" not in tables.masking(rows, "dev")


def test_masked_view_brackets_hidden_runs():
    text = "Tom has 3 apples and 4 pears."
    spans = [(0, 3), (4, 7), (8, 9), (10, 16), (17, 20), (21, 22), (23, 28)]
    assert masked_view(text, spans, [0, 0, 1, 1, 0, 1, 1]) == "Tom has [[3 apples]] and [[4 pears]]."
    assert masked_view(text, spans, [0] * 7) == text


def test_tracker_is_a_noop_when_disabled():
    with Tracker({"run_name": "x", "data": {"split": "dev"}}, "refine") as t:
        assert not t.enabled
        t.log({"a": 1})
        t.summary({"a": 1})
        t.table("t", [{"a": 1}])


def test_refine_writes_what_the_index_needs(tmp_path, monkeypatch):
    """Run the refine stage with a fake LLaDA and check its outputs feed the index and tables."""


    from guide import pipeline, refine

    drafts = [  # 2 wrong drafts (one gets fixed), 2 right drafts (one gets broken)
        {"id": "p1", "question": "q1", "draft": "so 2 + 2 = 5", "gold": "4", "draft_correct": 0},
        {"id": "p2", "question": "q2", "draft": "so 3 + 3 = 7", "gold": "6", "draft_correct": 0},
        {"id": "p3", "question": "q3", "draft": "so 1 + 1 = 2", "gold": "2", "draft_correct": 1},
        {"id": "p4", "question": "q4", "draft": "so 5 + 5 = 10", "gold": "10", "draft_correct": 1},
    ]
    for d in drafts:
        words = d["draft"].split()
        pos, spans = 0, []
        for w in words:
            a = d["draft"].index(w, pos)
            spans.append((a, a + len(w)))
            pos = a + len(w)
        d["token_spans"] = spans
        d["entropy_norm"] = [0.0] * (len(words) - 1) + [1.0]  # the answer token is the most uncertain
    cache = tmp_path / "cache" / "gsm8k_test"
    cache.mkdir(parents=True)
    (cache / "drafts.jsonl").write_text("\n".join(json.dumps(d) for d in drafts))

    fixes = {"q1": "so 2 + 2 = 4", "q2": "so 3 + 3 = 9", "q3": "so 1 + 1 = 2", "q4": "so 5 + 5 = 11"}
    monkeypatch.setattr(refine, "load_llada", lambda: (None, None))
    monkeypatch.setattr(refine, "tokenize_draft",
                        lambda tok, q, d: (None, None, next(x["token_spans"] for x in drafts if x["draft"] == d)))
    monkeypatch.setattr(refine, "infill", lambda model, tok, q, d, hide, *a, **k: fixes[q])
    cfg = {"run_name": "fake", "rq": "RQ1", "final": True, "score": "entropy", "target_share": None,
           "data": {"dataset": "gsm8k", "split": "test"},
           "mask": {"name": "topk", "k": 0.25, "specref_expand": False},
           "refine": {"steps": 64, "seeds": [0], "temperature": 0.0},
           "paths": {"cache": str(tmp_path / "cache"), "results": str(tmp_path / "results")}}
    out = pipeline.run_refine(cfg)
    m = json.loads((out / "metrics.json").read_text())
    assert (m["a0"], m["a"], m["fix_rate"], m["break_rate"]) == (0.5, 0.5, 0.5, 0.5)
    for key in ("a0_ci95", "a_ci95", "f_ci95", "b_ci95"):
        assert len(m[key]) == 2
    man = json.loads((out / "manifest.json").read_text())
    assert man["date"] and man["git_sha"] and len(man["drafts_sha256"]) == 12
    first = json.loads((out / "per_problem.jsonl").read_text().splitlines()[0])
    assert first["masked_view"].endswith("2 + 2 = [[5]]")  # the uncertain answer token is hidden
    row = load_runs(tmp_path / "results")[0]
    assert row["rule_params"] == "k=0.25" and row["split"] == "test" and np.isclose(row["a"], 0.5)


def _mask_for(rule, texts, scores, seed=0):
    from guide.pipeline import _make_mask
    spans = [(i, i + 1) for i in range(len(texts))]  # one char per token, same split for Phi-2 and LLaDA
    return _make_mask(rule, spans, list(scores), spans, texts, np.random.default_rng(seed))[0]


def test_fixed_count_matches_fixed_rules_count_with_different_tokens():

    texts = list("abcdefghij5klmnopqrs")  # one digit at position 10
    scores = np.linspace(1, 0, len(texts))  # earliest tokens are the most uncertain
    base = {"window": 2, "position_cutoff": 150, "math_expand": True, "math_chars": "strict"}
    fixed = _mask_for({**base, "name": "none", "specref_expand": True}, texts, scores)
    by_entropy = _mask_for({**base, "name": "fixed_count", "count_from": "fixed_rules", "pick": "entropy",
                            "specref_expand": False}, texts, scores)
    by_random = _mask_for({**base, "name": "fixed_count", "count_from": "fixed_rules", "pick": "random",
                           "specref_expand": False}, texts, scores, seed=3)
    assert fixed.sum() == by_entropy.sum() == by_random.sum() == 5  # "3" plus two tokens each side
    assert fixed[8:13].all() and by_entropy[:5].all() and not by_entropy[8:13].any()
    with pytest.raises(ValueError):
        _mask_for({**base, "name": "fixed_count", "count_from": "nope", "specref_expand": False}, texts, scores)


def test_masking_table_ignores_runs_with_fixed_rules_on(tmp_path):
    make_run(tmp_path, "graded30_on", rq="RQ2", rule="graded", target=0.3)  # make_run sets specref_expand: true
    assert "30.0" not in tables.masking(load_runs(tmp_path / "results"), "test")


def test_decomposition_table_rows(tmp_path):
    make_run(tmp_path, "full", split="dev", rq="RQ3", rule="topk", a=0.6)
    d = make_run(tmp_path, "rand", split="dev", rq="RQ3", rule="fixed_count", a=0.4)
    man = json.loads((d / "manifest.json").read_text())
    man["config"]["mask"] = {"name": "fixed_count", "count_from": "fixed_rules", "pick": "random",
                             "specref_expand": False, "math_chars": "strict"}
    (d / "manifest.json").write_text(json.dumps(man))
    tex = tables.decomposition(load_runs(tmp_path / "results"), "dev")
    assert "SpecRef (TopK 60\\% + fixed rules) & 0.62 & 60.0" in tex
    assert "Random, fixed rules' count & 0.62 & 40.0" in tex
    assert "Fixed rules only & -- & -- & -- & -- \\\\" in tex
    assert "% Runs: full, rand" in tex
    assert "60.0" not in tables.decomposition(load_runs(tmp_path / "results"), "test")


def test_mask_shares_table_reads_measurements(tmp_path):
    (tmp_path / "mask_shares_dev.json").write_text(json.dumps({
        "n": 500, "drafts_sha256": "abc",
        "shares": {k: {"mean": v} for k, v in {"topk_alone": 0.6, "math_window": 0.7, "tail": 0.1,
                                                 "fixed_rules": 0.72, "specref": 0.9,
                                                 "specref_with_punct": 0.93}.items()}}))
    tex = tables.mask_shares(tmp_path)
    assert "Fixed rules (math window + tail) & 72.0 & -- \\\\" in tex and "n = 500" in tex


def test_non_math_arena_chooses_only_among_visible_tokens():
    texts = list("abcdefghij5klmnopqrs")  # digit at 10: the fixed rules hide 8..12
    scores = np.zeros(len(texts))
    scores[8:13] = 1.0  # the most uncertain tokens are the math ones, already hidden
    scores[[0, 1, 2]] = [0.9, 0.8, 0.7]
    base = {"window": 2, "position_cutoff": 150, "math_expand": True, "math_chars": "strict", "specref_expand": True}
    m = _mask_for({**base, "name": "topk", "k": 0.2, "choose_from": "non_math"}, texts, scores)
    # k = 20% of the 15 visible tokens = 3, all taken from outside the math window
    assert m[8:13].all() and m[[0, 1, 2]].all() and m.sum() == 8
    with pytest.raises(ValueError, match="needs specref_expand"):
        _mask_for({**base, "specref_expand": False, "name": "topk", "k": 0.2, "choose_from": "non_math"}, texts, scores)
    with pytest.raises(ValueError, match="fixed_count"):
        _mask_for({**base, "name": "fixed_count", "choose_from": "non_math"}, texts, scores)


def test_share_breakdown_reports_specref_share_of_visible_tokens():
    toks = ["a"] * 10 + ["5"] + ["b"] * 9
    scores = np.zeros(20)
    scores[:4] = 1.0
    b = M.share_breakdown(scores, toks, k=0.2, position_cutoff=150)
    assert b["free_tokens"] == 0.75 and b["specref_share_of_free"] == pytest.approx(4 / 15)


def test_arenas_never_share_a_table(tmp_path):
    d = make_run(tmp_path, "graded_free50", rq="RQ2", rule="graded", target=0.5)  # fixed rules on
    man = json.loads((d / "manifest.json").read_text())
    man["config"]["mask"]["choose_from"] = "non_math"
    (d / "manifest.json").write_text(json.dumps(man))
    make_run(tmp_path, "graded30_sel", rq="RQ2", rule="graded", target=0.3, expand=False)
    rows = load_runs(tmp_path / "results")
    nonmath, selective = tables.masking_nonmath(rows, "test"), tables.masking(rows, "test")
    assert "Graded & -- & 30.0 / 10.0 & -- & -- \\\\" in nonmath and "graded30_sel" not in nonmath
    assert "Graded & -- & 30.0 / 10.0 & -- & -- \\\\" in selective and "graded_free50" not in selective
    assert "graded_free50" not in tables.replication(rows, REF)
