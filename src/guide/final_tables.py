"""LaTeX tables for the final report's post-midway results."""
from __future__ import annotations

import json
from pathlib import Path

from guide import tables

ORACLE = "rq9_oracle_07303cd70596af8f"
TEST = "rq6_refine_test_judge_d9a835d5d7ab_delta"
FOLLOWUP_ROUTERS = (
    ("router_tail", "Logistic line router"),
    ("gru_line_tail", "GRU line router"),
    ("transformer_line_tail", "Transformer line router"),
)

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
    ("judge_tail", "GUIDE"),
    ("judge_tail_entropy", "Entropy, GUIDE count"),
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


def followup(results: Path) -> dict[str, str]:
    """Report the approved T5 follow-up from its scored and replayed summaries."""
    sources = {split: f"t5g_{split}_eval/summary.json" for split in ("test", "dev")}
    summaries = {split: read(results / source) for split, source in sources.items()}
    outputs = {"followup_placement.tex": "test", "followup_gates.tex": "test", "followup_dev.tex": "dev"}
    if any(summary.get("final") is not True for summary in summaries.values()):
        return {name: pending(f"results/{sources[split]}") for name, split in outputs.items()}

    test = summaries["test"]["sets"]["test"]["arms"]
    dev = summaries["dev"]["sets"]["dev400"]["arms"]
    gate_names = (("logreg", "Logistic"), ("trees", "Boosted trees"), ("gru", "GRU"),
                  ("transformer", "Transformer"))
    gates = [
        ("specref_s64", "Full SpecRef"),
        ("gru_gate@break_even", "GRU, break-even (primary)"),
        *((f"{key}_gate@break_even", f"{label}, break-even") for key, label in gate_names if key != "gru"),
        *((f"{key}_gate@0.5", f"{label}, 0.50") for key, label in gate_names),
        ("router_gate@0.25", "Logistic line router as gate"),
        ("entropy_gate@same_count", "Entropy gate, same draft count"),
        ("perfect_gate", "Perfect gate (upper bound)"),
        ("vote_s8", "Answer vote (exploratory)"),
        ("gru_gate_plus_vote", "GRU gate + vote (exploratory)"),
    ]
    placement = [entry for key, label in FOLLOWUP_ROUTERS
                 for entry in ((key, label), (f"{key}_entropy", f"Entropy for {label}"))]
    diagnostics = [
        ("specref_s64", "Full SpecRef"),
        ("gru_gate@break_even", "GRU, break-even (primary)"),
        ("vote_s8", "Answer vote"),
        ("gru_gate_plus_vote", "GRU gate + vote"),
        ("soft_hint20", r"Soft hint (20\% mask embedding)"),
        ("soft_hint50", r"Soft hint (50\% mask embedding)"),
        *placement,
    ]
    return {
        "followup_placement.tex": followup_table(f"results/{sources['test']}", test, placement),
        "followup_gates.tex": followup_table(f"results/{sources['test']}", test, gates),
        "followup_dev.tex": followup_table(f"results/{sources['dev']}", dev, diagnostics),
    }


def followup_table(source: str, arms: dict, policies: list[tuple[str, str]]) -> str:
    rows = []
    for key, name in policies:
        arm = arms[key]
        paired = arm.get("vs_reference")
        share = arm.get("masked_share_mean")
        rows.append((
            name, f"{100 * arm['accuracy']:.1f}", str(arm["fixes"]), str(arm["breaks"]),
            f"{100 * arm['share_edited']:.1f}", f"{100 * share:.1f}" if share is not None else tables.MISSING,
            f"{pp(paired['delta_accuracy'])} {interval(*paired['paired_ci95'])}" if paired else tables.MISSING,
            tables._p(paired["p"]) if paired else tables.MISSING,
        ))
    return tabular(source, (r"Policy", r"$A$ (\%)", "Fixes", "Breaks", r"Selected (\%)", r"Masked (\%)",
                            r"$\Delta A$ [95\% CI]", "$p$"), rows)


