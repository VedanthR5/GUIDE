"""LaTeX tables for the final report's post-midway results."""
from __future__ import annotations

import json
from pathlib import Path

from guide import tables

ORACLE = "rq9_oracle_07303cd70596af8f"
TEST = "rq6_refine_test_judge_d9a835d5d7ab_delta"

ORACLE_ARMS = (
    ("first_error", "First error line"),
    ("first_error_entropy", "Entropy, first-line count"),
    ("first_error_and_dependencies", "First error and dependent lines"),
    ("expanded_entropy", "Entropy, expanded count"),
)
TEST_ARMS = (
    ("no_edit", "Unedited Phi-2"),
    ("specref", "Full SpecRef"),
    ("judge_gated_specref", "Judge-gated SpecRef"),
    ("judge_tail", "Judge suffix"),
    ("judge_tail_entropy", "Entropy, judge suffix count"),
    ("fixed_suffix", "Finder-free suffix"),
)


def read(path: Path) -> dict:
    return json.loads(path.read_text())


def pending(source: str) -> str:
    return tables.header(source, None) + r"\textit{Pending team approval for manuscript use.}" + "\n"


def tabular(source: str, columns: tuple[str, ...], rows: list[tuple[str, ...]]) -> str:
    layout = "l" + "r" * (len(columns) - 1)
    return tables.header(source, None) + "\n".join([
        f"\\begin{{tabular}}{{{layout}}}",
        r"\hline",
        " & ".join(columns) + r" \\",
        r"\hline",
        *(" & ".join(row) + r" \\" for row in rows),
        r"\hline",
        r"\end{tabular}",
        "",
    ])


def run_approved(directory: Path) -> bool:
    return read(directory / "manifest.json")["config"].get("final") is True


def oracle(results: Path) -> str:
    source = f"results/{ORACLE}/{{closeout,reasoning_review_summary}}.json"
    directory = results / ORACLE
    if not run_approved(directory):
        return pending(source)
    arms = read(directory / "closeout.json")["oracle_metrics"]["arms"]
    review = read(directory / "reasoning_review_summary.json")["by_arm"]
    rows = []
    for key, name in ORACLE_ARMS:
        arm, assessed = arms[key], review[key]
        rows.append((
            name, f"{arm['masked_share_mean']:.2f}", f"{arm['fixes']}/{arm['n']}",
            f"{assessed['endpoint_correct']}/{assessed['reviewed']}",
            f"{assessed['full_reasoning_repair']}/{assessed['reviewed']}",
        ))
    return tabular(source, ("Mask", "Share", "Endpoint fixes", "Reviewed fixes", "Reviewed repairs"), rows)


def held_out(results: Path) -> dict[str, str]:
    source = f"results/{TEST}/metrics.json"
    directory = results / TEST
    if not run_approved(directory):
        return {name: pending(source) for name in ("judge_test.tex", "judge_test_paired.tex")}
    metrics = read(directory / "metrics.json")
    rows = []
    for key, name in TEST_ARMS:
        arm = metrics["arms"][key]
        rows.append((
            name, tables.pct(arm["accuracy"]), f"{arm['fixes']}/{arm['initially_wrong']}",
            f"{arm['breaks']}/{arm['initially_right']}", f"{arm['masked_share_mean']:.2f}",
        ))
    paired = []
    for suffix, label in (
        ("judge_tail__vs__judge_tail_entropy", "Judge suffix vs same-count entropy"),
        ("judge_gated_specref__vs__specref", "Judge gate vs full SpecRef"),
        ("judge_tail__vs__specref", "Judge suffix vs full SpecRef"),
        ("judge_tail__vs__fixed_suffix", "Judge suffix vs finder-free suffix"),
    ):
        comparison = metrics["paired"][suffix]
        lo, hi = comparison["paired_ci95"]
        paired.append((label, tables.signed_points(comparison["delta_accuracy"]),
                       f"[{tables.signed_points(lo)}, {tables.signed_points(hi)}]",
                       f"{comparison['mcnemar']['p']:.3g}"))
    return {
        "judge_test.tex": tabular(source, (r"Policy", r"Accuracy (\%)", "Fixed", "Broken", "Share"), rows),
        "judge_test_paired.tex": tabular(source, ("Comparison", r"$\Delta$ (pp)", "95\\% CI (pp)", "Exact $p$"), paired),
    }


def count(data: dict) -> str:
    return f"{data['numerator']}/{data['denominator']}"


def finders(results: Path) -> str:
    source = "results/rq6_finders_dev/summary.json"
    summary = read(results / "rq6_finders_dev" / "summary.json")
    if summary.get("final") is not True:
        return pending(source)
    methods = summary["strata"]["pilot"]["methods"]
    rows = [
        (label, count(methods[key]["exact_first"]), count(methods[key]["clean_draft_fire"]))
        for key, label in (
            ("checker", "Arithmetic checker"),
            ("entropy_top1", "Highest-entropy line"),
            ("judge", "Language model judge"),
        )
    ]
    return tabular(source, ("Finder", "Exact first error", "Clean drafts flagged"), rows)


def router_dev(results: Path) -> str:
    source = "results/rq6_router_dev/summary_{arithmetic,judge}.json"
    directory = results / "rq6_router_dev"
    arithmetic = read(directory / "summary_arithmetic.json")
    judge = read(directory / "summary_judge.json")
    if any(summary.get("final") is not True for summary in (arithmetic, judge)):
        return pending(source)
    rows = []
    for label, summary, key in (
        ("Arithmetic labels, 200 drafts", arithmetic, "arith_hidden_checker"),
        ("Judge labels, 200 drafts", judge, "judge200_hidden_checker"),
        ("Judge labels, 500 drafts", judge, "judge500_hidden_checker"),
    ):
        methods = summary["strata"]["pilot"]["methods"]
        gated, ranked = methods[f"{key}@0.10"], methods[f"{key}_top1"]
        rows.append((label, count(gated["exact_first"]), count(ranked["exact_first"]),
                     count(gated["clean_draft_fire"])))
    return tabular(source, ("Router training", "Exact at cutoff", "Exact at top rank", "Clean flagged"), rows)


def processbench(results: Path) -> str:
    source = "results/rq6_processbench/summary_{arithmetic,judge,llm_judge}.json"
    directory = results / "rq6_processbench"
    arithmetic = read(directory / "summary_arithmetic.json")
    router = read(directory / "summary_judge.json")
    judge = read(directory / "summary_llm_judge.json")
    if any(summary.get("final") is not True for summary in (arithmetic, router, judge)):
        return pending(source)
    methods = (
        ("Arithmetic checker", arithmetic["finders"]["checker"]),
        ("Highest-entropy step", arithmetic["finders"]["entropy_top1"]),
        ("Judge-trained router, cutoff", router["finders"]["judge500_hidden_checker@0.10"]),
        ("Judge-trained router, top rank", router["finders"]["judge500_hidden_checker_top1"]),
        ("Language model judge", judge["judge"]),
    )
    rows = []
    for label, method in methods:
        wrong, correct = method["erroneous"], method["correct"]
        rows.append((label, f"{wrong['k']}/{wrong['n']}", f"{correct['k']}/{correct['n']}", f"{method['f1']:.2f}"))
    return tabular(source, ("Finder", "First errors found", "Correct left unflagged", "ProcessBench F1"), rows)
