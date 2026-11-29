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
    cfg = {"run_name": "fake", "rq": "RQ1", "final": True, "score": "entropy", "target_share": None,
           "data": {"dataset": "gsm8k", "split": "test", "limit": 4},
           "mask": {"name": "topk", "k": 0.25, "specref_expand": False},
           "refine": {"steps": 64, "seeds": [0], "temperature": 0.0},
           "paths": {"cache": str(tmp_path / "cache"), "results": str(tmp_path / "results")}}
    ids = pipeline.run_ids(cfg)
    for d, pid in zip(drafts, ids):
        d["id"] = pid
    extra = {**drafts[0], "id": "gsm8k-test-99999"}  # cached but outside this run's subset: must be skipped
    cache = tmp_path / "cache" / "gsm8k_test"
    cache.mkdir(parents=True)
    (cache / "drafts.jsonl").write_text("\n".join(json.dumps(d) for d in [extra, *drafts]))

    fixes = {"q1": "so 2 + 2 = 4", "q2": "so 3 + 3 = 9", "q3": "so 1 + 1 = 2", "q4": "so 5 + 5 = 11"}
    monkeypatch.setattr(refine, "load_llada", lambda: (None, None))
    monkeypatch.setattr(refine, "tokenize_draft",
                        lambda tok, q, d: (None, None, next(x["token_spans"] for x in drafts if x["draft"] == d)))
    def fake_infill(model, tok, q, d, hide, steps, strength=None, temperature=0.0, seed=0, stats=None):
        stats["passes"] = min(steps, int(hide.sum()))
        return fixes[q]

    monkeypatch.setattr(refine, "infill", fake_infill)
    out = pipeline.run_refine(cfg)
    m = json.loads((out / "metrics.json").read_text())
    assert (m["a0"], m["a"], m["fix_rate"], m["break_rate"]) == (0.5, 0.5, 0.5, 0.5)
    for key in ("a0_ci95", "a_ci95", "f_ci95", "b_ci95"):
        assert len(m[key]) == 2
    man = json.loads((out / "manifest.json").read_text())
    assert man["date"] and man["git_sha"] and len(man["drafts_sha256"]) == 12
    assert man["n"] == 4 and man["ids_sha256"] == pipeline.ids_sha256(ids)
    assert m["forward_passes_mean"] > 0 and m["touched_share"] == m["masked_share"]
    lines = (out / "outcomes.csv").read_text().splitlines()
    assert lines[0] == "id,before,after,masked_share" and len(lines) == 5 and "99999" not in "".join(lines)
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
    (tmp_path / "mask_shares_dev_n100.json").write_text("{}")
    (tmp_path / "mask_shares_dev_t1_frozen_v2_cap384.json").write_text(json.dumps({
        "n": 500, "drafts_sha256": "abc",
        "shares": {k: {"mean": v} for k, v in {"topk_alone": 0.6, "math_window": 0.7, "tail": 0.1,
                                                 "fixed_rules": 0.72, "specref": 0.9,
                                                 "specref_with_punct": 0.93}.items()}}))
    tex = tables.mask_shares(tmp_path)
    assert "Fixed rules (math window + tail) & -- & 72.0 & -- \\\\" in tex and "n = 500" in tex
    (tmp_path / "mask_shares_test_t1_frozen_v2_cap384.json").write_text(json.dumps({
        "n": 1319, "drafts_sha256": "def", "shares": {"fixed_rules": {"mean": 0.65}}}))
    assert "Fixed rules (math window + tail) & -- & 72.0 & 65.0 \\\\" in tables.mask_shares(tmp_path)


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
    with pytest.raises(ValueError, match="needs choose_from: all"):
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


def _counts_for(rule, texts, scores, seed=0):
    from guide.pipeline import _make_mask
    spans = [(i, i + 1) for i in range(len(texts))]
    return _make_mask(rule, spans, list(scores), spans, texts, np.random.default_rng(seed))