def oracle(results: Path, *, compact: bool = False) -> str:
    filenames = "closeout" if compact else "{closeout,reasoning_review_summary}"
    source = f"results/{ORACLE}/{filenames}.json"
    directory = results / ORACLE
    if not run_approved(directory):
        return pending(source)
    arms = read(directory / "closeout.json")["oracle_metrics"]["arms"]
    if compact:
        names = ("First wrong line", "Entropy (line count)", "Line + dependents", "Entropy (expanded count)")
        return tabular(source, ("Mask", "Share", "Fixes"), [
            (name, f"{arms[key]['masked_share_mean']:.2f}", f"{arms[key]['fixes']}/{arms[key]['n']}")
            for (key, _), name in zip(ORACLE_ARMS, names, strict=True)
        ])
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
        ("judge_tail__vs__judge_tail_entropy", "GUIDE vs same-count entropy"),
        ("judge_gated_specref__vs__specref", "Judge gate vs full SpecRef"),
        ("judge_tail__vs__specref", "GUIDE vs full SpecRef"),
        ("judge_tail__vs__fixed_suffix", "GUIDE vs finder-free suffix"),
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
    router_source = "results/rq6_router_dev/summary_judge.json"
    summary = read(results / "rq6_finders_dev" / "summary.json")
    router = read(results / "rq6_router_dev" / "summary_judge.json")
    sources = f"{source} and {router_source}"
    if any(report.get("final") is not True for report in (summary, router)):
        return pending(sources)
    methods = summary["strata"]["pilot"]["methods"]
    router_methods = router["strata"]["pilot"]["methods"]
    abstaining = (
        ("Arithmetic checker", methods["checker"]),
        ("Entropy, at cutoff", methods["entropy@0.10"]),
        ("Phi-2 router, at cutoff", router_methods["judge500_hidden_checker@0.10"]),
        ("Language model judge", methods["judge"]),
    )
    forced = (
        ("Highest-entropy line", methods["entropy_top1"]),
        ("Phi-2 router, top line", router_methods["judge500_hidden_checker_top1"]),
    )
    return tables.header(sources, None) + "\n".join([
        r"\begin{tabular}{lrr}",
        r"\hline",
        r"Finder & Exact error & False alarms \\",
        r"\hline",
        r"\multicolumn{3}{l}{\textit{May report no error}} \\",
        *(f"{label} & {count(method['exact_first'])} & {count(method['clean_draft_fire'])}" + r" \\"
          for label, method in abstaining),
        r"\hline",
        r"\multicolumn{3}{l}{\textit{Always flags its top line}} \\",
        *(f"{label} & {count(method['exact_first'])} & {tables.MISSING}" + r" \\"
          for label, method in forced),
        r"\hline",
        r"\end{tabular}",
        "",
    ])


def router_dev(results: Path, *, by_feature: bool = False) -> str:
    source = "results/rq6_router_dev/summary_{arithmetic,judge}.json"
    directory = results / "rq6_router_dev"
    arithmetic = read(directory / "summary_arithmetic.json")
    judge = read(directory / "summary_judge.json")
    if any(summary.get("final") is not True for summary in (arithmetic, judge)):
        return pending(source)
    if by_feature:
        rows = []
        for feature, label in (
            ("entropy", "Entropy only"),
            ("tokens", "Token and position features"),
            ("tokens_checker", "Token features + checker"),
            ("hidden", "Token features + hidden states"),
            ("hidden_checker", "Token features + hidden states + checker"),
        ):
            counts = []
            for summary, cohort in ((arithmetic, "arith"), (judge, "judge200"), (judge, "judge500")):
                methods = summary["strata"]["pilot"]["methods"]
                key = f"{cohort}_{feature}"
                gated, ranked = methods[f"{key}@0.10"], methods[f"{key}_top1"]
                counts.append(" / ".join(str(value["numerator"]) for value in (
                    gated["exact_first"], ranked["exact_first"], gated["clean_draft_fire"],
                )))
            rows.append((label, *counts))
        return tabular(source, ("Router features", "Arithmetic (200)", "Judge (200)", "Judge (500)"), rows)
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
    value = round(float(value), 2)
    return f"{value:.0f}" if value.is_integer() else f"{value:.2f}"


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


