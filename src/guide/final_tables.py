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


def tabular(source: str, columns: tuple[str, ...], rows: list[tuple[str, ...]], note: str = "",
            subheader: tuple[str, ...] | None = None) -> str:
    layout = "l" + "r" * (len(columns) - 1)
    return tables.header(source, None, note) + "\n".join([
        f"\\begin{{tabular}}{{{layout}}}",
        r"\hline",
        " & ".join(columns) + r" \\",
        *([" & ".join(subheader) + r" \\"] if subheader else []),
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
                       tables._p(comparison["mcnemar"]["p"])))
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


CODE_MASKING = "t3c_comparison"
CODE_STATEMENT = "t3d_mbpp_test"
CODE_POLICIES = (
    ("specref", "Full SpecRef"),
    ("specref_tail_off", "SpecRef, tail rule off"),
    ("topk", "TopK"),
    ("thresh", "Thresh"),
    ("graded", "Graded"),
    ("soft", "Soft"),
    ("random", "Random"),
)
CODE_SUITES = (
    ("humaneval", "base", "HumanEval"),
    ("humaneval", "plus", "HumanEval+"),
    ("mbpp", "base", "MBPP"),
    ("mbpp", "plus", "MBPP+"),
)
STATEMENT_TARGETS = (("specref", "Full SpecRef"), ("topk", "Selective TopK"))


def seed_mean(value: float) -> str:
    """Seed-averaged counts keep two decimals. Whole counts print without decimals."""
    return f"{value:.0f}" if float(value).is_integer() else f"{value:.2f}"


def ci_points(entry: dict) -> str:
    lo, hi = entry["ci95"]
    return f"{tables.signed_points(entry['delta'])} [{tables.signed_points(lo)}, {tables.signed_points(hi)}]"


def code_masking_shares(summary: dict, requested: float) -> dict[str, dict[tuple[str, str], tuple[str, str, str]]]:
    """Requested, realized and touched shares per policy and suite cohort.

    The realized share is the mean hidden share for hard masks and the mean blend strength for Soft.
    The touched share counts every token a policy altered at any strength."""
    shares: dict[str, dict[tuple[str, str], tuple[str, str, str]]] = {}
    for key, _ in CODE_POLICIES:
        shares[key] = {}
        for benchmark, suite, _ in CODE_SUITES:
            audit = summary["benchmarks"][benchmark][suite]["policies"][key]["audit"]
            strength = audit.get("blend_strength")
            realized = audit["touched_share"] if strength is None else strength
            shares[key][(benchmark, suite)] = (
                "none" if key.startswith("specref") else f"{requested:.2f}",
                f"{realized:.2f}", f"{audit['touched_share']:.2f}",
            )
    return shares


def code_masking(results: Path) -> dict[str, str]:
    """T3-C complete-policy comparison on the four held-out code suites."""
    source = f"results/{CODE_MASKING}/paired_summary.json"
    summary = read(results / CODE_MASKING / "paired_summary.json")
    if summary.get("final") is not True:
        return {name: pending(source) for name in ("code_masking.tex", "code_masking_paired.tex")}
    manifest = read(results / "t3_code_freeze" / "t3c_manifest.json")
    shares = code_masking_shares(summary, manifest["settings"]["comparison"]["target_share"])
    suites = [summary["benchmarks"][b][s] for b, s, _ in CODE_SUITES]
    first = [suite["policies"]["specref"] for suite in suites]
    columns = ("Policy", "Requested", "Realized", "Touched", *(label for _, _, label in CODE_SUITES))
    subheader = ("", "share", "HE / MBPP", "HE / MBPP", *(f"F/B of {p['n_wrong']}/{p['n_right']}" for p in first))
    rows = []
    for key, name in CODE_POLICIES:
        cells = [f"{seed_mean(s['policies'][key]['mean_fixes'])}/{seed_mean(s['policies'][key]['mean_breaks'])}"
                 for s in suites]
        (requested, he, he_touched), (_, mbpp, mbpp_touched) = (shares[key][(b, "base")] for b in ("humaneval", "mbpp"))
        rows.append((name, requested, f"{he} / {mbpp}", f"{he_touched} / {mbpp_touched}", *cells))
    paired = []
    for key, name in CODE_POLICIES[1:]:
        cells = []
        for benchmark in ("humaneval", "mbpp"):
            comparison = summary["benchmarks"][benchmark]["base"]["comparisons"][f"{key}_vs_specref"]
            differences = comparison["paired_differences"]
            cells += [ci_points(differences["break_rate"]), ci_points(differences["accuracy"])]
        paired.append((name, *cells))
    return {
        "code_masking.tex": tabular(source, columns, rows, subheader=subheader, note=(
            "Complete policies at their own budgets. Requested = validation-calibrated target share. Realized = mean "
            "held-out hidden share, or mean blend strength for Soft. Touched = share blended at nonzero strength. "
            "Suite cells are fixed/broken drafts, seed means for Graded and Random. Header counts are wrong/right drafts.")),
        "code_masking_paired.tex": tabular(source, (
            "Policy minus full SpecRef", r"HumanEval $\Delta$B (pp)", r"HumanEval $\Delta$A (pp)",
            r"MBPP $\Delta$B (pp)", r"MBPP $\Delta$A (pp)"), paired, (
            "B = break rate among initially passing drafts, A = pass rate. Paired problem bootstrap 95% intervals "
            "after averaging seeds per problem. Budgets differ between policies.")),
    }


