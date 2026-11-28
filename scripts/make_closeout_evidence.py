"""Generate the T5 and T7 scientific figures and tables for team review."""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path

import numpy as np
from t7_alignment import ROOT

from guide.figures import BREAK_COLOR, FIX_COLOR, GRID, PAGE_IN, STYLE, _save, plt


def read(path):
    return json.loads((ROOT / "results" / path).read_text())


def count(data, numerator="numerator", denominator="denominator"):
    return f"{data[numerator]}/{data[denominator]}"


def table(headers, rows):
    output = io.StringIO()
    writer = csv.writer(output, dialect="excel-tab", lineterminator="\n")
    writer.writerow(headers)
    writer.writerows(rows)
    return output.getvalue()


def axis(title, subtitle, labels, x_label, width=PAGE_IN, height=2.45):
    figure, ax = plt.subplots(figsize=(width, height))
    ax.set_title(f"{title}\n{subtitle}", loc="left", pad=12, linespacing=1.55)
    ax.set_yticks(range(len(labels)), labels)
    ax.set_ylim(len(labels) - 0.5, -0.5)
    ax.set_xlabel(x_label)
    ax.grid(axis="x", color=GRID, linewidth=0.55)
    ax.set_axisbelow(True)
    return figure, ax


def grouped(ax, series, upper):
    for i, (label, values, color, hatch) in enumerate(series):
        n = len(series)
        width = 0.64 / n
        bars = ax.barh(np.arange(len(values)) + (i - (n - 1) / 2) * width, values, width * 0.9,
                       color=color, hatch=hatch, edgecolor="#303030", linewidth=0.35, label=label)
        ax.bar_label(bars, padding=3, fontsize=7, fmt="%g")
    ax.set_xlim(0, upper)
    if len(series) > 1:
        ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.20), ncol=2)


def placement(out):
    result = read("t2_confirm400_summary.json")
    label_keys = [("Wrong drafts fixed", "primary_fixed_minus_entropy_fix_rate"),
                  ("Correct drafts broken", "secondary_fixed_minus_entropy_break_rate"),
                  ("Final answers correct", "secondary_fixed_minus_entropy_accuracy")]
    rows = [(label, result[key]) for label, key in label_keys]
    figure, ax = axis("Mask placement changes both fixes and breaks",
                      f"GSM8K development, {result['n']} drafts with equal token counts within each pair",
                      [label for label, _ in rows], "Fixed math and position rules minus entropy (percentage points)")
    for y, (_, row) in enumerate(rows):
        change = row["difference_points"]
        low, high = row["paired_bootstrap_ci95_points"]
        ax.errorbar(change, y, xerr=[[change - low], [high - change]], fmt="o", color="#203c56", capsize=3)
    ax.axvline(0, color="#646464", linewidth=0.7)
    _save(figure, out / "mask_placement.pdf")
    return table(("Outcome", "Fixed rules", "Entropy", "Difference (pp)", "Paired 95% CI (pp)", "Exact p"),
                 [(label, count(r, "fixed_events", "n"), count(r, "entropy_events", "n"),
                   f"{r['difference_points']:.1f}", " to ".join(f"{v:.1f}" for v in r["paired_bootstrap_ci95_points"]),
                   f"{r['exact_mcnemar_p']:.4g}") for label, r in rows])


def oracle(out):
    path = "rq9_oracle_07303cd70596af8f/"
    result = read(path + "closeout.json")
    review = read(path + "reasoning_review_summary.json")["by_arm"]
    arms = result["oracle_metrics"]["arms"]
    names = {"first_error": "First error line", "first_error_entropy": "Entropy at the line's count",
             "first_error_and_dependencies": "First error and dependent lines",
             "expanded_entropy": "Entropy at the expanded count"}
    figure, ax = axis("The first error and its dependent lines",
                      f"GSM8K development, {result['cohort']['included']} initially wrong drafts",
                      [names[key] for key in arms], "Wrong final answers fixed (%)")
    grouped(ax, [("Endpoint", [round(100 * r["fixes"] / r["n"], 1) for r in arms.values()], FIX_COLOR, "")], 51)
    _save(figure, out / "human_oracle.pdf")
    return table(("Mask", "Masked share", "Endpoint fixed", "Endpoint fixed in review", "Full reasoning repair in review",
                  "New material error in review"),
                 [(names[key], f"{r['masked_share_mean']:.2f}", count(r, "fixes", "n"),
                   *(count(review[key], name, "reviewed") for name in
                     ("endpoint_correct", "full_reasoning_repair", "new_material_error"))) for key, r in arms.items()])


def coverage_table():
    result = read("rq9_oracle_07303cd70596af8f/closeout.json")
    labels = ("covered_fixed", "covered_wrong", "missed_fixed", "missed_wrong")
    rows = []
    for name, item in result["saved_mask_analysis"].items():
        summary = item["coverage_and_fixing"]
        rates = [summary[key]["rate"] for key in ("given_coverage", "without_coverage")]
        rows.append((name, item["coverage_definition"], *[f"{summary['joint_draft_equivalent_counts'][key]:.2f}"
                     for key in labels], *("NA" if rate is None else f"{100 * rate:.1f}" for rate in rates)))
    return table(("Run", "Coverage definition", "Covered and fixed", "Covered and wrong", "Missed and fixed",
                  "Missed and wrong", "Fixed given coverage (%)", "Fixed given miss (%)"), rows)


