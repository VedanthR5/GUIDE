"""Verify downloaded RQ3 confirmation results and regenerate their dedicated summary."""
from __future__ import annotations

import argparse
import csv
import io
import json
import random

import numpy as np
from scipy.stats import binomtest
from t1_replication_checks import RESULTS, ROOT, ci, verify_run
from t2_component_checks import save_new_or_check
from t2_confirm400_preflight import ARMS, RECORD, frozen_inputs, read_result, replay_masks

from guide.evaluate import mcnemar_exact


def paired_contrast(fixed: np.ndarray, entropy: np.ndarray) -> dict:
    assert len(fixed) == len(entropy) and len(fixed) > 0
    assert set(fixed) <= {0, 1} and set(entropy) <= {0, 1}
    n = len(fixed)
    discordance = mcnemar_exact(entropy, fixed)
    fixed_only, entropy_only = discordance["n01"], discordance["n10"]
    # The two discordant counts have binomial marginals. Bonferroni gives at least
    # 95% simultaneous coverage without assuming those counts are independent.
    fixed_ci = binomtest(fixed_only, n).proportion_ci(confidence_level=0.975, method="exact")
    entropy_ci = binomtest(entropy_only, n).proportion_ci(confidence_level=0.975, method="exact")
    delta = fixed - entropy
    return {
        "n": n,
        "fixed_events": int(fixed.sum()),
        "entropy_events": int(entropy.sum()),
        "fixed_only_events": fixed_only,
        "entropy_only_events": entropy_only,
        "difference_points": 100 * float(delta.mean()),
        "paired_bootstrap_ci95_points": [100 * bound for bound in ci(delta)],
        "conservative_exact_ci95_points": [
            round(100 * (fixed_ci.low - entropy_ci.high), 10),
            round(100 * (fixed_ci.high - entropy_ci.low), 10),
        ],
        "exact_mcnemar_p": discordance["p"],
    }


def saved_compute_rows() -> dict[str, dict]:
    with (ROOT / "docs/compute_log.csv").open(newline="") as src:
        rows = [row for row in csv.DictReader(src) if row["run_name"] in ARMS]
    assert len(rows) == len(ARMS) and {row["run_name"] for row in rows} == set(ARMS)
    assert all((row["platform"], row["gpu"], row["job"]) == ("modal", "L40S", "refine") for row in rows)
    return {row["run_name"]: row for row in rows}


def save_mask_rows(ids, arm_records, overlaps):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["id", "draft_tokens", "hidden_each", "intersection", "union", "forward_passes_each"])
    for pid, fixed, entropy in zip(ids, *arm_records, strict=True):
        fixed_counts, entropy_counts = fixed["counts"], entropy["counts"]
        tokens, hidden = fixed_counts["tokens"], fixed_counts["hidden"]
        intersection, union = overlaps[pid]
        assert pid == fixed["id"] == entropy["id"]
        assert fixed["before"] == entropy["before"]
        assert tokens == entropy_counts["tokens"]
        assert hidden == entropy_counts["hidden"] == entropy_counts["count_target"]
        assert hidden == fixed_counts["fixed_rules"] == entropy_counts["fixed_rules"]
        assert fixed["masked_share"] == entropy["masked_share"]
        assert fixed["forward_passes"] == entropy["forward_passes"]
        assert union == 2 * hidden - intersection and 0 <= intersection <= hidden <= union <= tokens
        writer.writerow([pid, tokens, hidden, intersection, union, int(fixed["forward_passes"])])

    output = RESULTS / "t2_confirm400_masks.csv"
    content = buffer.getvalue()
    if output.exists():
        assert output.read_text() == content
    else:
        with output.open("x") as out:
            out.write(content)


