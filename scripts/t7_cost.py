"""Estimate one T7 L40S worker from frozen, measured development refinements."""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path

from t7_oracle_preflight import ROOT, digest

from guide.compute_log import price_per_hour

REFERENCE = ("decomp_count_entropy_dev", "decomp_fixed_only_dev",
             "t2_confirm400_count_entropy_dev", "t2_confirm400_fixed_only_dev")


def reference_runs():
    log = ROOT / "docs/compute_log.csv"
    with log.open(newline="") as f:
        entries = {row["run_name"]: row for row in csv.DictReader(f)
                   if row["platform"] == "modal" and row["gpu"] == "L40S" and row["job"] == "refine"}
    sources = {}
    for name in REFERENCE:
        path = ROOT / "results" / name / "metrics.json"
        metrics = json.loads(path.read_text())
        sources[name] = {"cases": metrics["n"], "worker_seconds": float(entries[name]["seconds"]),
                         "mean_passes": metrics["forward_passes_mean"], "metrics_sha256": digest(path)}
    return sources


def project(distinct):
    sources = reference_runs()
    typical = sum(ref["worker_seconds"] for ref in sources.values()) / sum(ref["cases"] for ref in sources.values())
    slowest = max(ref["worker_seconds"] / ref["cases"] for ref in sources.values())
    # Include startup margin and use the slowest historical full-refine rate without discounting short masks.
    seconds = math.ceil(120 + 2 * slowest * distinct)
    rate = price_per_hour("modal", "L40S")
    return {"reference_runs": sources,
            "estimated_worker_seconds": round(typical * distinct, 1),
            "estimated_usd": round(typical * distinct * rate / 3600, 4),
            "budget_check_seconds": seconds, "budget_check_usd": math.ceil(seconds * rate / 36) / 100,
            "hourly_usd": rate}


def estimate(plan):
    arms = Counter()
    distinct = passes = 0
    for row in plan["records"]:
        arms.update(row["masks"].keys())
        masks = {tuple(mask) for mask in row["masks"].values()}
        distinct += len(masks)
        passes += sum(min(plan["steps"], len(mask)) for mask in masks)
    return {"eligible": plan["eligible"], "eligible_with_reviewed_dependencies": plan["eligible_with_reviewed_dependencies"],
            "cases_by_arm": dict(sorted(arms.items())), "arm_requests": sum(arms.values()),
            "distinct_masks": distinct, "forward_passes": passes, **project(distinct)}


def upper_bound():
    """Budget scenario before labeling, assuming all wrong drafts get four distinct masks."""
    path = ROOT / "results/decomp_specref_dev/metrics.json"
    eligible = json.loads(path.read_text())["n_wrong"]
    distinct = 4 * eligible
    return {"scenario": "all initially wrong drafts with four distinct masks each",
            "eligible_upper_bound": eligible, "distinct_masks_upper_bound": distinct, **project(distinct)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", type=Path)
    mode.add_argument("--upper-bound", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    receipt = upper_bound() if args.upper_bound else estimate(json.loads(args.plan.read_text()))
    with args.out.open("x") as f:
        f.write(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