def code_statement(results: Path) -> str:
    """T3-D statement masks against token-level entropy at exactly the same count on every draft."""
    source = f"results/{CODE_STATEMENT}/paired_summary.json"
    summary = read(results / CODE_STATEMENT / "paired_summary.json")
    if summary.get("final") is not True:
        return pending(source)
    rows = []
    for suite, label in (("base", "MBPP"), ("plus", "MBPP+")):
        for target, name in STATEMENT_TARGETS:
            entry = summary["suites"][suite][target]
            statement, entropy, budget = entry["statement"], entry["entropy"], entry["budget"]
            rows.append((
                label, name, f"{budget['target_share']:.2f}", f"{budget['actual_share']:.2f}",
                str(budget["empty_masks"]),
                f"{statement['fixes']}/{entropy['fixes']} of {statement['n_wrong']}",
                f"{statement['breaks']}/{entropy['breaks']} of {statement['n_right']}",
                f"{statement['syntax']['breaks_with_valid_code']}/{entropy['syntax']['breaks_with_valid_code']}",
                ci_points(entry["paired_statement_minus_entropy"]["break_rate"]),
                tables._p(entry["mcnemar"]["breaks"]["p"]),
            ))
    return tabular(source, ("Suite", "Size from", "Requested", "Realized", "Empty", "Fixed", "Broken", "Compiled",
                            r"$\Delta$B (pp)", "Exact"), rows, subheader=(
        "", "", "share", "share", "masks", "S/E", "S/E", "breaks S/E", "[95\\% CI]", "$p$"), note=(
        "Each statement (S) mask is paired with an entropy (E) mask of exactly the same count on every draft. "
        "Requested = mean share implied by the reference policy's count. Realized = mean share hidden by both masks. "
        "Valid code = the edited program still compiled. Delta B = statement minus entropy break rate, paired "
        "bootstrap 95% interval. Exact p = McNemar on breaks."))


def judge_api(results: Path) -> str:
    """Measured judge cost on the held-out test, from the run's metrics (API tokens priced at the run's rates)."""
    source = f"results/{TEST}/metrics.json"
    directory = results / TEST
    if not run_approved(directory):
        return pending(source)
    judge = read(directory / "metrics.json")["judge"]
    usage = judge["usage"]
    rows = [(f"Judge on {judge['n']:,} test drafts", f"{usage['input_tokens']:,}", f"{usage['output_tokens']:,}",
             f"{judge['request_seconds_mean']:.1f}", f"{judge['estimated_api_usd_from_reported_tokens']:.2f}")]
    return tabular(source, ("Calls", "Input tokens", "Output tokens", "Mean s per call", "USD"), rows,
                   "Output tokens include reasoning tokens. USD is estimated from the reported token counts.")