def make_summary():
    prereg = json.loads(RECORD.read_text())
    budget = json.loads((RESULTS / "t2_confirm400_budget.json").read_text())
    frozen, ids, drafts, rules = frozen_inputs()
    assert {**frozen, "per_draft_equal_mask_counts_verified": len(ids)} == prereg
    assert budget["planned_arms"] == list(ARMS)
    assert budget["prelaunch_llada_revision"] == prereg["llada_revision"]
    assert budget["projected_monthly_max_with_reservation_usd"] < budget["monthly_budget_usd"]
    views, overlaps = replay_masks(ids, drafts, rules, prereg["llada_revision"])
    compute = saved_compute_rows()
    expected_sha = budget["preregistration_commit"][:7]

    verifications, arm_records, runtimes, arm_summaries = {}, [], {}, {}
    for name in ARMS:
        runtime = read_result(name, "runtime.json")
        verification, records = verify_run(name, write=False, mask_replay=views[name])
        assert runtime["run_git_sha"] == verification["git_sha"] == expected_sha
        assert runtime["llada_snapshots_in_container_cache"] == [runtime["llada_revision"]] == [prereg["llada_revision"]]
        assert runtime["mounted_drafts_sha256"] == verification["drafts_sha256"] == prereg["whole_cache_drafts_sha256"]
        assert verification["ids_sha256"] == prereg["confirmation_ids_manifest_sha256"]
        assert verification["mask_counts_and_passes_verified"] == len(ids)
        assert verification["v3_draft_and_edit_readings_verified"] == 2 * len(ids)
        assert verification["scorer_version"] == prereg["scorer_version"]
        arm_records.append(records["pp"])
        verifications[name] = verification
        runtimes[name] = runtime
        arm_summaries[name] = {
            **{key: verification[key] for key in (
                "a0", "a", "fix_rate", "break_rate", "n_right", "n_wrong", "fixes", "breaks",
                "masked_share", "forward_passes_mean", "seconds_per_problem", "seconds_total",
            )},
            "forward_passes_total": sum(int(row["forward_passes"]) for row in records["pp"]),
            "launch_to_return_seconds": float(compute[name]["seconds"]),
            "logged_gpu_hours": float(compute[name]["gpu_hours"]),
            "logged_estimated_usd": float(compute[name]["usd_estimate"]),
            "modal_app": runtime["app_url"],
        }
    assert len({runtime["app"] for runtime in runtimes.values()}) == len(ARMS)
    assert sum(arm["logged_estimated_usd"] for arm in arm_summaries.values()) <= budget["combined_gpu_reservation_usd"]
    save_mask_rows(ids, arm_records, overlaps)
    before = np.array([row["before"] for row in arm_records[0]])
    fixed, entropy = (np.array([row["after"] for row in rows]) for rows in arm_records)
    wrong, right = before == 0, before == 1
    primary = paired_contrast(fixed[wrong], entropy[wrong])
    intersection, union = map(sum, zip(*overlaps.values(), strict=True))
    nonempty_ious = [a / b for a, b in overlaps.values() if b]
    summary = {
        "split": "dev",
        "pilot_n_excluded": prereg["pilot_n"],
        "n": len(ids),
        "scorer_version": prereg["scorer_version"],
        "llada_revision": prereg["llada_revision"],
        "preregistration_commit": budget["preregistration_commit"],
        "refine_steps": 64,
        "seed": 0,
        "primary_fixed_minus_entropy_fix_rate": primary,
        "primary_hypothesis_confirmed": primary["difference_points"] > 0 and primary["exact_mcnemar_p"] < 0.05,
        "secondary_fixed_minus_entropy_accuracy": paired_contrast(fixed, entropy),
        "secondary_fixed_minus_entropy_break_rate": paired_contrast(1 - fixed[right], 1 - entropy[right]),
        "mask_overlap": {
            "pairs_with_exactly_equal_hidden_counts": len(ids),
            "pooled_intersection": intersection,
            "pooled_union": union,
            "pooled_intersection_over_union": intersection / union if union else None,
            "mean_per_draft_intersection_over_union": float(np.mean(nonempty_ious)) if nonempty_ious else None,
            "empty_unions": len(ids) - len(nonempty_ious),
            "identical_masks": sum(a == b for a, b in overlaps.values()),
            "actual_error_coverage": None,
        },
        "arms": arm_summaries,
        "sample_ids_for_second_person_review": sorted(random.Random(10423).sample(ids, 5)),
    }
    for name, verification in verifications.items():
        save_new_or_check(RESULTS / name / "verification.json", verification)
    save_new_or_check(RESULTS / "t2_confirm400_summary.json", summary)
    return summary


def markdown(summary: dict) -> str:
    metrics = [
        ("Fix rate", summary["primary_fixed_minus_entropy_fix_rate"]),
        ("Final accuracy", summary["secondary_fixed_minus_entropy_accuracy"]),
        ("Break rate", summary["secondary_fixed_minus_entropy_break_rate"]),
    ]
    primary = metrics[0][1]
    if summary["primary_hypothesis_confirmed"]:
        opening = "The fixed rules fixed more wrong drafts than entropy at the same token count."
    elif primary["difference_points"] < 0 and primary["exact_mcnemar_p"] < 0.05:
        opening = "Entropy fixed more wrong drafts than the fixed rules at the same token count."
    else:
        opening = "The paired comparison found no detectable difference in fix rate."
    lines = [
        opening,
        "The sample is the 400 frozen GSM8K dev drafts outside the original pilot.",
        "",
        "| Outcome | Fixed | Entropy | Fixed − entropy | 95% paired bootstrap | 95% conservative exact | Fixed only / entropy only | Exact p |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]

    def points(value):
        return f"{value:+.1f}" if abs(value) >= 0.05 else "0.0"

    for label, metric in metrics:
        n, fixed, entropy = (metric[key] for key in ("n", "fixed_events", "entropy_events"))
        bootstrap = ", ".join(points(value) for value in metric["paired_bootstrap_ci95_points"])
        exact = ", ".join(points(value) for value in metric["conservative_exact_ci95_points"])
        lines.append(
            f"| {label} | {fixed}/{n} ({fixed/n:.1%}) | {entropy}/{n} ({entropy/n:.1%}) "
            f"| {points(metric['difference_points'])} pp | [{bootstrap}] pp | [{exact}] pp "
            f"| {metric['fixed_only_events']} / {metric['entropy_only_events']} | {metric['exact_mcnemar_p']:.3g} |"
        )
    overlap = summary["mask_overlap"]
    empty, same = overlap["empty_unions"], overlap["identical_masks"]
    lines.extend([
        "",
        f"The masks hid the same number of tokens on every draft. Pooled intersection over union was "
        f"{overlap['pooled_intersection_over_union']:.2f} and mean intersection over union among drafts with a "
        f"nonempty union was {overlap['mean_per_draft_intersection_over_union']:.2f}. There were {empty} empty unions "
        f"and {same} identical masks. Error coverage requires T5 labels.",
        "",
        "| Arm | Masked share | Mean forward passes | Seconds per problem | Logged GPU hours | Estimated cost |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for label, name in zip(("Fixed", "Entropy"), ARMS, strict=True):
        arm = summary["arms"][name]
        lines.append(
            f"| {label} | {arm['masked_share']:.2f} | {arm['forward_passes_mean']:.1f} "
            f"| {arm['seconds_per_problem']:.1f} | {arm['logged_gpu_hours']:.2f} | ${arm['logged_estimated_usd']:.2f} |"
        )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--markdown", action="store_true", help="Print the generated result table")
    args = parser.parse_args()
    summary = make_summary()
    print(markdown(summary) if args.markdown else json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
