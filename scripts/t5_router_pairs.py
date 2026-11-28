"""Pre-registered paired router comparisons on the 43 localized reference drafts, across evaluation runs.

Joins the private per-draft rows of several `t5_compare.py evaluate` runs (same frozen reference) and
reports exact McNemar tests on exact first-error detection for the fit plan's comparisons: supervision
source, hidden states, and training size.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide.finder_metrics import paired_exact  # noqa: E402

VARIANTS = ("entropy", "tokens", "tokens_checker", "hidden", "hidden_checker")
POINTS = ("@0.10", "@0.25", "_top1")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, nargs="+", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    merged = {}
    for path in args.cases:
        for case in map(json.loads, path.read_text().splitlines()):
            if case["id"] in merged:
                if merged[case["id"]]["gold"] != case["gold"]:
                    raise ValueError(f"Reference differs between runs for {case['id']}")
                merged[case["id"]]["predictions"].update(case["predictions"])
            else:
                merged[case["id"]] = case
    cases = list(merged.values())
    pairs = []
    for point in POINTS:
        for v in VARIANTS:
            pairs.append(("supervision_200", f"arith_{v}{point}", f"judge200_{v}{point}"))
            pairs.append(("training_size", f"judge200_{v}{point}", f"judge500_{v}{point}"))
        for source in ("arith", "judge200", "judge500"):
            pairs.append(("hidden_states", f"{source}_tokens{point}", f"{source}_hidden{point}"))
            pairs.append(("hidden_states", f"{source}_tokens_checker{point}", f"{source}_hidden_checker{point}"))
            pairs.append(("over_entropy", f"{source}_entropy{point}", f"{source}_hidden_checker{point}"))
    result = {"rq": "RQ6", "n_cases": len(cases), "comparisons": []}
    for question, a, b in pairs:
        result["comparisons"].append({"question": question, **paired_exact(cases, a, b)})
    with args.out.open("x") as f:
        f.write(json.dumps(result, indent=2) + "\n")
    for c in result["comparisons"]:
        if c["a"].endswith("@0.10") or c["a"].endswith("_top1"):
            print(f"{c['question']:14s} {c['a']:30s} vs {c['b']:30s} a_only={c['a_only']} b_only={c['b_only']} p={c['mcnemar_p']:.3f}")


if __name__ == "__main__":
    main()
