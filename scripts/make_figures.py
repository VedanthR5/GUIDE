"""Write the report figures in reports/midway/figures/ from results/.

    python scripts/make_figures.py                 # write the PDFs
    python scripts/make_figures.py --out <dir>     # write them somewhere else

Only runs with `final: true` are drawn, the same rule as the tables. A figure whose runs don't
exist yet is still drawn as a skeleton (axes, planned budgets, legend). Commit the PDFs and push
to main: the Overleaf sync copies them into the Overleaf project, where the report can include
them with \\includegraphics{figures/<name>}. Never edit these files by hand.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide import figures  # noqa: E402
from guide.results_index import load_runs  # noqa: E402
from guide.tables import DEV_MASK_CACHE_TAG  # noqa: E402


def specref_free_share_dev() -> float | None:
    """SpecRef's share of the tokens its fixed rules leave visible, on the shared dev subset."""
    f = ROOT / "results" / f"mask_shares_dev_n100_{DEV_MASK_CACHE_TAG}.json"
    return json.loads(f.read_text())["shares"]["specref_share_of_free"]["mean"] if f.exists() else None


FIGURES = {
    "fix_break_test.pdf": lambda rows, p: figures.fix_break_test(rows, p),
    "fb_vs_budget_dev.pdf": lambda rows, p: figures.fb_vs_budget(rows, "dev", p, specref_free_share_dev()),
}


def approved(path: Path) -> dict | None:
    """A study summary approved for manuscript use (`final: true`), or None while approval is pending."""
    summary = json.loads(path.read_text())
    return summary if summary.get("final") is True else None


def copy_generated(source: Path):
    """Copy a figure that an evidence script already generated from results/ into the report."""
    def draw(out: Path) -> Path:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(source.read_bytes())
        return out
    return draw


FINAL_ARENAS = [("Selective ($\\rho$ over all tokens)", "Masked share $\\rho$"),
                ("Fixed rules on ($\\rho_{\\mathrm{free}}$ over the remaining tokens)", "Share of the remaining tokens hidden")]
TEST_RUN = ROOT / "results" / "rq6_refine_test_judge_d9a835d5d7ab_delta"


def learned_gate_test() -> dict:
    summary = approved(ROOT / "results" / "t5g_test_eval" / "summary.json")
    if summary is None:
        raise SystemExit("The held-out learned gate and router follow-up is not approved for the report")
    return summary["sets"]["test"]


def heldout(out: Path, *, include_followup: bool = False) -> Path:
    manifest = json.loads((TEST_RUN / "manifest.json").read_text())
    if manifest["config"].get("final") is not True:
        raise SystemExit("The held-out comparison is not approved for the report")
    followup = learned_gate_test()["arms"] if include_followup else None
    return figures.heldout(json.loads((TEST_RUN / "metrics.json").read_text()), out, followup)


FINAL_FIGURES = {
    "heldout.pdf": heldout,
    "heldout_followup.pdf": lambda out: heldout(out, include_followup=True),
    "gru_gate_sweep.pdf": lambda out: figures.gru_gate_sweep(learned_gate_test(), out),
    "fb_vs_budget_dev.pdf": lambda out: figures.fb_vs_budget(
        load_runs(ROOT / "results", ROOT / "docs" / "compute_log.csv"), "dev", out, specref_free_share_dev(),
        titles=FINAL_ARENAS),
    "fb_vs_budget_main.pdf": lambda out: figures.fb_vs_budget(
        load_runs(ROOT / "results", ROOT / "docs" / "compute_log.csv"), "dev", out, specref_free_share_dev(),
        titles=[("Selective masks", "Share of all tokens"), ("Fixed rules on", "Share of remaining tokens")],
        compact=True),
    # scripts/t5_test_results.py and scripts/make_closeout_evidence.py draw these from the saved outcomes.
    "judge_test_paired.pdf": copy_generated(ROOT / "results" / "rq6_refine_test_judge_d9a835d5d7ab_delta" / "paired_accuracy.pdf"),
    "judge_dev.pdf": copy_generated(ROOT / "docs" / "reviews" / "closeout" / "judge_refinement.pdf"),
    "human_oracle.pdf": copy_generated(ROOT / "docs" / "reviews" / "closeout" / "human_oracle.pdf"),
    "code_breaks.pdf": lambda out: figures.code_breaks(
        approved(ROOT / "results" / "t3c_comparison" / "paired_summary.json"),
        approved(ROOT / "results" / "t3d_mbpp_test" / "paired_summary.json"), out, stacked=True),
    "code_breaks_appendix.pdf": lambda out: figures.code_breaks(
        approved(ROOT / "results" / "t3c_comparison" / "paired_summary.json"),
        approved(ROOT / "results" / "t3d_mbpp_test" / "paired_summary.json"), out, report_layout=True),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/midway/figures")
    ap.add_argument("--report", choices=("midway", "final"), default="midway",
                    help="final also draws the post-midway figures, gated on manuscript approval")
    args = ap.parse_args()
    rows = load_runs(ROOT / "results", ROOT / "docs" / "compute_log.csv")
    out = ROOT / args.out
    for name, draw in FIGURES.items():
        draw(rows, out / name)
    names = list(FIGURES)
    if args.report == "final":
        for name, draw in FINAL_FIGURES.items():
            draw(out / name)
        names += list(FINAL_FIGURES)
    print(f"Wrote {len(names)} figures to {args.out}: {', '.join(names)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