def test_exact_count_controls_match_specref_per_draft():
    """SpecRef's entropy picks outside the fixed rules are exactly the top remaining tokens at that count,
    and both exact-count runs hide exactly as many tokens as full SpecRef on every draft."""
    rng = np.random.default_rng(7)
    base = {"window": 2, "position_cutoff": 150, "math_expand": True, "math_chars": "strict"}
    for trial in range(300):
        n = int(rng.integers(5, 60))
        texts = [str(rng.integers(10)) if rng.random() < 0.15 else "w" for _ in range(n)]
        scores = np.round(rng.random(n), 1)  # coarse values, so ties are common
        spec, _, _ = _counts_for({**base, "name": "topk", "k": 0.6, "specref_expand": True}, texts, scores)
        fixed, _, _ = _counts_for({**base, "name": "none", "specref_expand": True}, texts, scores)
        extra_entropy, _, c1 = _counts_for({**base, "name": "fixed_count", "count_from": "specref_extra",
                                            "pick": "entropy", "specref_expand": True, "choose_from": "non_math"},
                                           texts, scores)
        assert np.array_equal(spec, extra_entropy), trial  # the exact identity
        graded, _, c2 = _counts_for({**base, "name": "fixed_count", "count_from": "specref_extra", "pick": "graded",
                                     "specref_expand": True, "choose_from": "non_math"}, texts, scores, seed=trial)
        assert graded.sum() == spec.sum() and (graded & fixed).sum() == fixed.sum()
        assert c2["count_target"] == c2["picked"] == (spec & ~fixed).sum()
        sel, _, c3 = _counts_for({**base, "name": "fixed_count", "count_from": "specref", "pick": "entropy",
                                  "specref_expand": False}, texts, scores)
        assert sel.sum() == spec.sum() == c3["count_target"]


def test_counts_are_logged():
    texts = list("abcdefghij5klmnopqrs")
    base = {"window": 2, "position_cutoff": 150, "math_expand": True, "math_chars": "strict"}
    _, _, c = _counts_for({**base, "name": "topk", "k": 0.2, "specref_expand": True, "choose_from": "non_math"},
                          texts, np.linspace(1, 0, 20))
    assert c == {"tokens": 20, "fixed_rules": 5, "candidates": 15, "picked": 3, "hidden": 8, "count_target": None}


def test_problem_ids_and_seeds():
    from guide import pipeline
    from guide.data import problem_ids

    a = problem_ids("dev", 100, 0)
    assert a == problem_ids("dev", 100, 0) and len(a) == 100 and a != problem_ids("dev", 100, 1)
    assert set(a) <= set(problem_ids("dev"))
    cfg = {"data": {"dataset": "gsm8k", "split": "dev", "limit": 100}}
    assert pipeline.run_ids(cfg) == a
    seeds = {pipeline.problem_seed(0, i) for i in a}
    assert len(seeds) == 100 and pipeline.problem_seed(0, a[0]) == pipeline.problem_seed(0, a[0])
    assert pipeline.problem_seed(1, a[0]) != pipeline.problem_seed(0, a[0])


def test_cache_tag_isolates_smoke_drafts():
    from guide.pipeline import cache_dir
    cfg = {"paths": {"cache": "cache"}, "data": {"dataset": "gsm8k", "split": "dev"}}
    assert str(cache_dir(cfg)) == "cache/gsm8k_dev"
    assert str(cache_dir({**cfg, "data": {**cfg["data"], "cache_tag": "smoke"}})) == "cache/gsm8k_dev_smoke"


def test_budget_calibration_and_resolution(tmp_path):
    import yaml

    from guide import budgets

    rng = np.random.default_rng(0)
    drafts = [budgets.Draft(rng.random(40), [str(rng.integers(10)) if rng.random() < 0.2 else "w" for _ in range(40)])
              for _ in range(30)]
    for rule, target in [({"name": "topk"}, 0.30), ({"name": "thresh"}, 0.30), ({"name": "graded", "w": 0.2}, 0.15),
                         ({"name": "soft", "w": 0.2}, 0.45), ({"name": "random"}, 0.30),
                         ({"name": "graded", "w": 0.2, "specref_expand": True, "choose_from": "non_math"}, 0.50)]:
        out = budgets.calibrate(drafts, rule, target)
        assert abs(out["achieved"] - target) < 0.02, (rule, out)
    sr = budgets.calibrate(drafts, {"name": "topk"}, "specref")
    assert 0.6 < sr["target"] <= 1.0
    f = tmp_path / "budgets.yaml"
    f.write_text(yaml.safe_dump({"selective/graded/0.30": {"tau_lo": 0.42}}))
    cfg = {"run_name": "x", "target_share": 0.3, "mask": {"name": "graded", "tau_lo": "auto", "w": 0.2}}
    assert budgets.resolve(cfg, f)["tau_lo"] == 0.42
    with pytest.raises(ValueError, match="different dev cache tag"):
        budgets.resolve({**cfg, "data": {"split": "dev", "cache_tag": "tagged"}}, f)
    with pytest.raises(KeyError):
        budgets.resolve({**cfg, "target_share": 0.45}, f)


