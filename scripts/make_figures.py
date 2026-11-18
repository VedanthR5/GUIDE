"""Write the report figures in reports/midway/figures/ from results/.

    python scripts/make_figures.py                 # write the PDFs
    python scripts/make_figures.py --out <dir>     # write them somewhere else

Only runs with `final: true` are drawn, the same rule as the tables. A figure whose runs don't
exist yet is still drawn as a skeleton (axes, planned budgets, legend). Commit the PDFs and push
to main: the Overleaf sync copies them into the Overleaf project, where a section file includes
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/midway/figures")
    args = ap.parse_args()
    rows = load_runs(ROOT / "results", ROOT / "docs" / "compute_log.csv")
    out = ROOT / args.out
    for name, draw in FIGURES.items():
        draw(rows, out / name)
    print(f"Wrote {len(FIGURES)} figures to {args.out}: {', '.join(FIGURES)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
