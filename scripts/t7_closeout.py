"""Export report-safe evidence from the verified, private T7 preflight and saved edits."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
from t7_alignment import ROOT, digest
from t7_saved_analysis import coverage_summary

from guide.answers import extract_with_method, normalize_number
from guide.t7_oracle import EXPANDED, FIRST, checked_masks, records_sha256, summarize_oracle

RUN = ROOT / "results/rq9_oracle_07303cd70596af8f"


def load(path):
    return json.loads(path.read_text())


def load_rows(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError(f"Duplicate IDs in {path.name}")
    return {row["id"]: row for row in rows}


def verify_sources(intake, outcomes):
    manifest, verification = load(RUN / "manifest.json"), load(RUN / "verification.json")
    plan_dir = intake / "oracle_plan"
    paths = {
        "plan_sha256": plan_dir / "plan.json",
        "cost_sha256": plan_dir / "cost.json",
        "approval_sha256": plan_dir / "budget_approval.json",
        "manual_alignment_review": plan_dir / "alignment_review.json",
        "adjudications": intake / "frozen_human_reference/pilot.jsonl",
        "drafts": plan_dir / "modal_drafts.jsonl",
        "packet": ROOT / "data/labels/rq6/pilot.jsonl",
        "alignment": ROOT / "results/rq9_oracle_prep/pilot_alignment.json",
    }
    for key, path in paths.items():
        if digest(path) != manifest[key]:
            raise ValueError(f"Private source does not match the T7 manifest: {key}")
    if digest(outcomes) != verification["per_problem_sha256"] or digest(RUN / "metrics.json") != verification["metrics_sha256"]:
        raise ValueError("Saved oracle outcomes or metrics differ from the original verification")
    review_dir = plan_dir / "reasoning_review"
    reasoning = load(RUN / "reasoning_review_summary.json")["source_sha256"]
    review_paths = {"review": review_dir / "vedanth_submitted.csv", "packet": review_dir / "packet.md",
                    "join": review_dir / "coordinator_only_join.json", "per_problem": outcomes}
    if any(digest(path) != reasoning[key] for key, path in review_paths.items()):
        raise ValueError("Blinded reasoning review inputs differ from the original receipt")
    plan = load(paths["plan_sha256"])
    if records_sha256(plan["records"]) != manifest["records_sha256"]:
        raise ValueError("Oracle mask records differ from the original launch")
    with (ROOT / "results/decomp_specref_dev/outcomes.csv").open() as stream:
        baseline = {row["id"]: int(row["before"]) for row in csv.DictReader(stream)}
    return manifest, plan, paths, baseline


def export(intake, outcomes):
    manifest, plan, paths, baseline = verify_sources(intake, outcomes)
    planned = {record["id"]: record for record in plan["records"]}
    saved = load_rows(outcomes)
    drafts = load_rows(paths["drafts"])
    labels = load_rows(paths["adjudications"])
    wrong = sorted(ident for ident, score in baseline.items() if not score)
    if (len(wrong) != 48 or len(planned) != 31 or planned.keys() != saved.keys() or not planned.keys() <= set(wrong)):
        raise ValueError("The saved oracle cohort does not match the 48-draft reference")
    cases = {ident: f"case-{i:02d}" for i, ident in enumerate(wrong, start=1)}
    excluded = []
    for ident in wrong:
        if ident in planned:
            continue
        status = plan["excluded_adjudications"].get(ident)
        reason = "outside_annotation_packet" if ident not in labels else status
        if ident in labels and labels[ident]["status"] != status:
            raise ValueError("Exclusion differs from the human adjudication")
        if reason not in {"outside_annotation_packet", "unlocalizable", "no_error", "extraction_only"}:
            raise ValueError("An initially wrong exclusion lacks a supported reason")
        excluded.append({"case": cases[ident], "reason": reason})
    released = []
    for ident in sorted(saved):
        row = saved[ident]
        masks = checked_masks(planned[ident]["masks"], row["draft_tokens"])
        if set(masks) != set(FIRST + EXPANDED) or saved[ident]["before"] != 0:
            raise ValueError("All four oracle conditions must share a wrong-draft cohort")
        if row["draft_sha256"] != planned[ident]["draft_sha256"] or not labels[ident]["dependencies_reviewed"]:
            raise ValueError("Oracle draft or review differs from the frozen plan")
        gold = normalize_number(drafts[ident]["gold"])
        arms = {}
        for arm, cells in row["arms"].items():
            mask = masks[arm]
            value, method = extract_with_method(cells["edited"])
            if (tuple(cells["masked_tokens"]) != mask or cells["masked_share"] != len(mask) / row["draft_tokens"]
                    or cells["forward_passes"] != min(64, len(mask)) or cells["correct"] != int(value == gold)
                    or cells["extract_method"] != method):
                raise ValueError("Saved oracle mask or scoring differs on replay")
            arms[arm] = {"masked_tokens": len(mask), "fixed_answer": cells["correct"],
                         "forward_passes": cells["forward_passes"]}
        released.append({"case": cases[ident], "draft_tokens": row["draft_tokens"], "arms": arms})
    metrics = summarize_oracle(list(saved.values()))
    # JSON roundtrip normalizes bootstrap tuples before comparing to the committed output.
    stored = load(RUN / "metrics.json")
    if any(stored[key] != value for key, value in json.loads(json.dumps(metrics)).items()):
        raise ValueError("Recomputed oracle metrics differ from the committed metrics")
    coverage_path = intake / "oracle_plan/saved_analysis.json"
    analysis = load(coverage_path)
    if (analysis["source_sha256"] != {"plan": manifest["plan_sha256"], "drafts": manifest["drafts"]}
            or analysis["llada_tokenizer_revision"] != manifest["llada_revision"]
            or analysis["scorer"] != manifest["scorer"]
            or analysis["n_localized_wrong"] != len(planned)):
        raise ValueError("Saved-mask coverage must use the frozen oracle cohort")
    coverage = {}
    for name, run in analysis["runs"].items():
        reference = ROOT / "results" / name
        if (digest(reference / "manifest.json") != run["manifest_sha256"]
                or load(reference / "verification.json")["per_problem_sha256"] != run["per_problem_sha256"]):
            raise ValueError(f"{name} coverage belongs to a different run")
        rows = run["localized_wrong_drafts"]
        if len(rows) != len(planned) or {row["id"] for row in rows} != planned.keys():
            raise ValueError("Coverage rows differ from the oracle cohort")
        if any(row["first_error_tokens"] != planned[row["id"]]["masks"][FIRST[0]] for row in rows):
            raise ValueError("Coverage span differs from the human oracle")
        replayed = coverage_summary([row["outcomes"] for row in rows])
        if replayed != run["coverage_and_fixing"]:
            raise ValueError("Conditional repair counts or bootstrap differ from replay")
        joint = replayed["joint_draft_equivalent_counts"]
        breaks = run["breaks"]
        denominator = breaks["n_initially_correct"]
        if {row["id"] for row in breaks["drafts"]} != {pid for pid in baseline if baseline[pid]}:
            raise ValueError("Break comparison uses a different cohort")
        hidden = float(np.mean([np.mean([seed["hidden"] for seed in row["outcomes"]]) for row in breaks["drafts"]]))
        definition = run["coverage_definition"]
        coverage[name] = {
            "coverage_definition": definition, "seeds": run["seeds"], "coverage_and_fixing": replayed,
            "span_metrics": run["span_metrics"], "breaks": {
                "n_initially_correct": denominator, "broken_draft_equivalents": breaks["broken_draft_equivalents"],
                "break_rate": breaks["break_rate"], "mean_touched_tokens": hidden,
                "descriptive_pair_vs_full_specref": breaks["descriptive_pair_vs_full_specref"],
            },
            "finding_fixing_model": {
                "coverage_rate": (joint["covered_fixed"] + joint["covered_wrong"]) / len(planned),
                "observed_endpoint_fix_rate": (joint["covered_fixed"] + joint["missed_fixed"]) / len(planned),
                "endpoint_fix_rate_from_covered_cases": joint["covered_fixed"] / len(planned),
                "endpoint_fix_rate_from_missed_cases": joint["missed_fixed"] / len(planned),
            },
            "source_sha256": {"manifest": run["manifest_sha256"], "per_problem": run["per_problem_sha256"]},
        }
    hard = [row["finding_fixing_model"] for row in coverage.values()
            if row["coverage_definition"] == "whole_span_hidden"]
    return {
        "source_sha256": {key: manifest[key] for key in paths} | {
            "saved_analysis": digest(coverage_path), "oracle_outcomes": digest(outcomes),
            "reasoning_summary": digest(RUN / "reasoning_review_summary.json"),
        },
        "cohort": {"shared_dev": len(baseline), "initially_wrong": len(wrong), "included": len(released),
                   "excluded_counts": dict(Counter(row["reason"] for row in excluded)), "exclusions": excluded},
        "oracle_cases": released, "oracle_metrics": stored, "saved_mask_analysis": coverage,
        "model_assessment": {
            "hard_mask_runs": len(hard),
            "hard_mask_runs_with_fixes_despite_incomplete_coverage": sum(
                m["endpoint_fix_rate_from_missed_cases"] > 0 for m in hard),
            "oracle_first_line_only_fixes": metrics["arms"][FIRST[0]]["fixes"],
            "oracle_first_line_only_n": metrics["arms"][FIRST[0]]["n"],
            "independent_predictive_validation": False,
            "per_token_break_parameter_identified": False,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("intake", "outcomes", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    data = json.dumps(export(args.intake, args.outcomes), indent=2, allow_nan=False) + "\n"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.out.exists():
        if args.out.read_text() != data:
            raise ValueError("Existing report-safe export differs from the verified sources")
    else:
        with args.out.open("x") as stream:
            stream.write(data)


if __name__ == "__main__":
    main()
