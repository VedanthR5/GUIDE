"""Write the T3-C and T3-D code figure and tables for team review in docs/reviews/closeout/.

    PYTHONPATH=src python scripts/make_code_evidence.py

These review copies are drawn whatever the approval status. The report copies come from
`make tables figures` and stay as placeholders until the paired summaries are marked `final: true`.
"""
from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide import figures  # noqa: E402
from guide.final_tables import CODE_POLICIES, CODE_SUITES, code_masking_shares, seed_mean  # noqa: E402

OUT = ROOT / "docs" / "reviews" / "closeout"


def read(path: str) -> dict:
    return json.loads((ROOT / "results" / path).read_text())


def tsv(headers, rows) -> str:
    output = io.StringIO()
    writer = csv.writer(output, dialect="excel-tab", lineterminator="\n")
    writer.writerow(headers)
    writer.writerows(rows)
    return output.getvalue()


def interval(entry) -> tuple[str, str]:
    low, high = entry["ci95"]
    return f"{100 * entry['delta']:.1f}", f"{100 * low:.1f} to {100 * high:.1f}"


def masking_table(summary, requested) -> str:
    shares = code_masking_shares(summary, requested)
    rows = []
    for benchmark, suite, label in CODE_SUITES:
        result = summary["benchmarks"][benchmark][suite]
        for key, name in CODE_POLICIES:
            policy = result["policies"][key]
            share_requested, realized, touched = shares[key][(benchmark, suite)]
            row = [label, name, share_requested, realized, touched,
                   f"{seed_mean(policy['mean_fixes'])}/{policy['n_wrong']}",
                   f"{seed_mean(policy['mean_breaks'])}/{policy['n_right']}", f"{100 * policy['a']:.1f}"]
            if key == "specref":
                row += ["", "", "", ""]
            else:
                differences = result["comparisons"][f"{key}_vs_specref"]["paired_differences"]
                row += [*interval(differences["break_rate"]), *interval(differences["accuracy"])]
            rows.append(row)
    return tsv(("Suite", "Policy", "Requested share", "Realized share", "Touched share", "Fixed", "Broken",
                "Pass rate (%)", "Break change vs SpecRef (pp)", "Break change 95% CI (pp)",
                "Pass change vs SpecRef (pp)", "Pass change 95% CI (pp)"), rows)


def statement_table(summary) -> str:
    rows = []
    for suite, label in (("base", "MBPP"), ("plus", "MBPP+")):
        for target, name in (("specref", "Full SpecRef"), ("topk", "Selective TopK")):
            entry = summary["suites"][suite][target]
            budget = entry["budget"]
            for method in ("statement", "entropy"):
                arm, syntax = entry[method], entry[method]["syntax"]
                rows.append([label, name, method, f"{budget['target_share']:.2f}", f"{budget['actual_share']:.2f}",
                             budget["empty_masks"], f"{arm['fixes']}/{arm['n_wrong']}",
                             f"{arm['breaks']}/{arm['n_right']}", syntax["breaks_with_valid_code"],
                             syntax["breaks_with_extraction_syntax_error"], syntax["breaks_with_compile_failure"],
                             *(interval(entry["paired_statement_minus_entropy"]["break_rate"])
                               if method == "statement" else ("", "")),
                             f"{entry['mcnemar']['breaks']['p']:.2g}" if method == "statement" else ""])
    return tsv(("Suite", "Count target from", "Mask", "Requested share", "Realized share", "Empty masks", "Fixed",
                "Broken", "Broken, code still compiles", "Broken, syntax error", "Broken, compile failure",
                "Break change, statement minus entropy (pp)", "95% CI (pp)", "Exact McNemar p"), rows)


def main() -> int:
    masking = read("t3c_comparison/paired_summary.json")
    statement = read("t3d_mbpp_test/paired_summary.json")
    requested = read("t3_code_freeze/t3c_manifest.json")["settings"]["comparison"]["target_share"]
    OUT.mkdir(parents=True, exist_ok=True)
    figures.code_breaks(masking, statement, OUT / "code_breaks.pdf")
    (OUT / "code_masking.tsv").write_text(masking_table(masking, requested))
    (OUT / "code_statement.tsv").write_text(statement_table(statement))
    print(f"Wrote code_breaks.pdf, code_masking.tsv and code_statement.tsv to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
