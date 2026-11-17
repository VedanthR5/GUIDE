"""Rebuild results/index.csv from the results/<run>/ folders (one row per run).

    python scripts/make_index.py            # write results/index.csv
    python scripts/make_index.py --check    # exit 1 if results/index.csv is out of date (CI)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide.results_index import index_csv, load_runs  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="fail if the file on disk is out of date")
    args = ap.parse_args()
    text = index_csv(load_runs(ROOT / "results", ROOT / "docs" / "compute_log.csv"))
    out = ROOT / "results" / "index.csv"
    if args.check:
        if not out.exists() or out.read_text() != text:
            print("::error::results/index.csv is out of date. Run `make index` and commit it.")
            return 1
        print("results/index.csv is up to date.")
        return 0
    out.write_text(text)
    print(f"Wrote {out.relative_to(ROOT)} ({text.count(chr(10)) - 1} runs).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
