"""Independently replay the held-out T5 scores and generate review tables."""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
from t5_judge_requests import request_row
from t5_reproduce import exact_mcnemar
from t5_test_confirmation import (
    ARMS,
    DRAFT_SHA,
    FREEZE_COMMIT,
    ID_SHA,
    PAIRS,
    digest,
    frozen_drafts,
    historical,
    indexed,
    read,
    read_seal,
)

from guide.answers import extract_with_method, normalize_number


def correctness(text, gold):
    answer, _ = extract_with_method(text)
    return int(answer is not None and answer == gold)


def check(label, actual, expected):
    same = math.isclose(actual, expected, abs_tol=1e-11) if isinstance(expected, float) else actual == expected
    if not same:
        raise ValueError(f"{label} differs from independent replay")


def csv_score(value):
    """outcomes.csv writes reused SpecRef baseline scores as floats ("1.0"), the rest as ints."""
    scores = {"0": 0, "1": 1, "0.0": 0, "1.0": 1}
    if value not in scores:
        raise ValueError(f"outcomes.csv score {value!r} is not 0 or 1")
    return scores[value]


def pair_check(a, b, stored, ci, label):
    change = a - b
    wins, losses = int(np.count_nonzero(change == 1)), int(np.count_nonzero(change == -1))
    check(label + " discordances", [stored["n10"], stored["n01"]], [wins, losses])
    check(label + " exact McNemar p", stored["p"], exact_mcnemar(wins, losses))
    sampler = np.random.default_rng(0)
    samples = np.take(change, sampler.integers(len(change), size=(2000, len(change)))).mean(axis=1)
    np.testing.assert_allclose(ci, np.percentile(samples, [2.5, 97.5]), rtol=0, atol=1e-11, err_msg=label)