def finders(out):
    result = read("rq6_finders_dev/summary.json")["strata"]["pilot"]["methods"]
    names = {"checker": "Arithmetic checker", "entropy_top1": "Highest-entropy line", "judge": "LLM judge"}
    figure, ax = axis("Finding the first wrong line",
                      f"GSM8K development, {result['judge']['exact_first']['denominator']} localized errors with human labels",
                      list(names.values()), "Localized drafts with the first wrong line found (%)")
    for y, key in enumerate(names):
        r = result[key]["exact_first"]
        rate = 100 * r["rate"]
        low, high = [100 * v for v in r["wilson_ci95"]]
        ax.errorbar(rate, y, xerr=[[rate - low], [high - rate]], fmt="o", capsize=3, color="#203c56")
    ax.set_xlim(0, 104)
    _save(figure, out / "error_finders.pdf")
    return table(("Finder", "Exact first error", "Flagged a clean draft"),
                 [(label, count(result[key]["exact_first"]), count(result[key]["clean_draft_fire"]))
                  for key, label in names.items()])


def refinement(out):
    measures = read("rq6_refine_judge_cb969a7c1efe/metrics.json")
    gate = read("rq6_refine_dev/judge_gate_specref.json")
    arms = measures["arms"]
    names = {"no_edit": "Unedited Phi-2", "specref": "Full SpecRef", "judge_gated_specref": "Judge-gated SpecRef",
             "judge_tail": "Judge suffix", "judge_tail_entropy": "Entropy at judge suffix count",
             "fixed_suffix": "Finder-free suffix"}
    gated = gate["judge_gated_specref"]
    arms["judge_gated_specref"] = {**gated, "accuracy": gated["correct"] / gate["n"],
                                  "edit_rate": gate["edited_by_judge_gate"] / gate["n"]}
    wrong, right = arms["no_edit"]["initially_wrong"], arms["no_edit"]["initially_right"]
    figure, ax = axis("Judge-guided editing on development drafts",
                      f"GSM8K, {measures['n']} drafts with {wrong} initially wrong and {right} initially correct",
                      list(names.values()), "Drafts (count)", height=2.95)
    grouped(ax, [("Wrong drafts fixed", [arms[key]["fixes"] for key in names], FIX_COLOR, ""),
                 ("Correct drafts broken", [arms[key]["breaks"] for key in names], BREAK_COLOR, "///")], 31)
    _save(figure, out / "judge_refinement.pdf")

    def share(r):
        return f"{r['masked_share_mean']:.2f}" if "masked_share_mean" in r else "NA"

    return table(("Policy", "Final accuracy (%)", "Wrong drafts fixed", "Correct drafts broken", "Masked share"),
                 [(label, f"{arms[key]['accuracy'] * 100:.0f}", f"{arms[key]['fixes']}/{wrong}",
                   f"{arms[key]['breaks']}/{right}", ("0.00" if key == "no_edit" else share(arms[key])))
                  for key, label in names.items()])


def routers(out):
    arithmetic = read("rq6_processbench/summary_arithmetic.json")["finders"]
    router = read("rq6_processbench/summary_judge.json")["finders"]
    judge = read("rq6_processbench/summary_llm_judge.json")
    rows = [("Arithmetic checker", arithmetic["checker"]), ("Highest-entropy step", arithmetic["entropy_top1"]),
            ("Judge-trained router, cutoff", router["judge500_hidden_checker@0.10"]),
            ("Judge-trained router, top rank", router["judge500_hidden_checker_top1"]), ("LLM judge", judge["judge"])]
    figure, ax = axis("Error localization on ProcessBench",
                      f"GSM8K subset, {judge['n']} model-written solutions",
                      [label for label, _ in rows], "Solutions (percent within each group)", height=2.8)
    grouped(ax, [("First error found", [round(100 * r["erroneous"]["k"] / r["erroneous"]["n"], 1) for _, r in rows],
                  FIX_COLOR, ""),
                 ("Correct solution left unflagged", [round(100 * r["correct"]["k"] / r["correct"]["n"], 1)
                                                     for _, r in rows], BREAK_COLOR, "///")], 113)
    _save(figure, out / "router_processbench.pdf")
    return table(("Finder", "First error found", "Correct solutions left unflagged", "ProcessBench F1"),
                 [(label, count(r["erroneous"], "k", "n"), count(r["correct"], "k", "n"), f"{r['f1']:.2f}")
                  for label, r in rows])


def router_dev_table():
    rows = []
    for label, artifact, method in (
            ("Arithmetic labels, 200 train drafts", "arithmetic", "arith_hidden_checker"),
            ("Judge labels, 200 train drafts", "judge", "judge200_hidden_checker"),
            ("Judge labels, 500 train drafts", "judge", "judge500_hidden_checker")):
        methods = read(f"rq6_router_dev/summary_{artifact}.json")["strata"]["all"]["methods"]
        gated, ranked = methods[f"{method}@0.10"], methods[f"{method}_top1"]
        rows.append((label, count(gated["exact_first"]), count(ranked["exact_first"]),
                     count(gated["clean_draft_fire"])))
    return table(("Supervision for router with hidden states and checker features", "Exact at 10% cutoff",
                  "Exact as top rank", "Flagged a clean draft at cutoff"), rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/reviews/closeout")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with plt.rc_context(STYLE):
        for name, generate in (("mask_placement", placement), ("human_oracle", oracle), ("error_finders", finders),
                               ("judge_refinement", refinement), ("router_processbench", routers)):
            (args.out / f"{name}.tsv").write_text(generate(args.out))
        (args.out / "router_development.tsv").write_text(router_dev_table())
        (args.out / "saved_mask_coverage.tsv").write_text(coverage_table())


if __name__ == "__main__":
    main()