def code_masking(results: Path, *, include_plus: bool = False) -> dict[str, str]:
    """T3-C complete-policy comparison on the four held-out code suites."""
    source = f"results/{CODE_MASKING}/paired_summary.json"
    summary = read(results / CODE_MASKING / "paired_summary.json")
    paired_suites = [("base", "", "")]
    if include_plus:
        paired_suites.append(("plus", "_plus", "+"))
    if summary.get("final") is not True:
        return {"code_masking.tex": pending(source), **{
            f"code_masking_paired{suffix}.tex": pending(source) for _, suffix, _ in paired_suites
        }}
    manifest = read(results / "t3_code_freeze" / "t3c_manifest.json")
    shares = code_masking_shares(summary, manifest["settings"]["comparison"]["target_share"])
    suites = [summary["benchmarks"][b][s] for b, s, _ in CODE_SUITES]
    first = [suite["policies"]["specref"] for suite in suites]
    columns = ("Policy", "Requested", "Realized", "Touched", *(label for _, _, label in CODE_SUITES))
    subheader = ("", "share", "HE / MBPP", "HE / MBPP", *(f"{p['n_wrong']}/{p['n_right']}" for p in first))
    rows = []
    for key, name in CODE_POLICIES:
        cells = [f"{seed_mean(s['policies'][key]['mean_fixes'])}/{seed_mean(s['policies'][key]['mean_breaks'])}"
                 for s in suites]
        (requested, he, he_touched), (_, mbpp, mbpp_touched) = (shares[key][(b, "base")] for b in ("humaneval", "mbpp"))
        rows.append((name, requested, f"{he} / {mbpp}", f"{he_touched} / {mbpp_touched}", *cells))
    outputs = {
        "code_masking.tex": tabular(source, columns, rows, subheader=subheader, note=(
            "Complete policies at their own budgets. Requested = validation-calibrated target share. Realized = mean "
            "held-out hidden share, or mean blend strength for Soft. Touched = share blended at nonzero strength. "
            "Suite cells are fixed/broken drafts, seed means for Graded and Random. Header counts are wrong/right drafts.")),
    }
    for suite, suffix, marker in paired_suites:
        paired = []
        for key, name in CODE_POLICIES[1:]:
            cells = []
            for benchmark in ("humaneval", "mbpp"):
                comparison = summary["benchmarks"][benchmark][suite]["comparisons"][f"{key}_vs_specref"]
                differences = comparison["paired_differences"]
                cells += [ci_points(differences["break_rate"]), ci_points(differences["accuracy"])]
            paired.append((name, *cells))
        outputs[f"code_masking_paired{suffix}.tex"] = tabular(source, (
            "Policy", rf"HumanEval{marker} $\Delta B$", rf"HumanEval{marker} $\Delta A$",
            rf"MBPP{marker} $\Delta B$", rf"MBPP{marker} $\Delta A$"), paired, (
            "B = break rate among initially passing drafts, A = pass rate. Differences are in percentage points "
            "with paired problem-bootstrap 95% intervals after averaging seeds per problem. Budgets differ between policies."))
    return outputs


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
    return tabular(source, ("Suite", "Target", "Req.", "Real.", "Empty", "Fixed", "Broken", "Compiled",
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
    sent = judge["n"] - judge["status_counts"]["empty"]
    rows = [(f"{sent:,}", f"{judge['timed_requests']:,}", f"{usage['input_tokens']:,}", f"{usage['output_tokens']:,}",
             f"{judge['request_seconds_mean']:.1f}", f"{judge['estimated_api_usd_from_reported_tokens']:.2f}")]
    return tabular(source, ("Sent", "Timed", "Input tokens", "Output tokens", "Mean s", "USD"), rows,
                   "Output tokens include reasoning tokens. USD is estimated from the reported token counts.")


def pp(value: float) -> str:
    return tables.signed_points(value)


def interval(low: float, high: float) -> str:
    return f"[{pp(low)}, {pp(high)}]"


def oracle_paired(results: Path) -> str:
    """Human-located masks against entropy masks of exactly the same size, on the same wrong drafts."""
    source = f"results/{ORACLE}/closeout.json"
    if not run_approved(results / ORACLE):
        return pending(source)
    metrics = read(results / ORACLE / "closeout.json")["oracle_metrics"]
    rows = []
    for key, label in (("first_error_vs_entropy", "First wrong line"),
                       ("expanded_vs_entropy", "First wrong line and dependent lines")):
        entry = metrics[key]
        rows.append((label, f"{entry['fixes_oracle']}/{entry['n']}", f"{entry['fixes_entropy']}/{entry['n']}",
                     pp(entry["delta_fix_rate"]), interval(*entry["paired_ci95"]), tables._p(entry["mcnemar"]["p"])))
    return tabular(source, ("Human-located mask", "Fixed", "Entropy fixed", r"$\Delta F$ (pp)", "95\\% CI",
                            "Exact $p$"), rows)


REVIEW_ARMS = (("first_error", "First wrong line"), ("first_error_entropy", "Entropy, first-line count"),
               ("first_error_and_dependencies", "First line and dependents"),
               ("expanded_entropy", "Entropy, expanded count"))


def reasoning_review(results: Path) -> str:
    """The blinded human reading of eight edits per mask."""
    source = f"results/{ORACLE}/reasoning_review_summary.json"
    if not run_approved(results / ORACLE):
        return pending(source)
    arms = read(results / ORACLE / "reasoning_review_summary.json")["by_arm"]
    rows = [(name, *(f"{arms[key][field]}/{arms[key]['reviewed']}" for field in (
        "endpoint_correct", "first_error_repaired", "downstream_consistent", "new_material_error",
        "full_reasoning_repair"))) for key, name in REVIEW_ARMS]
    return tabular(source, ("Mask", "Correct answer", "First error repaired", "Downstream consistent",
                            "New error", "Full repair"), rows)


COVERAGE_RUNS = (
    ("decomp_specref_dev", "Full SpecRef"), ("decomp_fixed_only_dev", "Fixed rules only"),
    ("decomp_math_only_dev", "Math window only"), ("decomp_tail_only_dev", "Tail only"),
    ("decomp_entropy_only_dev", "Top 60\\% entropy only"), ("decomp_count_entropy_dev", "Entropy, fixed-rule count"),
    ("decomp_count_random_dev", "Random, fixed-rule count"),
    ("m_sel_topk_30_dev", "Selective TopK, 0.30"), ("m_sel_thresh_30_dev", "Selective Thresh, 0.30"),
    ("m_sel_graded_30_dev", "Selective Graded, 0.30"), ("m_sel_random_30_dev", "Selective Random, 0.30"),
    ("m_sel_soft_30_dev", "Selective Soft, 0.30"), ("m_sel_topk_45_dev", "Selective TopK, 0.45"),
    ("m_sel_graded_45_dev", "Selective Graded, 0.45"),
    ("m_nm_topk_25_dev", "Fixed rules on, TopK, 0.25"), ("m_nm_graded_25_dev", "Fixed rules on, Graded, 0.25"),
    ("m_nm_topk_50_dev", "Fixed rules on, TopK, 0.50"), ("m_nm_thresh_50_dev", "Fixed rules on, Thresh, 0.50"),
    ("m_nm_graded_50_dev", "Fixed rules on, Graded, 0.50"), ("m_nm_soft_50_dev", "Fixed rules on, Soft, 0.50"),
    ("m_nm_topk_75_dev", "Fixed rules on, TopK, 0.75"), ("m_nm_graded_75_dev", "Fixed rules on, Graded, 0.75"),
)


def coverage(results: Path) -> str:
    """Finding versus fixing: complete first-line coverage and fixes with and without it, per saved mask."""
    source = f"results/{ORACLE}/closeout.json"
    if not run_approved(results / ORACLE):
        return pending(source)
    closeout = read(results / ORACLE / "closeout.json")
    analysis = closeout["saved_mask_analysis"]
    rows = []
    for key, label in COVERAGE_RUNS:
        if key not in analysis:
            continue
        joint = analysis[key]["coverage_and_fixing"]
        given, without = joint["given_coverage"], joint["without_coverage"]
        rows.append((label, f"{100 * analysis[key]['finding_fixing_model']['coverage_rate']:.0f}",
                     f"{seed_mean(given['fixed'])}/{seed_mean(given['denominator'])}",
                     f"{seed_mean(without['fixed'])}/{seed_mean(without['denominator'])}"))
    model = closeout["model_assessment"]
    rows.append((r"\textit{Hard masks fixing drafts without full coverage}", "", "",
                 f"{model['hard_mask_runs_with_fixes_despite_incomplete_coverage']}/{model['hard_mask_runs']} masks"))
    return tabular(source, ("Saved mask", "Covered (\\%)", "Fixed if covered", "Fixed if not covered"), rows,
                   "Covered = every token of the human-labeled first wrong line hidden. Soft counts positive strength.")


def heldout_paired(results: Path) -> str:
    """Held-out paired differences in accuracy, fix rate and break rate, with what each comparison holds fixed."""
    source = f"results/{TEST}/metrics.json"
    if not run_approved(results / TEST):
        return pending(source)
    metrics = read(results / TEST / "metrics.json")
    paired, base = metrics["paired"], metrics["arms"]["no_edit"]
    rows = []
    for key, label in (("judge_tail__vs__judge_tail_entropy", "GUIDE vs matched entropy"),
                       ("judge_gated_specref__vs__specref", "Judge gate vs full SpecRef"),
                       ("judge_tail__vs__specref", "GUIDE vs full SpecRef"),
                       ("judge_tail__vs__fixed_suffix", "GUIDE vs finder-free suffix"),
                       ("judge_tail__vs__judge_gated_specref", "GUIDE vs judge gate"),
                       ("judge_tail__vs__no_edit", "GUIDE vs unedited Phi-2")):
        c = paired[key]
        wrong, right = base["initially_wrong"], base["initially_right"]
        d_fix = (c["fixes_a"] - c["fixes_b"]) / wrong
        d_break = (c["breaks_a"] - c["breaks_b"]) / right
        rows.append((label, f"{pp(c['delta_accuracy'])} {interval(*c['paired_ci95'])}", tables._p(c["mcnemar"]["p"]),
                     f"{pp(d_fix)} {interval(*c['paired_fix_ci95'])}", tables._p(c["fix_mcnemar"]["p"]),
                     f"{pp(d_break)} {interval(*c['paired_break_ci95'])}", tables._p(c["break_mcnemar"]["p"])))
    return tabular(source, ("Comparison", r"$\Delta A$", "$p_A$", r"$\Delta F$", "$p_F$", r"$\Delta B$", "$p_B$"),
                   rows, "Differences in percentage points with paired bootstrap 95% intervals. p = exact McNemar.")


def transport(results: Path) -> str:
    """The judge through two interfaces on the same labeled development pilot."""
    source = "results/rq6_judge_pilot_dev/api_transport_reference.json"
    data = read(results / "rq6_judge_pilot_dev" / "api_transport_reference.json")
    rows = [(name, "{k}/{n}".format(**data[key]["exact_first"]), "{k}/{n}".format(**data[key]["clean_draft_fire"]))
            for key, name in (("codex", "Codex command line (development)"), ("api", "OpenAI API (held-out test)"))]
    return tabular(source, ("Judge interface", "Exact first error", "Clean drafts flagged"), rows)


def router_labels(results: Path) -> str:
    """Router training supervision actually available, by label source and training-set size."""
    source = "results/rq6_router_train/label_yield.json"
    data = read(results / "rq6_router_train" / "label_yield.json")
    rows = []
    for source_key, size, name in (("arithmetic", "200", "Verified arithmetic errors"),
                                   ("judge", "200", "Judge labels"), ("judge", "500", "Judge labels")):
        d = data[source_key][size]
        rows.append((name, d["drafts"], d["drafts_with_positive"], d["positive_lines"], d["negative_lines"]))
    return tabular(source, ("Labels", "Drafts", "Drafts with an error line", "Error lines", "Correct lines"),
                   [tuple(str(v) for v in row) for row in rows])


def judge_dispositions(results: Path) -> str:
    """What the judge returned on the 1,319 test drafts, and its measured cost."""
    source = f"results/{TEST}/metrics.json"
    if not run_approved(results / TEST):
        return pending(source)
    judge = read(results / TEST / "metrics.json")["judge"]
    status, usage = judge["status_counts"], judge["usage"]
    rows = [("Test drafts evaluated", f"{judge['n']:,}"),
            ("Nonempty drafts sent", f"{judge['n'] - status['empty']:,}"),
            ("First wrong line located", f"{status['localized']:,}"),
            ("No error found", f"{status['no_error']:,}"), ("Error not placeable on one line", f"{status['unlocalizable']:,}"),
            ("Empty draft, not sent", f"{status['empty']:,}"), ("Requests with timing", f"{judge['timed_requests']:,}"),
            ("Mean seconds per request", f"{judge['request_seconds_mean']:.1f}"),
            ("Input / output tokens", f"{usage['input_tokens']:,} / {usage['output_tokens']:,}"),
            ("API cost (USD)", f"{judge['estimated_api_usd_from_reported_tokens']:.2f}")]
    return tabular(source, ("Judge on the held-out test", "Value"), rows,
                   "Output tokens include reasoning tokens. Cost is estimated from the reported token counts.")


def drop_skeleton_rows(tex: str, label_cells: int) -> str:
    """Remove rows of planned comparisons that were never run (every value cell is --)."""
    kept = []
    for line in tex.split("\n"):
        body = line.rstrip()
        body = body[:-2] if body.endswith("\\\\") else body
        cells = [c.strip() for c in body.split("&")]
        if line.rstrip().endswith("\\\\") and len(cells) > label_cells and all(
                c == tables.MISSING for c in cells[label_cells:]):
            continue
        kept.append(line)
    return "\n".join(kept)


FINAL_ARENA_LABELS = (("All math hidden", "Fixed rules on"), ("all math hidden", "fixed rules on"))


def relabel(tex: str) -> str:
    for old, new in FINAL_ARENA_LABELS:
        tex = tex.replace(old, new)
    return tex


def oracle_proxy(results: Path) -> str:
    """The human dependent-line mask against the judge suffix on the same wrong drafts, at different budgets."""
    source = "results/rq6_refine_dev/oracle_tail_proxy.json"
    data = read(results / "rq6_refine_dev" / "oracle_tail_proxy.json")
    same = data["on_same_start_drafts"]
    rows = [("First wrong line and dependent lines", f"{data['on_all_drafts']['human_line_plus_dependents_fixes']}/{data['t7_drafts']}",
             f"{same['masked_share_mean']['dependents']:.2f}"),
            ("GUIDE (judge suffix)", f"{data['on_all_drafts']['judge_line_plus_tail_fixes']}/{data['t7_drafts']}",
             f"{same['masked_share_mean']['tail']:.2f}"),
            ("Judge starts at the human first line", f"{data['judge_start_equals_human_start']}/{data['t7_drafts']}", ""),
            ("Exact McNemar $p$, fixes", tables._p(data["on_all_drafts"]["mcnemar"]["p"]), "")]
    return tabular(source, ("Mask on the 31 wrong drafts", "Fixed", "Share"), rows,
                   "Share = mean hidden share on the drafts where both masks start at the same line.")


def latex_text(text: str) -> str:
    for old, new in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"),
                     ("_", r"\_"), ("{", r"\{"), ("}", r"\}")):
        text = text.replace(old, new)
    return text


def judge_prompt(results: Path) -> str:
    """The judge's fixed instructions, reprinted from the prompt file."""
    source = "data/labels/rq6/judge_prompt.txt"
    text = (results.parent / source).read_text().strip()
    paragraphs = [latex_text(" ".join(block.split())) for block in text.split("\n\n")]
    return tables.header(source, None) + "{\\footnotesize\n" + "\n\n".join(paragraphs) + "\n\\par}\n"