def verify(run, drafts_path, plan_path):
    ids, drafts = frozen_drafts(drafts_path)
    old = historical(ids)
    plan, metrics, manifest, runtime = [read(path) for path in (
        plan_path, run / "metrics.json", run / "manifest.json", run / "runtime.json")]
    check("plan digest", manifest["plan_sha256"], digest(plan_path))
    check("protocol commit", plan["freeze_commit"], FREEZE_COMMIT)
    check("cohort digest", manifest["ids_sha256"], ID_SHA)
    check("frozen drafts", manifest["drafts_sha256"], DRAFT_SHA)
    check("reported judge receipt", metrics["judge"], plan["judge_receipt"])
    check("sealed judge digest", digest(plan_path.with_name("judge_seal.json")), plan["judge_seal_sha256"])
    requests = [request_row(drafts[pid]) for pid in ids]
    read_seal(requests, plan_path.parent / "predictions", plan["judge_receipt"])
    check("worker LLaDA revision", manifest["llada_revision"], runtime["llada_revision"])
    check("worker duration", metrics["seconds"], runtime["seconds"])
    for key in ("gpu", "torch", "transformers"):
        check(f"worker {key}", manifest["reference_runtime"][key], runtime[key])
    rows = list(map(json.loads, (run / "per_problem.jsonl").read_bytes().splitlines()))
    row_index = indexed(rows, ids)
    planned = indexed(plan["records"], ids)
    with (run / "outcomes.csv").open(newline="") as stream:
        compact = indexed(list(csv.DictReader(stream)), ids)
    expected_arms = (*ARMS, "specref", "no_edit", "judge_gated_specref")
    totals = {arm: Counter(correct=0, fixes=0, breaks=0, edited=0, share=0., passes=0, seconds=0.)
              for arm in expected_arms}
    before = {}
    unique_passes, unique_seconds, unique_count = 0, 0., 0
    for pid in ids:
        draft, row, rec = drafts[pid], row_index[pid], planned[pid]
        gold = normalize_number(draft["gold"])
        if gold is None:
            raise ValueError(f"The frozen gold answer is unscorable on {pid}")
        before[pid] = correctness(draft["draft"], gold)
        check(f"{pid} baseline score", old[pid]["before"], before[pid])
        check(f"{pid} recorded before score", row["before"], before[pid])
        check(f"{pid} compact before score", csv_score(compact[pid]["before"]), before[pid])
        check(f"{pid} arm set", set(row["arms"]), set(expected_arms))
        check(f"{pid} matched entropy count", len(rec["arms"]["judge_tail_entropy"]), len(rec["arms"]["judge_tail"]))
        visited = set()
        for name in expected_arms:
            entry = row["arms"][name]
            if name in ARMS:
                mask = tuple(rec["arms"][name])
                edited = bool(mask)
                text = entry["edited"] if edited else draft["draft"]
                share = len(mask) / rec["draft_tokens"] if edited else 0.
                passes = min(64, len(mask))
                if edited and mask not in visited:
                    visited.add(mask)
                    unique_count += 1
                    unique_passes += passes
                    unique_seconds += entry["seconds"]
            else:
                use_spec = name == "specref" or (name == "judge_gated_specref" and bool(rec["arms"]["judge_tail"]))
                text = old[pid]["edited"] if use_spec else draft["draft"]
                share = float(old[pid]["masked_share"]) if use_spec else 0.
                passes = old[pid]["forward_passes"] if use_spec else 0
                edited = bool(share)
            score = correctness(text, gold)
            check(f"{pid} {name} score", entry["correct"], score)
            check(f"{pid} {name} csv score", csv_score(compact[pid][name]), score)
            check(f"{pid} {name} intervention", entry["edited_draft"], edited)
            check(f"{pid} {name} masked share", entry["masked_share"], share)
            check(f"{pid} {name} forward passes", entry["forward_passes"], passes)
            totals[name].update(correct=score, fixes=int(score > before[pid]), breaks=int(score < before[pid]),
                                edited=int(edited), share=share, passes=passes, seconds=entry["seconds"])
    n = len(ids)
    right = sum(before.values())
    wrong = n - right
    check("cohort size", metrics["n"], n)
    check("initial accuracy", metrics["initial_accuracy"], right / n)
    check("judge abstentions", metrics["abstentions"], sum(not r["arms"]["judge_tail"] for r in planned.values()))
    check("judge policy dispositions", metrics["judge_policy_dispositions"],
          dict(Counter(r["judge_disposition"] for r in planned.values())))
    check("unique mask count", metrics["distinct_masks"], unique_count)
    check("unique pass count", metrics["unique_new_inference"]["forward_passes"], unique_passes)
    check("unique inference time", metrics["unique_new_inference"]["seconds"], unique_seconds)
    for name, values in totals.items():
        arm = metrics["arms"][name]
        expected = {"n": n, "accuracy": values["correct"] / n, "fixes": values["fixes"], "breaks": values["breaks"],
                    "initially_wrong": wrong, "initially_right": right, "fix_rate": values["fixes"] / wrong,
                    "break_rate": values["breaks"] / right, "edit_rate": values["edited"] / n,
                    "masked_share_mean": values["share"] / n, "forward_passes": values["passes"],
                    "seconds": values["seconds"], "seconds_per_problem": values["seconds"] / n}
        for key, value in expected.items():
            check(f"{name} {key}", arm[key], value)
    check("paired contrasts", set(metrics["paired"]), {f"{a}__vs__{b}" for a, b in PAIRS})
    paired = {pid: {key: csv_score(compact[pid][key]) for key in expected_arms} for pid in ids}
    for a, b in PAIRS:
        label = f"{a}__vs__{b}"
        entry = metrics["paired"][label]
        all_a, all_b = [np.array([paired[pid][arm] for pid in sorted(ids)]) for arm in (a, b)]
        fix_a, fix_b = [np.array([paired[r["id"]][arm] for r in rows if not before[r["id"]]]) for arm in (a, b)]
        break_a, break_b = [np.array([1 - paired[r["id"]][arm] for r in rows if before[r["id"]]]) for arm in (a, b)]
        for key, reported in (("fixes_a", fix_a), ("fixes_b", fix_b), ("breaks_a", break_a), ("breaks_b", break_b)):
            check(label + " " + key, entry[key], int(reported.sum()))
        pair_check(all_a, all_b, entry["mcnemar"], entry["paired_ci95"], label + " accuracy")
        pair_check(fix_a, fix_b, entry["fix_mcnemar"], entry["paired_fix_ci95"], label + " fixes")
        pair_check(break_a, break_b, entry["break_mcnemar"], entry["paired_break_ci95"], label + " breaks")
        check(label + " accuracy change", entry["delta_accuracy"], float(np.mean(all_a - all_b)))
    return {"n": n, "arm_scores_replayed": n * len(expected_arms), "paired_inferences_replayed": 3 * len(PAIRS),
            "ids_sha256": ID_SHA, "drafts_sha256": DRAFT_SHA, "plan_sha256": digest(plan_path),
            "judge_seal_sha256": plan["judge_seal_sha256"],
            **{name.removesuffix(".json").removesuffix(".jsonl").removesuffix(".csv") + "_sha256": digest(run / name)
               for name in ("per_problem.jsonl", "metrics.json", "runtime.json", "outcomes.csv")}}


