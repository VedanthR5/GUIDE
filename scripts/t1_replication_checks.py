"""CPU checks for the T1 test replication and the first RQ2 dev point (selective math, rho = 0.30).

    python scripts/t1_replication_checks.py

Needs the five finished runs in results/ and the frozen caches in cache/ (download them from the
guide-data volume). Writes results/<run>/verification.json for each run, results/t1_replication_checks.json
for the cross-run checks, and results/specref_topk_s64_test/spot_check.csv for the human spot-check.
No inference, no scorer change, no tuning: the test results are read, never used to choose anything.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from guide import budgets, tables  # noqa: E402
from guide.answers import (  # noqa: E402
    SCORER_VERSION,
    SCORING_STOP_STRINGS,
    STOP_STRINGS,
    extract_with_method,
    normalize_number,
)
from guide.config import load_config  # noqa: E402
from guide.evaluate import bootstrap_ci, check_eq1, fix_break, mcnemar_exact  # noqa: E402
from guide.pipeline import cache_dir, ids_sha256, run_ids  # noqa: E402
from guide.results_index import load_runs  # noqa: E402

RESULTS = ROOT / "results"
TEST_RUNS = ["specref_topk_s64_test", "specref_topk_s8_test"]
DEV_RUNS = ["m_sel_topk_30_dev", "m_sel_graded_30_dev", "m_sel_random_30_dev"]
SHARE_TOL = 0.01
PAPER_TOL_POINTS = 3.0
SPOT_SEED, SPOT_N = 10423, 10
PR12_REVIEWS = ["results/t1_dev_draft_v3/fresh_unseen_review", "results/t1_dev_draft_v3/changed_review",
                "results/decomp_specref_dev/edit_review"]
EXTRA_SCORING_MARKERS = [m for m in SCORING_STOP_STRINGS if m not in STOP_STRINGS]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def answer_str(value) -> str | None:
    return str(value) if value is not None else None


def ci(values) -> list[float]:
    return list(bootstrap_ci(np.asarray(values, dtype=float)))


def verify_run(name: str, *, write: bool = True, mask_replay: dict | None = None) -> tuple[dict, dict]:
    """Recompute every outcome and metric of one run from its per-problem file and the frozen cache."""
    cfg = load_config(ROOT / "configs" / f"{name}.yaml")
    cfg["paths"] = {"cache": str(ROOT / "cache"), "results": str(RESULTS)}
    run = RESULTS / name
    man = json.loads((run / "manifest.json").read_text())
    metrics = json.loads((run / "metrics.json").read_text())
    pp = jsonl(run / "per_problem.jsonl")
    drafts_file = cache_dir(cfg) / "drafts.jsonl"
    drafts = {r["id"]: r for r in jsonl(drafts_file)}
    ids = run_ids(cfg)
    seeds = cfg["refine"].get("seeds", [0])
    steps = cfg["refine"]["steps"]

    got = [p["id"] for p in pp]
    dupes = [i for i, c in Counter(got).items() if c > 1]
    assert not dupes and got == ids, f"{name}: per-problem IDs differ from the requested IDs"
    assert man["ids_sha256"] == ids_sha256(ids) and man["n"] == len(ids) == metrics["n"]
    assert digest(drafts_file).startswith(man["drafts_sha256"]), f"{name}: drafts hash differs from the manifest"
    assert man["scorer_version"] == SCORER_VERSION and man["seeds"] == len(seeds)
    assert man["config"]["mask"] == budgets.resolve(cfg), f"{name}: mask settings differ from the config"
    assert man["config"]["refine"] == cfg["refine"] and man["config"]["data"] == cfg["data"]

    rule = man["config"]["mask"]
    free_arena = rule.get("choose_from", "all") == "non_math"  # all math hidden: the target is the free share
    soft = rule["name"] == "soft"
    if soft:
        assert mask_replay is not None, "Soft verification needs a weighted CPU mask replay"
    free_shares, count_checks = [], 0
    before, after, shares, passes_ok, marker_hits = [], [], [], 0, {m: [] for m in EXTRA_SCORING_MARKERS}
    for p in pp:
        d = drafts[p["id"]]
        gold = normalize_number(d["gold"])
        value, method = extract_with_method(d["draft"])
        b = int(value is not None and value == gold)
        assert (p["before"], p["draft_extracted_answer"], p["draft_extract_method"]) == (b, answer_str(value), method), p["id"]
        assert [e["seed"] for e in p["seed_edits"]] == seeds
        corrects = []
        for e in p["seed_edits"]:
            v, m = extract_with_method(e["edited"])
            c = int(v is not None and v == gold)
            assert (e["correct"], e["extracted_answer"], e["extract_method"], e["scorer_version"]) == \
                (c, answer_str(v), m, SCORER_VERSION), (p["id"], e["seed"])
            corrects.append(c)
            for marker in marker_hits:
                if marker in e["edited"]:
                    marker_hits[marker].append(p["id"])
        assert abs(p["after"] - float(np.mean(corrects))) < 1e-12, p["id"]
        assert (p["extracted_answer"], p["edited"]) == (p["seed_edits"][0]["extracted_answer"], p["seed_edits"][0]["edited"])
        counts = p["counts"] if isinstance(p["counts"], list) else [p["counts"]]
        assert len(counts) == len(seeds)
        touched = float(np.mean([c["hidden"] / c["tokens"] if c["tokens"] else 0.0 for c in counts]))
        assert abs(touched - p["touched_share"]) < 1e-12, p["id"]
        replay = mask_replay[p["id"]] if mask_replay is not None else None
        if replay is not None:
            assert all(p[k] == replay[k] for k in ("counts", "masked_view")), p["id"]
        share = replay["masked_share"] if soft else touched
        assert abs(share - p["masked_share"]) < 1e-12, p["id"]
        expected_passes = float(np.mean([min(steps, c["hidden"]) for c in counts]))
        passes_ok += int(abs(expected_passes - p["forward_passes"]) < 1e-12)
        if free_arena:  # the fixed rules hide their tokens, and the rule picks only among the rest
            assert all(c["candidates"] == c["tokens"] - c["fixed_rules"] and c["hidden"] == c["picked"] + c["fixed_rules"]
                       for c in counts), p["id"]
            fs = [c["picked"] / c["candidates"] for c in counts if c["candidates"]]
            if soft and fs:
                fs = [replay["free_masked_share"]]
            assert (p["free_masked_share"] is None) if not fs else abs(float(np.mean(fs)) - p["free_masked_share"]) < 1e-12, p["id"]
            if fs:
                free_shares.append(float(np.mean(fs)))
        if rule["name"] == "fixed_count":  # every draft hides exactly its count (or every candidate, if fewer)
            assert all(c["picked"] == c["hidden"] == min(c["count_target"], c["candidates"]) for c in counts), p["id"]
            count_checks += 1
        if rule["name"] == "none":  # fixed rules only
            assert all(c["picked"] == 0 and c["hidden"] == c["fixed_rules"] for c in counts), p["id"]
            count_checks += 1
        before.append(b)
        after.append(p["after"])
        shares.append(share)
    assert passes_ok == len(pp), f"{name}: forward passes differ from min(S, hidden tokens)"

    before, after = np.array(before, dtype=float), np.array(after, dtype=float)
    fb = fix_break(before, after)
    for key in ("a0", "a", "fix_rate", "break_rate", "n_wrong", "n_right"):
        assert abs(getattr(fb, key) - metrics[key]) < 1e-12, (name, key)
    eq1 = fb.a0 + (1 - fb.a0) * fb.fix_rate - fb.a0 * fb.break_rate
    assert check_eq1(fb) and abs(eq1 - metrics["a"]) < 1e-12
    for key, vals in [("a0_ci95", before), ("a_ci95", after), ("f_ci95", after[before == 0]),
                      ("b_ci95", 1 - after[before == 1])]:
        assert np.allclose(ci(vals), metrics[key], atol=1e-12), (name, key)
    secs = [p["seconds"] for p in pp]
    passes = [p["forward_passes"] for p in pp]
    assert abs(np.mean(shares) - metrics["masked_share"]) < 1e-12
    assert abs(np.mean([p["touched_share"] for p in pp]) - metrics["touched_share"]) < 1e-12
    assert abs(np.mean(secs) - metrics["seconds_per_problem"]) < 1e-9
    assert abs(np.mean(passes) - metrics["forward_passes_mean"]) < 1e-12
    with (run / "outcomes.csv").open() as f:
        out_rows = list(csv.DictReader(f))
    assert [r["id"] for r in out_rows] == ids
    assert all(abs(float(r["after"]) - a) < 1e-5 and int(r["before"]) == b
               for r, a, b in zip(out_rows, after, before, strict=True))

    single = len(seeds) == 1
    target = cfg.get("target_share")
    realized = float(np.mean(shares))
    extra = {}
    if free_arena:
        assert abs(float(np.mean(free_shares)) - metrics["free_masked_share"]) < 1e-12
        assert len(pp) - len(free_shares) == metrics["drafts_without_free_tokens"]
        realized = float(np.mean(free_shares))
        extra = {"share_measure": "free_masked_share (share of the tokens the fixed rules leave visible, "
                                  "averaged over drafts that have any)",
                 "free_masked_share": realized, "drafts_without_free_tokens": len(pp) - len(free_shares),
                 "free_masked_share_ci95": ci(free_shares)}
    if count_checks:
        extra["per_draft_count_checks_verified"] = count_checks
    result = {
        "run_name": name, "n": len(pp), "seeds": seeds, "steps": steps, "scorer_version": SCORER_VERSION,
        "drafts_sha256": digest(drafts_file), "ids_sha256": man["ids_sha256"], "git_sha": man["git_sha"],
        "per_problem_sha256": digest(run / "per_problem.jsonl"),
        "requested_ids_each_once": True, "v3_draft_and_edit_readings_verified": len(pp) * (1 + len(seeds)),
        "metrics_recomputed": True, "eq1_verified": True, "eq1_rhs": eq1, "bootstrap_intervals_verified": True,
        "mask_counts_and_passes_verified": len(pp),
        "a0": fb.a0, "a": fb.a, "fix_rate": fb.fix_rate, "break_rate": fb.break_rate,
        "n_wrong": fb.n_wrong, "n_right": fb.n_right,
        "fixes": int(after[before == 0].sum()) if single else None,
        "breaks": int((1 - after[before == 1]).sum()) if single else None,
        "per_seed_fixes_breaks": {str(s): [sum(p["seed_edits"][k]["correct"] for p in pp if p["before"] == 0),
                                          sum(1 - p["seed_edits"][k]["correct"] for p in pp if p["before"] == 1)]
                                  for k, s in enumerate(seeds)},
        "masked_share": float(np.mean(shares)), "target_share": target,
        "share_within_tolerance": (abs(realized - target) <= SHARE_TOL) if target is not None else None,
        "seconds_per_problem": float(np.mean(secs)), "seconds_total": float(np.sum(secs)),
        "forward_passes_mean": float(np.mean(passes)),
        "bootstrap_ci95": {"seconds": ci(secs), "forward_passes": ci(passes), "masked_share": ci(shares)},
        "scoring_marker_hits_on_edits": marker_hits,
        **extra,
    }
    if write:
        write_json(run / "verification.json", result)
    return result, {"pp": pp, "drafts": drafts}


def test_replication(v: dict, loaded: dict) -> dict:
    s64, s8 = v["specref_topk_s64_test"], v["specref_topk_s8_test"]
    handoff = json.loads((RESULTS / "t1_test_draft/manifest.json").read_text())["file_sha256"]["drafts.jsonl"]
    b64 = {p["id"]: p["before"] for p in loaded["specref_topk_s64_test"]["pp"]}
    b8 = {p["id"]: p["before"] for p in loaded["specref_topk_s8_test"]["pp"]}
    pair = {"same_ids_sha256": s64["ids_sha256"] == s8["ids_sha256"],
            "same_drafts_sha256": s64["drafts_sha256"] == s8["drafts_sha256"] == handoff,
            "drafts_match_handoff_manifest": s64["drafts_sha256"] == handoff,
            "same_a0": s64["a0"] == s8["a0"], "same_draft_outcome_every_problem": b64 == b8}
    assert all(pair.values()), pair
    paper = yaml.safe_load((ROOT / "docs/reference_results.yaml").read_text())["specref"]["gsm8k"]

    def vs_paper(ours: float, lo: float, hi: float, paper_pct: float | None) -> dict:
        if paper_pct is None:
            return {"paper_pct": None}
        diff = 100 * ours - paper_pct
        return {"paper_pct": paper_pct, "ours_pct": 100 * ours, "ci95_pct": [100 * lo, 100 * hi],
                "diff_points": diff, "within_3_points": abs(diff) <= PAPER_TOL_POINTS,
                "paper_inside_our_ci": 100 * lo <= paper_pct <= 100 * hi}

    m64 = json.loads((RESULTS / "specref_topk_s64_test/metrics.json").read_text())
    m8 = json.loads((RESULTS / "specref_topk_s8_test/metrics.json").read_text())
    return {"pairing": pair, "a0": s64["a0"], "ids_sha256": s64["ids_sha256"], "drafts_sha256": s64["drafts_sha256"],
            "a0_vs_paper": vs_paper(m64["a0"], *m64["a0_ci95"], paper.get("phi2_draft_a")),
            "s64_a_vs_paper": vs_paper(m64["a"], *m64["a_ci95"], paper.get("specref_s64_a")),
            "s8_a_vs_paper": vs_paper(m8["a"], *m8["a_ci95"], paper.get("specref_s8_a")),
            "rq1_criterion": "S = 64 A within 3 points of the paper's 54.28%",
            "paper_source": yaml.safe_load((ROOT / "docs/reference_results.yaml").read_text())["specref"]["source"]}


RQ2_CRITERION = "Graded lowers B vs TopK with F within 3 points and A no lower (docs/research_questions.md)"
POWER_NOTE = ("100-problem dev pilot. Proposal: if 10 to 20% of problems change outcome, 1,319 problems detect "
              "2.4 to 3.4 points at 80% power. Scaled to 100 problems, about 9 to 12 points (decisions.md, "
              "2026-11-17 night). A non-significant result here is not evidence of no effect.")


def paired(name: str, ref_name: str, loaded: dict, rows: dict) -> dict:
    """Run minus reference on the same problems, seed-averaged per problem: delta A, F, B in points,
    paired 95% bootstrap, plus the cells rq2_paired_dev.tex shows for the pair."""
    ref = {p["id"]: p for p in loaded[ref_name]["pp"]}
    other = {p["id"]: p for p in loaded[name]["pp"]}
    ids = sorted(ref)
    assert sorted(other) == ids and all(other[i]["before"] == ref[i]["before"] for i in ids)
    before = np.array([ref[i]["before"] for i in ids], dtype=float)
    da = np.array([other[i]["after"] - ref[i]["after"] for i in ids])
    out = {}
    for key, vals in [("delta_a", da), ("delta_f", da[before == 0]), ("delta_b", -da[before == 1])]:
        lo, hi = bootstrap_ci(vals)
        out[key] = {"points": 100 * float(vals.mean()), "ci95_points": [100 * lo, 100 * hi]}
    out["n"] = len(ids)
    out["table_cells"] = tables._paired_cells(rows[name], rows[ref_name])  # what rq2_paired_dev.tex shows
    return out


def rq2_criterion(graded: dict) -> dict:
    criterion = {"lowers_b": graded["delta_b"]["points"] < 0,
                 "f_within_3_points": abs(graded["delta_f"]["points"]) <= 3.0,
                 "a_no_lower": graded["delta_a"]["points"] >= 0}
    criterion["met_on_point_estimates"] = all(criterion.values())
    return criterion


def seed0_mcnemar(topk_name: str, graded_name: str, v: dict, loaded: dict) -> tuple[dict, dict]:
    """Exact McNemar on 0/1 outcomes: TopK (one deterministic run) vs Graded seed 0, and discordant counts per seed."""
    topk = {p["id"]: p for p in loaded[topk_name]["pp"]}
    graded_pp = {p["id"]: p for p in loaded[graded_name]["pp"]}
    ids = sorted(topk)
    topk01 = np.array([topk[i]["seed_edits"][0]["correct"] for i in ids])
    per_seed = {}
    for k, seed in enumerate(v[graded_name]["seeds"]):
        g = np.array([graded_pp[i]["seed_edits"][k]["correct"] for i in ids])
        assert graded_pp[ids[0]]["seed_edits"][k]["seed"] == seed
        per_seed[str(seed)] = {"discordant": int((g != topk01).sum()), "n01_topk_wrong_graded_right": int(((topk01 == 0) & (g == 1)).sum()),
                               "n10_topk_right_graded_wrong": int(((topk01 == 1) & (g == 0)).sum())}
    g0 = np.array([graded_pp[i]["seed_edits"][0]["correct"] for i in ids])
    mc = mcnemar_exact(topk01, g0)
    return ({"label": "seed 0", "comparison": f"TopK (one deterministic run) vs Graded seed 0, same {len(ids)} IDs",
             "n01_topk_wrong_graded_right": mc["n01"], "n10_topk_right_graded_wrong": mc["n10"],
             "discordant": mc["n01"] + mc["n10"], "discordant_share": (mc["n01"] + mc["n10"]) / len(ids),
             "p_exact": mc["p"]}, per_seed)


def rq2_pilot(v: dict, loaded: dict) -> dict:
    budgets_meta = yaml.safe_load((ROOT / "configs/budgets_dev.yaml").read_text())["meta"]
    baseline = json.loads((RESULTS / "decomp_specref_dev/manifest.json").read_text())
    for name in DEV_RUNS:
        assert v[name]["ids_sha256"] == baseline["ids_sha256"] == budgets_meta["ids_sha256"], name
        assert v[name]["drafts_sha256"].startswith(baseline["drafts_sha256"]), name
        assert v[name]["drafts_sha256"].startswith(budgets_meta["drafts_sha256"]), name
    rows = {r["run_name"]: r for r in load_runs(RESULTS, ROOT / "docs/compute_log.csv")}
    graded = paired("m_sel_graded_30_dev", "m_sel_topk_30_dev", loaded, rows)
    mc, per_seed = seed0_mcnemar("m_sel_topk_30_dev", "m_sel_graded_30_dev", v, loaded)
    return {
        "shares": {n: {"masked_share": v[n]["masked_share"], "target": v[n]["target_share"],
                       "within_0.01": v[n]["share_within_tolerance"]} for n in DEV_RUNS},
        "metrics": {n: {k: v[n][k] for k in ("a0", "a", "fix_rate", "break_rate", "n_wrong", "n_right")} for n in DEV_RUNS},
        "graded_minus_topk": graded, "random_minus_topk": paired("m_sel_random_30_dev", "m_sel_topk_30_dev", loaded, rows),
        "rq2_criterion": RQ2_CRITERION,
        "rq2_criterion_on_point_estimates": rq2_criterion(graded),
        "mcnemar_seed0": mc,
        "discordant_by_graded_seed": per_seed,
        "power_note": POWER_NOTE,
    }


HUMAN = re.compile(r"^\s*(answer|none|incomplete|ambiguous)\b\s*([^;]*)")
DURATION = re.compile(r"^(\d+)\s*hours?\s+and\s+(\d+)\s*minutes?")
FIRST_NUMBER = re.compile(r"[+-]?\$?\d[\d,]*(?:\.\d+)?")


def human_reading(cell: str):
    """Status and value from a human_confirm cell such as 'answer 3200; ...' or 'none; ...'."""
    m = HUMAN.match(cell)
    if not m:
        raise ValueError(f"unreadable human_confirm cell: {cell!r}")
    status, rest = m.group(1), m.group(2).strip()
    if status != "answer":
        return status, None
    dur = DURATION.match(rest)
    if dur:  # '2 hours and 15 minutes' read in hours, as the cell itself states
        return status, normalize_number(dur.group(1)) + normalize_number(dur.group(2)) / 60
    num = FIRST_NUMBER.search(rest)
    return status, normalize_number(num.group(0)) if num else None


def pr12_flips() -> dict:
    gold = {r["id"]: normalize_number(r["gold"]) for r in jsonl(ROOT / "cache/gsm8k_dev_t1_frozen_v2_cap384/drafts.jsonl")}
    out = {}
    for folder in PR12_REVIEWS:
        path = ROOT / folder
        summary = json.loads((path / "summary.json").read_text())
        with (path / "disagreements.csv").open() as f:
            disputes = list(csv.DictReader(f))
        assert all(r["human_confirm"].strip() for r in disputes), f"{folder}: a dispute has no human call"
        reviewer_flips, human_flips, readings = [], [], []
        for r in disputes:
            g = gold[r["id"]]
            parser_ok = normalize_number(r["extractor_answer"] or None) == g
            if not r["validation_error"]:
                reviewer_ok = r["status"] == "answer" and normalize_number(r["answer"]) == g
                if reviewer_ok != parser_ok:
                    reviewer_flips.append(r["id"])
            status, value = human_reading(r["human_confirm"])
            human_ok = status == "answer" and value == g
            if human_ok != parser_ok:
                human_flips.append(r["id"])
            readings.append({"id": r["id"], "parser": r["extractor_answer"] or None, "reviewer_status": r["status"],
                             "reviewer_answer": r["answer"] or None, "reviewer_valid": not r["validation_error"],
                             "human_status": status, "human_value": answer_str(value),
                             "gold": answer_str(g), "parser_correct": parser_ok, "human_correct": human_ok})
        assert reviewer_flips == summary["correctness_label_flip_ids"], folder
        out[folder] = {"n": summary["n"], "reviewer_valid_n": summary["valid"],
                       "reviewer_only_flips": len(reviewer_flips), "reviewer_only_flip_ids": reviewer_flips,
                       "after_human_n": summary["n"], "after_human_flips": len(human_flips),
                       "after_human_flip_ids": human_flips, "human_calls_applied": len(disputes),
                       "random_sample": "passed" in summary, "readings": readings}
    out["method"] = ("Each human_confirm call replaces the blind reviewer's reading on its disputed row. Rows where the "
                     "reviewer agreed with the parser keep that shared reading. Gold is joined after the readings. "
                     "A flip is a row where the human (or reviewer) reading and the frozen v3 parser disagree on "
                     "correctness. Scores are unchanged.")
    return out


def spot_check(loaded: dict) -> dict:
    pp = loaded["specref_topk_s64_test"]["pp"]
    drafts = loaded["specref_topk_s64_test"]["drafts"]
    picks = sorted(np.random.default_rng(SPOT_SEED).choice(len(pp), size=SPOT_N, replace=False).tolist())
    path = RESULTS / "specref_topk_s64_test/spot_check.csv"
    if path.exists():  # never rewrite it: the human_check column holds a person's adjudications
        with path.open() as f:
            kept = [r["id"] for r in csv.DictReader(f)]
        assert kept == [pp[k]["id"] for k in picks], f"{path} holds different problems than seed {SPOT_SEED} picks"
        return {"file": str(path.relative_to(ROOT)), "seed": SPOT_SEED, "n": SPOT_N, "ids": kept}
    fields =["id", "question", "draft", "edit", "gold", "draft_extracted_answer", "edit_extracted_answer", "human_check"]
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for k in picks:
            p = pp[k]
            d = drafts[p["id"]]
            w.writerow({"id": p["id"], "question": d["question"], "draft": d["draft"], "edit": p["edited"],
                        "gold": d["gold"], "draft_extracted_answer": p["draft_extracted_answer"] or "",
                        "edit_extracted_answer": p["extracted_answer"] or "", "human_check": ""})
    return {"file": str(path.relative_to(ROOT)), "seed": SPOT_SEED, "n": SPOT_N, "ids": [pp[k]["id"] for k in picks]}


def main() -> None:
    verified, loaded = {}, {}
    for name in TEST_RUNS + DEV_RUNS:
        verified[name], loaded[name] = verify_run(name)
    report = {"scorer_version": SCORER_VERSION, "test_replication": test_replication(verified, loaded),
              "rq2_pilot_dev": rq2_pilot(verified, loaded), "pr12_blind_check_flips": pr12_flips(),
              "spot_check": spot_check(loaded),
              "runs": {n: {k: verified[n][k] for k in ("masked_share", "seconds_per_problem", "forward_passes_mean",
                                                       "bootstrap_ci95", "a0", "a", "fix_rate", "break_rate",
                                                       "fixes", "breaks", "per_seed_fixes_breaks")}
                       for n in verified}}
    write_json(RESULTS / "t1_replication_checks.json", report)
    print(json.dumps({k: report[k] for k in ("test_replication", "rq2_pilot_dev")}, indent=2, default=str))


if __name__ == "__main__":
    main()
