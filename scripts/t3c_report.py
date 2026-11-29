"""Replay paired T3-C statistics from completed base and Plus grading files."""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from statistics import fmean

import numpy as np
from t3c import checked_shards, fingerprint, read

from guide.evaluate import bootstrap_ci, check_eq1, fix_break, mcnemar_exact


def score_rows(directory, suite):
    if suite == "base":
        rows = read(directory / "base_outcomes.json")

        def correct(result):
            return result["correct"]
    else:
        rows = read(directory / "plus_summary.json")["per_problem"]

        def correct(result):
            return result["base_status"] == result["plus_status"] == "pass"

    scores = {row["id"]: tuple(int(correct(row[arm])) for arm in ("draft", "edit")) for row in rows}
    if len(scores) != len(rows):
        raise ValueError(f"Duplicate grading IDs in {directory}")
    return scores


def contrast(left, right, before):
    changes = left.mean(axis=0) - right.mean(axis=0)
    groups = {"accuracy": changes, "fix_rate": changes[before == 0], "break_rate": -changes[before == 1]}
    return {
        "paired_differences": {
            name: {"delta": float(values.mean()), "ci95": bootstrap_ci(values)} if len(values) else None
            for name, values in groups.items()
        },
        "mcnemar_seed_0": mcnemar_exact(right[0], left[0]),
    }


def checkpoints(directory, *, compact):
    paths = sorted(directory.glob("shard_*.json"))
    packed = directory / "per_problem.jsonl"
    if not paths:
        with packed.open() as source:
            return [json.loads(line) for line in source]
    rows = [read(path) for path in paths]
    if compact:
        content = "".join(json.dumps(row, allow_nan=False) + "\n" for row in rows)
        if packed.exists():
            if packed.read_text() != content:
                raise ValueError(f"Packed checkpoints differ from {directory}")
        else:
            with packed.open("x") as out:
                out.write(content)
    return rows