def _with_outcomes(d, rows, ids_sha="ids1", mask=None, target=None):
    (d / "outcomes.csv").write_text("id,before,after,masked_share\n" + "".join(
        f"p{i},{b},{a},0.3\n" for i, (b, a) in enumerate(rows)))
    man = json.loads((d / "manifest.json").read_text())
    man["ids_sha256"] = ids_sha
    if mask:
        man["config"]["mask"] = mask
    man["config"]["target_share"] = target
    (d / "manifest.json").write_text(json.dumps(man))


def test_rq2_paired_table(tmp_path):
    sel = {"specref_expand": False, "choose_from": "all"}
    # 4 wrong drafts, 4 right drafts. TopK fixes 1 and breaks 2; Graded fixes 2 and breaks 1.
    topk = [(0, 1), (0, 0), (0, 0), (0, 0), (1, 0), (1, 0), (1, 1), (1, 1)]
    graded = [(0, 1), (0, 1), (0, 0), (0, 0), (1, 0), (1, 1), (1, 1), (1, 1)]
    _with_outcomes(make_run(tmp_path, "t30", split="dev", rq="RQ2", rule="topk"), topk,
                   mask={"name": "topk", "k": 0.3, **sel}, target=0.3)
    _with_outcomes(make_run(tmp_path, "g30", split="dev", rq="RQ2", rule="graded"), graded,
                   mask={"name": "graded", "tau_lo": 0.4, "w": 0.2, **sel}, target=0.3)
    tex = tables.rq2_paired(load_runs(tmp_path / "results"), "dev")
    line = next(x for x in tex.splitlines() if x.startswith("Selective math & $\\rho = 0.30$ & Graded"))
    cells = line.split(" & ")
    assert cells[3] == "8" and cells[4].startswith("+25.0") and cells[5].startswith("+25.0")
    assert cells[6].startswith("-25.0")  # one fewer break out of four right drafts
    assert "% Runs: g30, t30" in tex
    # different problem subsets can't be paired
    d = tmp_path / "results" / "g30"
    _with_outcomes(d, graded, ids_sha="other", mask={"name": "graded", "tau_lo": 0.4, "w": 0.2, **sel}, target=0.3)
    with pytest.raises(tables.TableError, match="different problems"):
        tables.rq2_paired(load_runs(tmp_path / "results"), "dev")


