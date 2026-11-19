"""CPU checks for the T2 dev runs: all-math-hidden RQ2, selective rho = 0.45, and the RQ3 decomposition.

    python scripts/t2_dev_checks.py
    python scripts/t2_dev_checks.py --middle  # Thresh and Soft, including the tokenizer audit

Needs the finished runs in results/ (download them from the guide-data volume) and the frozen dev cache in
cache/. Each run gets the same checks as scripts/t1_replication_checks.py (verify_run), written to
results/<run>/verification.json. Writes results/t2_dev_checks.json with the cross-run checks, the paired
Graded - TopK comparisons with an exact McNemar test on Graded seed 0, and the decomposition rows next to
full SpecRef (decomp_specref_dev). Dev only, no inference, no tuning. Runs that have not finished are listed
as missing.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_replication_checks as t1  # noqa: E402
from t1_replication_checks import RESULTS, ROOT, jsonl, write_json  # noqa: E402

from guide.results_index import load_runs  # noqa: E402

REF = "decomp_specref_dev"  # full SpecRef on the shared 100, the RQ3 reference row
# (arena, budget label, TopK run, Graded run), main priority first
PAIRS = [("All math hidden", "rho_free = 0.50", "m_nm_topk_50_dev", "m_nm_graded_50_dev"),
         ("All math hidden", "rho_free = 0.25", "m_nm_topk_25_dev", "m_nm_graded_25_dev"),
         ("All math hidden", "rho_free = 0.75", "m_nm_topk_75_dev", "m_nm_graded_75_dev"),
         ("Selective math", "rho = 0.45", "m_sel_topk_45_dev", "m_sel_graded_45_dev")]
DECOMP = [("Fixed rules only", "decomp_fixed_only_dev"), ("TopK 60% only", "decomp_entropy_only_dev"),
          ("Entropy, fixed rules' count", "decomp_count_entropy_dev"),
          ("Random, fixed rules' count", "decomp_count_random_dev")]
COUNT_RUNS = ["decomp_count_entropy_dev", "decomp_count_random_dev"]
RUNS = [n for _, _, a, b in PAIRS for n in (a, b)] + [n for _, n in DECOMP]


def counts_by_id(pp: list[dict]) -> dict[str, list[dict]]:
    return {p["id"]: (p["counts"] if isinstance(p["counts"], list) else [p["counts"]]) for p in pp}


def main() -> None:
    present = [n for n in RUNS if (RESULTS / n / "metrics.json").exists()]
    missing = [n for n in RUNS if n not in present]
    verified, loaded = {}, {}
    for name in present:
        verified[name], loaded[name] = t1.verify_run(name)

    # Pairing: the same 100 problems and drafts as full SpecRef and the calibration
    budgets_meta = yaml.safe_load((ROOT / "configs/budgets_dev.yaml").read_text())["meta"]
    ref_man = json.loads((RESULTS / REF / "manifest.json").read_text())
    pairing = {}
    for name in present:
        v = verified[name]
        pairing[name] = {"ids_sha256": v["ids_sha256"], "drafts_sha256": v["drafts_sha256"][:12],
                         "same_ids_as_decomp_specref_dev": v["ids_sha256"] == ref_man["ids_sha256"] == budgets_meta["ids_sha256"],
                         "same_drafts_as_decomp_specref_dev": v["drafts_sha256"].startswith(ref_man["drafts_sha256"])
                         and v["drafts_sha256"].startswith(budgets_meta["drafts_sha256"])}
        assert pairing[name]["same_ids_as_decomp_specref_dev"] and pairing[name]["same_drafts_as_decomp_specref_dev"], name

    # Full SpecRef reference, read from its committed files (verified earlier in results/decomp_specref_dev/verification.json)
    ref_pp = jsonl(RESULTS / REF / "per_problem.jsonl")
    loaded[REF] = {"pp": ref_pp}
    rows ={r["run_name"]: r for r in load_runs(RESULTS, ROOT / "docs/compute_log.csv")}

    # Fixed-count runs hide, on every draft, exactly as many tokens as the fixed rules alone do
    count_checks = {}
    ref_counts = counts_by_id(ref_pp)
    fixed_only = counts_by_id(loaded["decomp_fixed_only_dev"]["pp"]) if "decomp_fixed_only_dev" in loaded else None
    if fixed_only:
        assert all(fixed_only[i][0]["hidden"] == ref_counts[i][0]["fixed_rules"] for i in ref_counts)
        count_checks["fixed_only_hides_specref_fixed_rules_every_draft"] = True
    for name in COUNT_RUNS:
        if name not in loaded:
            continue
        c = counts_by_id(loaded[name]["pp"])
        assert all(s["count_target"] == ref_counts[i][0]["fixed_rules"] for i in c for s in c[i]), name
        if fixed_only:
            assert all(s["hidden"] == fixed_only[i][0]["hidden"] for i in c for s in c[i]), name
        count_checks[name] = {"draft_seed_pairs": sum(len(x) for x in c.values()),
                              "hidden_equals_fixed_rules_count_every_draft": fixed_only is not None}

    shares = {}
    for name in present:
        v = verified[name]
        shares[name] = {"target": v["target_share"], "measure": "free_masked_share" if "free_masked_share" in v else "masked_share",
                        "realized": v.get("free_masked_share", v["masked_share"]), "within_0.01": v["share_within_tolerance"],
                        "overall_masked_share": v["masked_share"],
                        "drafts_without_free_tokens": v.get("drafts_without_free_tokens")}

    def run_metrics(name: str) -> dict:
        m = json.loads((RESULTS / name / "metrics.json").read_text())
        out = {k: m[k] for k in ("n", "a0", "a", "a_ci95", "fix_rate", "f_ci95", "break_rate", "b_ci95",
                                  "n_wrong", "n_right", "masked_share", "forward_passes_mean", "seconds_per_problem")}
        out["free_masked_share"] = m.get("free_masked_share")
        if name in verified:
            out["seeds"] = verified[name]["seeds"]
            out["fixes"], out["breaks"] = verified[name]["fixes"], verified[name]["breaks"]
            out["per_seed_fixes_breaks"] = verified[name]["per_seed_fixes_breaks"]
        else:  # the reference run, one seed
            before = np.array([p["before"] for p in ref_pp])
            after = np.array([p["after"] for p in ref_pp])
            out["seeds"], out["fixes"], out["breaks"] = [0], int(after[before == 0].sum()), int((1 - after[before == 1]).sum())
        return out

    rq2 = []
    for arena, budget, topk, graded in PAIRS:
        if topk not in loaded or graded not in loaded:
            rq2.append({"arena": arena, "budget": budget, "topk": topk, "graded": graded, "status": "missing"})
            continue
        g = t1.paired(graded, topk, loaded, rows)
        mc, per_seed = t1.seed0_mcnemar(topk, graded, verified, loaded)
        rq2.append({"arena": arena, "budget": budget, "topk": topk, "graded": graded,
                    "metrics": {topk: run_metrics(topk), graded: run_metrics(graded)},
                    "shares": {topk: shares[topk], graded: shares[graded]},
                    "graded_minus_topk": g, "rq2_criterion_on_point_estimates": t1.rq2_criterion(g),
                    "mcnemar_seed0": mc, "discordant_by_graded_seed": per_seed})

    decomposition = [{"label": "Full SpecRef (TopK 60% + fixed rules)", "run": REF, **run_metrics(REF)}]
    decomposition += [{"label": label, "run": name, **run_metrics(name)} if name in present
                      else {"label": label, "run": name, "status": "missing"} for label, name in DECOMP]

    report = {"scorer_version": t1.SCORER_VERSION, "label": "100-problem dev pilot", "missing_runs": missing,
              "pairing_with_decomp_specref_dev": pairing, "shares": shares, "share_tolerance": t1.SHARE_TOL,
              "count_checks": count_checks, "rq2_pairs": rq2, "rq2_criterion": t1.RQ2_CRITERION,
              "power_note": t1.POWER_NOTE, "decomposition_dev": decomposition}
    write_json(RESULTS / "t2_dev_checks.json", report)
    print(json.dumps({"missing_runs": missing, "shares": shares,
                      "rq2": [{k: r.get(k) for k in ("arena", "budget", "status", "rq2_criterion_on_point_estimates",
                                                      "mcnemar_seed0")} for r in rq2]}, indent=2, default=str))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--middle", action="store_true", help="verify the middle-budget Thresh and Soft batch")
    if parser.parse_args().middle:
        from t2_middle_checks import check_middle

        check_middle()
    else:
        main()