def evaluate_suite(root, benchmark, suite, manifest, *, compact=False):
    baseline_dir = Path("results") / f"t3b_{benchmark}_specref_cut_test"
    reference = score_rows(baseline_dir, suite)
    ids = sorted(reference)
    _, baseline_edits = checked_shards(baseline_dir, manifest["cohorts"][benchmark]["baseline_shards"])
    before, baseline = np.array([reference[key] for key in ids]).T
    outcomes = defaultdict(list)
    audits = defaultdict(list)
    for arm in manifest["arms"]:
        name, seed = arm["policy"], arm["seed"]
        directory = root / f"t3c_{benchmark}_{name}_s{seed}"
        launch = read(directory / "launch.json")
        if (launch["plan_sha256"], launch["benchmark"], launch["policy"], launch["seed"]) != (
                fingerprint(manifest), benchmark, name, seed):
            raise ValueError(f"Run identity differs from the manifest: {directory}")
        scores = score_rows(directory, suite)
        if sorted(scores) != ids or any(scores[key][0] != reference[key][0] for key in ids):
            raise ValueError(f"Paired cohort or draft scores differ: {directory}")
        outcomes[name].append([scores[key][1] for key in ids])
        checkpoint_ids = {}
        for checkpoint in checkpoints(directory, compact=compact):
            edit = checkpoint["edit"]
            if checkpoint["binding"] != launch or edit["id"] in checkpoint_ids:
                raise ValueError(f"Invalid or duplicate checkpoint: {directory}")
            checkpoint_ids[edit["id"]] = edit
        if sorted(checkpoint_ids) != sorted(manifest["cohorts"][benchmark]["ids"]):
            raise ValueError(f"Checkpoint cohort differs from the manifest: {directory}")
        for key in ids:
            edit = checkpoint_ids[key]
            counts = edit["counts"]
            tokens = counts["tokens"] or 1
            strength = edit["mask_strength_sum"]
            audits[name].append([counts["hidden"] / tokens,
                                 None if strength is None else strength / tokens,
                                 edit["changed_tokens"] / tokens, edit["forward_passes"],
                                 edit["refine_seconds"]])

    results = {}
    matrices = {"specref": baseline[None, :]}
    matrices.update({name: np.array(seeds) for name, seeds in outcomes.items()})
    for name, scores in matrices.items():
        after = scores.mean(axis=0)
        metrics = fix_break(before, after)
        if not check_eq1(metrics):
            raise ValueError(f"Fix/break identity failed for {name}")
        results[name] = {
            **{key: value if np.isfinite(value) else None for key, value in metrics.as_dict().items()},
            "mean_fixes": float(after[before == 0].sum()),
            "mean_breaks": float((1 - after[before == 1]).sum()),
            "seed_counts": [{"fixes": int(seed[before == 0].sum()), "breaks": int((1 - seed[before == 1]).sum())}
                            for seed in scores],
        }
        if name == "specref":
            results[name]["audit"] = {
                "touched_share": fmean(baseline_edits[key]["counts"]["hidden"] /
                                       (baseline_edits[key]["counts"]["tokens"] or 1) for key in ids),
                "forward_passes": fmean(baseline_edits[key]["forward_passes"] for key in ids),
                "seconds_per_edit": fmean(baseline_edits[key]["refine_seconds"] for key in ids),
            }
        else:
            results[name]["audit"] = {
                key: None if values[0] is None else float(np.mean(values))
                for key, values in zip(("touched_share", "blend_strength", "changed_share",
                                        "forward_passes", "seconds_per_edit"), zip(*audits[name]))
            }
    selective = [name for name in outcomes if name != "specref_tail_off"]
    pairs = [(name, "specref") for name in outcomes] + list(combinations(selective, 2))
    budgets = {
        name: audit["touched_share"] if audit.get("blend_strength") is None else audit["blend_strength"]
        for name, result in results.items() if (audit := result.get("audit"))
    }
    tolerance = manifest["settings"]["comparison"]["validation_share_tolerance"]
    comparisons = {}
    for a, b in pairs:
        gap = budgets[a] - budgets[b]
        comparisons[f"{a}_vs_{b}"] = {
            **contrast(matrices[a], matrices[b], before),
            "mean_budget_difference": gap,
            "within_selective_budget_tolerance": a in selective and b in selective and abs(gap) <= tolerance,
        }
    return {"policies": results, "comparisons": comparisons}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("results/t3_code_freeze/t3c_manifest.json"))
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--table", type=Path, help="Write a readable Markdown table beside the JSON report")
    parser.add_argument("--compact-checkpoints", action="store_true",
                        help="Write one replayable JSONL file per completed arm for review")
    args = parser.parse_args()
    manifest = read(args.manifest)
    from t3_grade_control import save

    # Manuscript approval is recorded in the saved summary. Replay keeps it and recomputes everything else.
    approved = args.out.exists() and read(args.out).get("final") is True
    report = {"task": "T3-C", "final": approved, "plan_sha256": fingerprint(manifest),
              "mcnemar": "seed 0 only", "bootstrap": "paired problems after averaging seeds",
              "benchmarks": {benchmark: {suite: evaluate_suite(
                  args.results, benchmark, suite, manifest, compact=args.compact_checkpoints,
              )
                                         for suite in ("base", "plus")} for benchmark in manifest["cohorts"]}}
    save(args.out, report)
    if args.table:
        lines = ["# T3-C code masking results", "",
                 "Stochastic policy scores average across seeds for each problem. Fix and break counts are seed means.",
                 "Soft uses mean blend strength for its budget and reports touched share separately.", ""]
        for benchmark, suites in report["benchmarks"].items():
            for suite, result in suites.items():
                title = benchmark + ("+" if suite == "plus" else "")
                lines.extend([f"## {title}", "",
                              "| Policy | Accuracy | Fixes | Breaks | Budget | Touched share |",
                              "|---|---:|---:|---:|---:|---:|"])
                for name, metrics in result["policies"].items():
                    audit = metrics["audit"]
                    touched = audit["touched_share"]
                    blend = audit.get("blend_strength")
                    budget = touched if blend is None else blend
                    lines.append(
                        f"| {name} | {metrics['a']:.1%} | {metrics['mean_fixes']:.3g}/{metrics['n_wrong']} | "
                        f"{metrics['mean_breaks']:.3g}/{metrics['n_right']} | {budget:.2f} | {touched:.2f} |"
                    )
                lines.append("")
        content = "\n".join(lines)
        if args.table.exists():
            if args.table.read_text() != content:
                raise ValueError(f"Replay differs from {args.table}")
        else:
            with args.table.open("x") as out:
                out.write(content)


if __name__ == "__main__":
    main()