def _fake_refine_setup(tmp_path, monkeypatch, fail_after=None):
    from guide import pipeline, refine

    cfg = {"run_name": "resume", "rq": "RQ1", "final": False, "score": "entropy", "target_share": None,
           "data": {"dataset": "gsm8k", "split": "test", "limit": 6},
           "mask": {"name": "topk", "k": 0.5, "specref_expand": False},
           "refine": {"steps": 8, "seeds": [0], "temperature": 0.0},
           "paths": {"cache": str(tmp_path / "cache"), "results": str(tmp_path / "results")}}
    ids = pipeline.run_ids(cfg)
    rows = []
    for k, pid in enumerate(ids):
        draft = f"so the answer is {k}"
        words = draft.split()
        spans, pos = [], 0
        for w in words:
            a = draft.index(w, pos)
            spans.append((a, a + len(w)))
            pos = a + len(w)
        rows.append({"id": pid, "question": f"q{k}", "draft": draft, "gold": str(k if k % 2 else k + 1),
                     "draft_correct": int(k % 2 == 1), "token_spans": spans, "entropy_norm": [0.1] * (len(words) - 1) + [0.9]})
    (tmp_path / "cache" / "gsm8k_test").mkdir(parents=True, exist_ok=True)
    (tmp_path / "cache" / "gsm8k_test" / "drafts.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    calls = {"n": 0}

    def fake_infill(model, tok, q, d, hide, steps, strength=None, temperature=0.0, seed=0, stats=None):
        calls["n"] += 1
        if fail_after is not None and calls["n"] > fail_after:
            raise KeyboardInterrupt("disconnected")
        stats["passes"] = 1
        k = int(q[1:])
        return f"so the answer is {k if k % 3 else k + 1}"

    monkeypatch.setattr(refine, "load_llada", lambda: (None, None))
    monkeypatch.setattr(refine, "tokenize_draft",
                        lambda tok, q, d: (None, None, next(r["token_spans"] for r in rows if r["draft"] == d)))
    monkeypatch.setattr(refine, "infill", fake_infill)
    return cfg, calls


def test_refine_resumes_after_an_interruption(tmp_path, monkeypatch):
    from guide import pipeline

    full_cfg, _ = _fake_refine_setup(tmp_path / "a", monkeypatch)
    expected = json.loads((pipeline.run_refine(full_cfg) / "metrics.json").read_text())

    cfg, _ = _fake_refine_setup(tmp_path / "b", monkeypatch, fail_after=3)
    with pytest.raises(KeyboardInterrupt):
        pipeline.run_refine(cfg)
    out = tmp_path / "b" / "results" / "resume"
    assert len((out / "per_problem.jsonl").read_text().splitlines()) == 3 and not (out / "metrics.json").exists()
    with (out / "per_problem.jsonl").open("a") as f:
        f.write('{"id": "half a line')  # a write cut off by the disconnect
    cfg, calls = _fake_refine_setup(tmp_path / "b", monkeypatch)
    pipeline.run_refine(cfg)
    assert calls["n"] == 3  # only the 3 unfinished problems ran again
    got = json.loads((out / "metrics.json").read_text())
    for key in ("n", "a0", "a", "fix_rate", "break_rate"):
        assert got[key] == expected[key]
    assert len((out / "per_problem.jsonl").read_text().splitlines()) == 6

    changed = {**cfg, "mask": {**cfg["mask"], "k": 0.3}}
    with pytest.raises(RuntimeError, match="different settings"):
        pipeline.run_refine(changed)


def test_draft_stage_only_drafts_missing_problems(tmp_path, monkeypatch):
    from guide import data, draft, pipeline

    cfg = {"run_name": "d", "stage": "draft", "data": {"dataset": "gsm8k", "split": "dev", "limit": 5},
           "draft": {"quant_4bit": True, "max_new_tokens": 8}, "paths": {"cache": str(tmp_path)}, "wandb": {}}
    ids = pipeline.run_ids(cfg)
    cfg["data"]["ids"] = ids[1:4]
    probs = [{"id": i, "index": 0, "question": "q", "answer": "#### 1"} for i in ids]
    monkeypatch.setattr(data, "load_gsm8k", lambda *a, **k: probs)
    seen = {}

    def fake_run(problems, out_dir, quant_4bit=True, max_new_tokens=256, append=False, prompt_name="current", score_drafts=True):
        seen["ids"], seen["append"] = [p["id"] for p in problems], append
        return out_dir

    monkeypatch.setattr(draft, "run", fake_run)
    d = pipeline.cache_dir(cfg)
    d.mkdir(parents=True)
    (d / "draft_settings.json").write_text(json.dumps(pipeline._draft_settings(cfg)))
    (d / "drafts.jsonl").write_text(json.dumps({"id": ids[0]}) + "\n" + json.dumps({"id": ids[1]}) + "\n" + '{"id": "cut')
    draft.save_hidden(d / "line_hidden.npz", {i: np.zeros((1, 4), np.float16) for i in ids[:2]})
    pipeline.run_draft(cfg)
    assert seen == {"ids": ids[2:4], "append": True}
    assert len((d / "drafts.jsonl").read_text().splitlines()) == 2  # the cut-off line was dropped


def test_compute_table_prices_colab_at_modal_rates(tmp_path):
    log = tmp_path / "log.csv"
    log.write_text("date,user,platform,gpu,job,config,run_name,seconds,gpu_hours,usd_estimate,notes\n"
                   "d,u,colab,A100-40GB,refine,c,r,7200,2.0,0.0,\n"
                   "d,u,modal,A10G,refine,c,r2,3600,1.0,1.1,\n")
    tex = tables.compute(log, {"modal": {"A100-40GB": 2.10, "A10G": 1.10}})
    assert "colab & A100-40GB & 1 & 2.00 & 0.00 & 4.20 \\\\" in tex
    assert "Total & & 2 & 3.00 & 1.10 & 5.30 \\\\" in tex


def test_project_compute_keeps_each_ledger_and_its_budget_separate(tmp_path, monkeypatch):
    import datetime as dt

    from guide import compute_log

    today = dt.date.today().isoformat()
    head = "date,user,platform,gpu,job,config,run_name,seconds,gpu_hours,usd_estimate,notes\n"
    (tmp_path / "docs").mkdir()
    main, other = tmp_path / "docs" / "main.csv", tmp_path / "docs" / "other.csv"
    main.write_text(head + f"{today},u,modal,L40S,refine,c,r,3600,1.0,2.0,\n"
                    f"{today},u,colab,A100-40GB,refine,c,r,3600,1.0,0.0,\n")
    other.write_text(head + f"{today},v,modal,L40S,refine,c,r,7200,2.0,4.0,\n")
    tex = tables.compute_project([("Main", main), ("Other", other)], {"modal": {"A100-40GB": 2.10, "L40S": 2.0}})
    assert "Main subtotal & & & 2 & 2.00 & 2.00 & 4.10 \\\\" in tex
    assert "Other & modal & L40S & 1 & 2.00 & 4.00 & 4.00 \\\\" in tex
    assert "Other subtotal & & & 1 & 2.00 & 4.00 & 4.00 \\\\" in tex
    assert "Project total & & & 3 & 4.00 & 6.00 & 8.10 \\\\" in tex
    # The Modal budget check reads only the ledger it is pointed at.
    monkeypatch.setenv("GUIDE_COMPUTE_LOG", str(main))
    assert compute_log.spent_this_month("modal") == 2.0
    monkeypatch.setenv("GUIDE_COMPUTE_LOG", str(other))
    assert compute_log.spent_this_month("modal") == 4.0


def test_compute_log_path_can_live_elsewhere(tmp_path, monkeypatch):
    from guide import compute_log

    target = tmp_path / "drive" / "compute_log.csv"
    monkeypatch.setenv("GUIDE_COMPUTE_LOG", str(target))
    compute_log.append("colab", "A100-40GB", "refine", "c.yaml", 3600, run_name="r")
    lines = target.read_text().splitlines()
    assert lines[0].startswith("date,user,platform") and ",colab,A100-40GB,refine,c.yaml,r," in lines[1]


def test_draft_resume_redrafts_drafts_without_hidden_states(tmp_path, monkeypatch):
    """A crash after 23 drafts but before the every-50 save leaves text rows with no hidden states.
    Those must be redrafted, not skipped, so the router never sees drafts without features."""
    from guide import data, draft, pipeline

    cfg = {"run_name": "d", "stage": "draft", "data": {"dataset": "gsm8k", "split": "dev", "limit": 30},
           "draft": {"quant_4bit": True, "max_new_tokens": 8}, "paths": {"cache": str(tmp_path)}, "wandb": {}}
    ids = pipeline.run_ids(cfg)
    monkeypatch.setattr(data, "load_gsm8k", lambda *a, **k: [{"id": i, "index": 0, "question": "q",
                                                               "answer": "#### 1"} for i in ids])
    seen = {}

    def fake_run(problems, out_dir, quant_4bit=True, max_new_tokens=256, append=False, prompt_name="current", score_drafts=True):
        seen["ids"] = [p["id"] for p in problems]
        return out_dir

    monkeypatch.setattr(draft, "run", fake_run)
    d = pipeline.cache_dir(cfg)
    d.mkdir(parents=True)
    (d / "draft_settings.json").write_text(json.dumps(pipeline._draft_settings(cfg)))
    (d / "drafts.jsonl").write_text("".join(json.dumps({"id": i}) + "\n" for i in ids[:23]))
    draft.save_hidden(d / "line_hidden.npz", {i: np.zeros((1, 4), np.float16) for i in ids[:20]})
    pipeline.run_draft(cfg)
    assert seen["ids"] == ids[20:]  # drafts 21-23 had text but no hidden states
    assert len((d / "drafts.jsonl").read_text().splitlines()) == 20

    (d / "line_hidden.npz").write_bytes(b"not a zip file")  # a save cut off mid-write
    pipeline.run_draft(cfg)
    assert seen["ids"] == ids  # nothing trustworthy left, so everything is redrafted


def test_save_hidden_is_atomic_and_roundtrips(tmp_path):
    from guide import draft

    npz = tmp_path / "line_hidden.npz"
    draft.save_hidden(npz, {"a": np.ones((2, 3), np.float16)})
    assert set(draft.load_hidden(npz)) == {"a"} and not (tmp_path / "line_hidden.partial.npz").exists()
    assert draft.load_hidden(tmp_path / "missing.npz") == {}


@pytest.mark.parametrize(("correct", "undefined_rate"), [(1, "fix_rate"), (0, "break_rate")])
def test_smoke_metrics_with_empty_group_are_valid_json(tmp_path, monkeypatch, correct, undefined_rate):
    from guide import pipeline

    cfg, _ = _fake_refine_setup(tmp_path, monkeypatch)
    drafts = pipeline.cache_dir(cfg) / "drafts.jsonl"
    rows = [json.loads(line) for line in drafts.read_text().splitlines()]
    for row in rows:
        row["gold"] = row["draft"].split()[-1] if correct else "-10"
    drafts.write_text("".join(json.dumps(row) + "\n" for row in rows))
    raw = (pipeline.run_refine(cfg) / "metrics.json").read_text()
    assert "NaN" not in raw
    assert json.loads(raw)[undefined_rate] is None


def test_signed_points_never_prints_negative_zero():
    from guide.tables import signed_points
    assert signed_points(-1.9e-17) == "0.0"
    assert signed_points(0.0) == "0.0"
    assert signed_points(0.0004) == "0.0"
    assert signed_points(0.0384) == "+3.8"
    assert signed_points(-0.0128) == "-1.3"


def test_decomposition_distinguishes_fixed_rule_components_on_dev(tmp_path):
    for name, switch, acc in [
        ("both", {}, 0.51),
        ("window", {"position_cutoff": None}, 0.52),
        ("suffix", {"math_expand": False}, 0.53),
    ]:
        folder = make_run(tmp_path, name, split="dev", rq="RQ3", rule="none", a=acc)
        path = folder / "manifest.json"
        manifest = json.loads(path.read_text())
        manifest["config"]["mask"].update(switch)
        path.write_text(json.dumps(manifest))

    rows = load_runs(tmp_path / "results")
    tex = tables.decomposition(rows, "dev")
    assert "Fixed rules only & 0.62 & 51.0" in tex
    assert "Math window only & 0.62 & 52.0" in tex
    assert "Tail only & 0.62 & 53.0" in tex
    assert "Math window only" not in tables.decomposition(rows, "test")
    assert "Tail only" not in tables.decomposition(rows, "test")


def test_placement_confirmation_reads_the_summary(tmp_path):
    import json

    from guide.tables import placement_confirmation
    assert "--" in placement_confirmation(tmp_path)
    arm = {"n": 199, "fixed_events": 52, "entropy_events": 26, "difference_points": 13.07,
           "paired_bootstrap_ci95_points": [6.53, 19.6], "exact_mcnemar_p": 0.000156}
    s = {"n": 400, "pilot_n_excluded": 100, "refine_steps": 64, "scorer_version": "gsm8k-v3",
         "preregistration_commit": "54a38c5abc", "primary_fixed_minus_entropy_fix_rate": arm,
         "secondary_fixed_minus_entropy_break_rate": dict(arm, n=201, fixed_events=15, entropy_events=5,
                                                          exact_mcnemar_p=0.0129),
         "secondary_fixed_minus_entropy_accuracy": dict(arm, n=400, exact_mcnemar_p=0.0519)}
    (tmp_path / "t2_confirm400_summary.json").write_text(json.dumps(s))
    t = placement_confirmation(tmp_path)
    assert "52/199 (26.1)" in t and "26/199 (13.1)" in t and "15/201 (7.5)" in t
    assert "+13.1" in t and "$<$0.001" in t and "0.013" in t and "0.052" in t


def test_code_control_reads_base_and_plus_and_leaves_missing_planned(tmp_path):
    import json

    from guide.tables import code_control
    d = tmp_path / "t3b_mbpp_validation"
    d.mkdir()
    (d / "paired_summary.json").write_text(json.dumps({
        "metrics": {"n": 90, "a0": 1 / 3, "a": 0.3, "n_wrong": 60, "n_right": 30},
        "mcnemar": {"n01": 1, "n10": 4, "p": 0.375}, "mean_mask_share": 0.7997}))
    h = tmp_path / "t3b_humaneval_specref_cut_test"
    h.mkdir()
    (h / "base_summary.json").write_text(json.dumps({
        "metrics": {"n": 164, "a0": 75 / 164, "a": 68 / 164, "n_wrong": 89, "n_right": 75},
        "mcnemar": {"n01": 3, "n10": 10, "p": 0.0923}, "mean_mask_share": 0.79}))
    (h / "plus_summary.json").write_text(json.dumps({
        "metrics": {"n": 164, "a0": 65 / 164, "a": 60 / 164, "n_wrong": 99, "n_right": 65},
        "mcnemar": {"n01": 3, "n10": 8, "p": 0.2266}}))
    t = code_control(tmp_path)
    assert "MBPP validation & 90 & 0.80 & 33.3 & 30.0 & 1/60 & 4/30 & 0.38" in t
    assert "HumanEval & 164 & 0.79 & 45.7 & 41.5 & 3/89 & 10/75 & 0.092" in t
    # Plus reuses the base run's hidden share, since it grades the same edits.
    assert "HumanEval+ & 164 & 0.79 & 39.6 & 36.6 & 3/99 & 8/65 & 0.23" in t
    assert "MBPP test & -- & -- & -- & -- & -- & -- & --" in t


def test_soft_touched_reports_strength_and_touched_share(tmp_path):
    import json

    from guide.tables import soft_touched
    arena = {"topk": {"run": "a", "audit": {"mean_strength": 0.295, "touched_share": 0.295}},
             "soft": {"run": "b", "audit": {"mean_strength": 0.295, "touched_share": 0.98}}}
    (tmp_path / "t2_middle_checks.json").write_text(json.dumps({"arenas": {"Selective math": arena}}))
    t = soft_touched(tmp_path)
    assert "TopK" not in t.split("\\hline", 2)[2]
    assert "Selective & Soft & " in t and "& 0.98" in t
    assert "All math hidden & Soft & -- & --" in t


def test_compute_projection_multiplies_measured_unit_costs(tmp_path):
    from guide.tables import compute_projection
    log = tmp_path / "log.csv"
    log.write_text("date,user,platform,gpu,job,config,run_name,seconds,gpu_hours,usd_estimate,notes\n"
                   "d,u,modal,L40S,refine,c,unit_a_0,0,1.0,1.95,\n"
                   "d,u,modal,cpu-sandbox,grade,c,grade_a,0,0,0.20,\n")
    plan = {"units": {"u": {"run_prefixes": ["unit_a_"], "problems": 100},
                      "g": {"run_prefixes": ["grade_a"], "gpu": "cpu-sandbox", "per": "run", "runs": 1}},
            "tiers": [{"name": "T", "experiments": [
                {"label": "E", "unit": "u", "grading": "g", "runs": 2, "problems": 50}]}]}
    t = compute_projection(log, plan, {"modal": {"L40S": 1.95}})
    # 2 runs x 50 problems x 0.01 h = 1.0 h, $1.95 GPU + 2 x $0.20 grading = $2.35
    assert "E & 2 $\\times$ 50 & 1.0 & 2 \\\\" in t
    assert "\\textit{T} & & \\textit{1.0} & \\textit{2}" in t


def test_compute_projection_applies_scale(tmp_path):
    from guide.tables import compute_projection
    log = tmp_path / "log.csv"
    log.write_text("date,user,platform,gpu,job,config,run_name,seconds,gpu_hours,usd_estimate,notes\n"
                   "d,u,modal,L40S,refine,c,unit_a_0,0,1.0,1.95,\n")
    plan = {"units": {"u": {"run_prefixes": ["unit_a_"], "problems": 100}},
            "tiers": [{"name": "T", "experiments": [{"label": "E", "unit": "u", "scale": 2, "runs": 1, "problems": 100}]}]}
    assert "E & 1 $\\times$ 100 & 2.0 & 4" in compute_projection(log, plan, {"modal": {"L40S": 1.95}})
    plan["tiers"][0]["experiments"][0] = {"label": "F", "unit": "u", "runs": 1, "problems": 100,
                                          "extra": [{"unit": "u", "runs": 1, "problems": 50}]}
    assert "F & 1 $\\times$ 100 & 1.5 & 3" in compute_projection(log, plan, {"modal": {"L40S": 1.95}})