POLICIES = {
    "no_edit": "Unedited Phi-2",
    "specref": "Full SpecRef",
    "judge_gated_specref": "Judge-gated SpecRef",
    "judge_tail": "Judge suffix",
    "judge_tail_entropy": "Exact-count entropy",
    "fixed_suffix": "Finder-free suffix",
}


def points(value):
    return f"{value * 100:+.1f}" if abs(value) >= 0.0005 else "0.0"


def paired_cell(delta, interval, p):
    lower, upper = map(points, interval)
    return f"{points(delta)} [{lower}, {upper}], p = {p:.3g}"


def report(metrics):
    arms, cost, judge = metrics["arms"], metrics["cost"], metrics["judge"]
    latency = (f"{judge['request_seconds_mean']:.1f} seconds"
               if judge["request_seconds_mean"] is not None else "unavailable")
    status_labels = {"localized": "localized", "no_error": "no error flagged", "unlocalizable": "unlocalizable",
                     "unaligned": "flagged line lacked token alignment", "empty": "empty",
                     "malformed": "malformed or refused", "request_failed": "request failed", "interrupted": "interrupted"}
    dispositions = ", ".join(f"{value:,} {status_labels[key]}"
                             for key, value in metrics["judge_policy_dispositions"].items())
    failed_cost = cost.get("modal_failed_attempts_usd_estimate", 0.0)
    delta = "delta_allocation_su" in cost
    if delta:
        worker_time = f"The Delta A100 jobs used {cost['delta_a100_hours']:.2f} GPU-hours in total."
    else:
        worker_time = f"The completing Modal worker took {metrics['seconds'] / 3600:.2f} hours."
    if delta:
        worker_cost = (f"The completed run used {cost['delta_allocation_su']:.2f} Delta allocation service units. "
                       f"The API and failed Modal attempt cost an estimated ${cost['incremental_total_usd_estimate']:.2f} "
                       f"in total (${cost['api_usd_from_reported_tokens']:.2f} API and ${failed_cost:.2f} Modal).")
    else:
        worker_cost = (f"Incremental estimated cost was ${cost['incremental_total_usd_estimate']:.2f}, including "
                       f"${cost['api_usd_from_reported_tokens']:.2f} for reported API tokens and "
                       f"${cost['modal_usd_from_worker_seconds']:.2f} for the completing Modal worker. "
                       + (f"The total includes ${failed_cost:.2f} for earlier failed Modal attempts." if failed_cost else ""))
    suffix, entropy = arms["judge_tail"], arms["judge_tail_entropy"]
    gated, full = arms["judge_gated_specref"], arms["specref"]
    lines = [
        "# GSM8K test confirmation",
        "",
        f"At the same hidden-token count on each edited draft, judge suffix reached {suffix['accuracy']:.1%} "
        f"accuracy versus {entropy['accuracy']:.1%} for entropy. Judge suffix fixed {suffix['fixes']} wrong drafts "
        f"and broke {suffix['breaks']} correct drafts, versus {entropy['fixes']} fixes and {entropy['breaks']} "
        "breaks for entropy.",
        "",
        f"Gating the saved SpecRef edits with the judge raised accuracy from {full['accuracy']:.1%} to "
        f"{gated['accuracy']:.1%}. The gate retained {gated['fixes']} of SpecRef's {full['fixes']} fixes "
        f"and reduced breaks from {full['breaks']} to {gated['breaks']}.",
        "",
        f"The comparison covers all {metrics['n']:,} original test drafts. "
        "Each policy uses the same Phi-2 draft and final-answer scorer. "
        "A fix is a correct final answer among initially wrong drafts. "
        "A break is a wrong final answer among initially correct drafts.",
        "",
        "| Policy | Accuracy | Fixes | Breaks | Masked share | Mask applied | LLaDA passes | LLaDA seconds per draft |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, label in POLICIES.items():
        r = arms[name]
        lines.append(f"| {label} | {r['accuracy']:.1%} | {r['fixes']}/{r['initially_wrong']} ({r['fix_rate']:.1%}) | "
                     f"{r['breaks']}/{r['initially_right']} ({r['break_rate']:.1%}) | {r['masked_share_mean']:.2f} | "
                     f"{r['edit_rate']:.1%} | {r['forward_passes']:,} | {r['seconds_per_problem']:.1f} |")
    lines.extend([
        "",
        "Differences below are in percentage points, first policy minus second. "
        "Intervals are paired 95% problem-bootstrap intervals and p-values are unadjusted two-sided exact McNemar tests.",
        "",
        "| Comparison | Accuracy difference | Fix-rate difference | Break-rate difference |",
        "| --- | ---: | ---: | ---: |",
    ])
    for a, b in PAIRS:
        r = metrics["paired"][f"{a}__vs__{b}"]
        n_wrong = arms[a]["initially_wrong"]
        n_right = arms[a]["initially_right"]
        label = f"{POLICIES[a]} vs {POLICIES[b]}" + (" (primary)" if (a, b) == PAIRS[0] else "")
        accuracy = paired_cell(r["delta_accuracy"], r["paired_ci95"], r["mcnemar"]["p"])
        fixes = paired_cell((r["fixes_a"] - r["fixes_b"]) / n_wrong, r["paired_fix_ci95"], r["fix_mcnemar"]["p"])
        breaks = paired_cell((r["breaks_a"] - r["breaks_b"]) / n_right, r["paired_break_ci95"], r["break_mcnemar"]["p"])
        lines.append(f"| {label} | {accuracy} | {fixes} | {breaks} |")
    lines.extend([
        "",
        "The primary comparison holds the edited drafts and the hidden-token count on each draft fixed, which isolates "
        "the effect of placement. Judge-gated and full SpecRef apply identical saved edits to the drafts they both edit, "
        "which isolates selection. The finder-free suffix uses the development budget. Its realized test share may differ "
        "from the judge's share. The judge evaluated drafts without answer keys or scoring outcomes.",
        "",
        f"Judge dispositions were {dispositions}. The judge policies left {metrics['abstentions']:,} drafts unchanged. "
        f"Mean latency across {judge['timed_requests']:,} timed requests was {latency}. "
        f"{worker_time} The final evaluation contains {metrics['unique_new_inference']['forward_passes']:,} "
        "forward passes after mask deduplication.",
        "",
        worker_cost + " Per-policy LLaDA time includes reused SpecRef work where applicable. "
        "The incremental total excludes historical "
        "draft generation and saved SpecRef inference."
        + (f" The API cost omits unreported token usage from {judge['attempts_without_reported_usage']:,} attempted requests."
           if judge["attempts_without_reported_usage"] else ""),
        "",
        ("The three new policies share a Delta A100 runtime. The saved SpecRef reference ran on an L40S, "
         "so comparisons involving that reference span GPU types. " if delta else "")
        + "The held-out endpoint is final-answer correctness. Human reasoning repair was assessed separately in the "
        "development oracle study.",
        "",
    ])
    return "\n".join(lines)


def paired_figure(metrics, out):
    from guide.figures import GRID, PAGE_IN, STYLE, _save, plt

    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(PAGE_IN - 0.2, 2.9))
        labels = []
        for y, (a, b) in enumerate(PAIRS):
            r = metrics["paired"][f"{a}__vs__{b}"]
            change = 100 * r["delta_accuracy"]
            low, high = [100 * x for x in r["paired_ci95"]]
            marker = "s" if (a, b) == PAIRS[0] else "o"
            ax.errorbar(change, y, xerr=[[change - low], [high - change]], fmt=marker, capsize=3, color="#203c56")
            labels.append(f"{POLICIES[a]} vs {POLICIES[b]}")
        ax.set_title(f"Paired final-answer accuracy on GSM8K test\n{metrics['n']:,} shared Phi-2 drafts (square = primary)",
                     loc="left", linespacing=1.5, pad=10)
        ax.set_yticks(range(len(labels)), labels)
        ax.set_ylim(len(labels) - 0.5, -0.5)
        ax.axvline(0, linewidth=0.7, color="#646464")
        ax.grid(axis="x", color=GRID, linewidth=0.55)
        ax.set_axisbelow(True)
        ax.set_xlabel("First policy minus second (percentage points, paired 95% intervals)")
        _save(fig, out)


def publish(destination, content):
    if destination.exists():
        check(f"existing {destination.name}", destination.read_text(), content)
    else:
        with destination.open("x") as stream:
            stream.write(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "drafts", "plan"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.run, args.drafts, args.plan)
    content = json.dumps(result, indent=2) + "\n"
    publish(args.run / "verification.json", content)
    metrics = read(args.run / "metrics.json")
    publish(args.run / "report.md", report(metrics))
    if not (args.run / "paired_accuracy.pdf").exists():
        paired_figure(metrics, args.run / "paired_accuracy.pdf")
    print(content, end="")


if __name__ == "__main__":
    main()
