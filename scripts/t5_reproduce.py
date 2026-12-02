"""Independent automated reproduction of every committed T5 number (the T5 exception to protocol rule 8).

Part A recomputes each refinement arm's accuracy, fixes, breaks and masked share, and every paired exact
McNemar test, from the committed per-draft outcomes and plans with code separate from guide.evaluate, and
checks cohort identity against the frozen T2 baseline. Part B reruns every CPU analysis into a temporary
directory and compares the result with the committed file. Latency timings are not reproducible and are skipped.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import tempfile
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide.config import load_config  # noqa: E402
from guide.pipeline import ids_sha256, run_ids  # noqa: E402

RUNS = {"judge": ("rq6_refine_judge_cb969a7c1efe", "plan_judge.json"),
        "router": ("rq6_refine_router_cb9d6d43cb73", "plan_router.json")}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exact_mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def part_a(drafts_sha: str) -> list[dict]:
    checks = []
    with (ROOT / "results/decomp_specref_dev/outcomes.csv").open() as f:
        baseline = {r["id"]: r for r in csv.DictReader(f)}
    shared = set(run_ids(load_config(ROOT / "configs/t5_refine_dev.yaml")))
    for finder, (run, plan_name) in RUNS.items():
        out = ROOT / "results" / run
        plan_path = ROOT / "results/rq6_refine_dev" / plan_name
        plan = json.loads(plan_path.read_text())
        manifest = json.loads((out / "manifest.json").read_text())
        metrics = json.loads((out / "metrics.json").read_text())
        with (out / "outcomes.csv").open() as f:
            rows = list(csv.DictReader(f))
        ids = {r["id"] for r in rows}
        arms = [k for k in rows[0] if k not in ("id", "before")]
        cohort = {
            "ids_are_the_shared_100": ids == shared and len(rows) == 100,
            "ids_sha256_matches_manifest": ids_sha256(sorted(ids)) == manifest["ids_sha256"],
            "before_matches_t2_baseline": all(r["before"] == baseline[r["id"]]["before"] for r in rows),
            "plan_sha256_matches_manifest": sha256(plan_path) == manifest["plan_sha256"],
            "plan_ids_match_outcomes": {r["id"] for r in plan["records"]} == ids,
            "drafts_sha256_is_frozen_t1": manifest["drafts"] == drafts_sha,
        }
        checks.append({"item": f"{finder} cohort", "match": all(cohort.values()), "detail": cohort})
        records = {r["id"]: r for r in plan["records"]}
        columns = {arm: {r["id"]: int(r[arm]) for r in rows} for arm in arms}
        columns["specref"] = {pid: int(baseline[pid]["after"]) for pid in ids}
        columns["no_edit"] = {pid: int(baseline[pid]["before"]) for pid in ids}
        before = {r["id"]: int(r["before"]) for r in rows}
        for arm, values in columns.items():
            mine = {"accuracy": sum(values.values()) / len(values),
                    "fixes": sum(before[p] == 0 and values[p] == 1 for p in ids),
                    "breaks": sum(before[p] == 1 and values[p] == 0 for p in ids)}
            saved = metrics["arms"][arm]
            ok = (abs(mine["accuracy"] - saved["accuracy"]) < 1e-12 and mine["fixes"] == saved["fixes"]
                  and mine["breaks"] == saved["breaks"])
            if arm in arms:
                share = sum(len(records[p]["arms"][arm]) / records[p]["draft_tokens"] if records[p]["draft_tokens"] else 0
                            for p in ids) / len(ids)
                mine["masked_share_mean"] = share
                ok = ok and abs(share - saved["masked_share_mean"]) < 1e-9
            checks.append({"item": f"{finder} arm {arm}", "match": ok, "recomputed": mine})
        for key, saved in metrics["paired"].items():
            a, b = key.split("__vs__")
            n10 = sum(columns[a][p] == 1 and columns[b][p] == 0 for p in ids)
            n01 = sum(columns[a][p] == 0 and columns[b][p] == 1 for p in ids)
            p_value = exact_mcnemar(n10, n01)
            ok = (n10 == saved["mcnemar"]["n10"] and n01 == saved["mcnemar"]["n01"]
                  and abs(p_value - saved["mcnemar"]["p"]) < 1e-12)
            checks.append({"item": f"{finder} paired {key}", "match": ok, "recomputed": {"n10": n10, "n01": n01, "p": p_value}})
    return checks


def run(cmd: list[str]) -> None:
    subprocess.run([sys.executable, *cmd], cwd=ROOT, check=True, capture_output=True, text=True)


def same_json(a: Path, b: Path) -> bool:
    """Compare a committed result with its rerun. `final` records manuscript approval, not a computed value."""
    def load(path):
        data = json.loads(path.read_text())
        return {k: v for k, v in data.items() if k != "final"} if isinstance(data, dict) else data
    return load(a) == load(b)


def part_b(args, tmp: Path) -> list[dict]:
    I, D = args.intake, args.dev_drafts
    dev = D / "drafts.jsonl"
    judge_routers = [f"--router=judge{s}_{v}=cache/t5_private/router_judge{s}/{v}.dev.jsonl"
                     for s in (200, 500) for v in ("entropy", "tokens", "tokens_checker", "hidden", "hidden_checker")]
    arith_routers = [f"--router=arith_{v}=cache/t5_private/router_protocol/{v}.dev.jsonl"
                     for v in ("entropy", "tokens", "tokens_checker", "hidden", "hidden_checker")]
    reference = ["--reference", str(I / "frozen_human_reference/pilot.jsonl"), str(I / "frozen_human_reference/expansion.jsonl"),
                 "--reference-manifest", str(I / "frozen_human_reference/manifest.json"),
                 "--reconciliation", str(I / "finder_evaluation/extraction_reconciliation.json"),
                 "--second-reader", str(I / "locked/second_reader.jsonl"),
                 "--judge-dir", str(I / "finder_evaluation/judge_verified")]
    pb = ["--features", "cache/processbench_gsm8k/features/drafts.jsonl", "--hidden", "cache/processbench_gsm8k/features/line_hidden.npz"]
    steps = [
        ("results/rq6_finders_dev/calibration.json", ["scripts/t5_compare.py", "calibrate", "--cache", str(dev)]),
        ("results/rq6_router_dev/calibration_arithmetic.json", ["scripts/t5_compare.py", "calibrate", "--cache", str(dev), *arith_routers]),
        ("results/rq6_router_dev/calibration_judge.json", ["scripts/t5_compare.py", "calibrate", "--cache", str(dev), *judge_routers]),
        ("results/rq6_router_dev/summary_arithmetic.json", ["scripts/t5_compare.py", "evaluate", "--cache", str(dev),
         "--calibration", "results/rq6_router_dev/calibration_arithmetic.json", *reference, *arith_routers,
         "--private-cases", str(tmp / "cases_arith.jsonl")]),
        ("results/rq6_router_dev/summary_judge.json", ["scripts/t5_compare.py", "evaluate", "--cache", str(dev),
         "--calibration", "results/rq6_router_dev/calibration_judge.json", *reference, *judge_routers,
         "--private-cases", str(tmp / "cases_judge.jsonl")]),
        ("results/rq6_router_dev/paired_routers.json", ["scripts/t5_router_pairs.py", "--cases", str(tmp / "cases_arith.jsonl"),
                                                        str(tmp / "cases_judge.jsonl")]),
        ("results/rq6_processbench/summary_arithmetic.json", ["scripts/t5_processbench.py", "evaluate", *pb,
         "--calibration", "results/rq6_router_dev/calibration_arithmetic.json",
         *[r.replace(".dev.jsonl", ".npz") for r in arith_routers], "--private-cases", str(tmp / "pb_arith.jsonl")]),
        ("results/rq6_processbench/summary_judge.json", ["scripts/t5_processbench.py", "evaluate", *pb,
         "--calibration", "results/rq6_router_dev/calibration_judge.json",
         *[r.replace(".dev.jsonl", ".npz") for r in judge_routers], "--private-cases", str(tmp / "pb_judge.jsonl")]),
        ("results/rq6_processbench/summary_llm_judge.json", ["scripts/t5_processbench.py", "judge",
         "--features", "cache/processbench_gsm8k/features/drafts.jsonl", "--judge-dir", "cache/t5_private/judge_processbench",
         "--receipt", "results/rq6_processbench/judge_receipt.json", "--cases", str(tmp / "pb_arith.jsonl"), str(tmp / "pb_judge.jsonl"),
         "--compare", "judge500_hidden_checker_top1", "entropy_top1", "checker"]),
        ("results/rq6_router_train/label_yield.json", ["scripts/t5_label_yield.py", "--drafts", "cache/gsm8k_train_t5_cohort500/drafts.jsonl",
         "--judge-dir", "cache/t5_private/judge_train", "--arithmetic-labels", "data/labels/rq6_train/arithmetic_verified.jsonl"]),
        ("results/rq6_router_train/learning_curve.json", ["scripts/t5_learning_curve.py", "--drafts", "cache/gsm8k_train_t5_cohort500/drafts.jsonl",
         "--hidden", "cache/gsm8k_train_t5_cohort500/line_hidden.npz", "--judge-dir", "cache/t5_private/judge_train",
         "--arithmetic-labels", "data/labels/rq6_train/arithmetic_verified.jsonl",
         "--fits", "cache/t5_private/router_judge200", "cache/t5_private/router_judge500"]),
        ("results/rq6_refine_dev/judge_gate_specref.json", ["scripts/t5_refine.py", "gate", "--drafts", str(dev),
         "--judge-dir", str(I / "finder_evaluation/judge_verified"), "--judge-extra-dir", "cache/t5_private/judge_dev_extra"]),
        ("results/rq6_judge_pilot_dev/api_transport_reference.json", ["scripts/t5_judge_transport.py",
         "--cases", "cache/t5_private/finder_cases.jsonl", "--codex-dir", str(I / "finder_evaluation/judge_verified"),
         "--api-dir", "cache/t5_private/judge_api_pilot"]),
    ]
    if args.t7_result:
        steps.append(("results/rq6_refine_dev/oracle_tail_proxy.json", ["scripts/t5_oracle_tail_proxy.py",
                      "--t7-result", str(args.t7_result), "--t7-plan", str(I / "oracle_plan/plan.json"),
                      "--t5-rows", "results/rq6_refine_judge_cb969a7c1efe/per_problem.jsonl",
                      "--t5-plan", "results/rq6_refine_dev/plan_judge.json"]))
    checks = []
    for i, (committed, cmd) in enumerate(steps):
        out = tmp / f"{i:02d}_{Path(committed).name}"
        run([*cmd, "--out", str(out)])
        checks.append({"item": f"rerun {committed}", "match": same_json(ROOT / committed, out)})
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intake", type=Path, required=True, help="private T5 intake directory (read only)")
    parser.add_argument("--dev-drafts", type=Path, required=True, help="frozen T1 dev cache directory")
    parser.add_argument("--t7-result", type=Path, help="copy of T7's result.json from the Modal volume")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    drafts_sha = sha256(args.dev_drafts / "drafts.jsonl")
    checks = part_a(drafts_sha)
    with tempfile.TemporaryDirectory() as tmp:
        checks += part_b(args, Path(tmp))
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    result = {"rq": "RQ6", "commit": commit, "checks": len(checks), "all_match": all(c["match"] for c in checks),
              "mismatches": [c["item"] for c in checks if not c["match"]], "results": checks,
              "skipped": ["results/rq6_router_dev/latency.json (wall-clock timing)"]}
    with args.out.open("w") as f:
        f.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "results"}, indent=2))


if __name__ == "__main__":
    main()
