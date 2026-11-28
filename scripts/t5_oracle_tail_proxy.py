"""CPU comparison on T7's 31 oracle drafts: the human line plus dependents (T7) against judge line plus tail (T5).

Joins T7's saved per-draft outcomes with the T5 judge-guided run on the same frozen drafts. Where the judge's
first line equals the human first line, judge line plus tail is exactly the human line plus tail mask, so
those drafts answer T7's deferred follow-up without new inference. Writes only aggregate counts.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide.evaluate import mcnemar_exact  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--t7-result", type=Path, required=True, help="T7 result.json (Modal volume copy)")
    parser.add_argument("--t7-plan", type=Path, required=True, help="T7 private plan.json")
    parser.add_argument("--t5-rows", type=Path, required=True, help="T5 judge run per_problem.jsonl")
    parser.add_argument("--t5-plan", type=Path, required=True, help="T5 judge plan.json")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    import numpy as np

    t7 = {row["id"]: row for row in json.loads(args.t7_result.read_text())["rows"]}
    t7_plan = {r["id"]: r for r in json.loads(args.t7_plan.read_text())["records"]}
    t5 = {row["id"]: row for row in map(json.loads, args.t5_rows.read_text().splitlines())}
    t5_plan = {r["id"]: r for r in json.loads(args.t5_plan.read_text())["records"]}
    ids = sorted(t7)
    if any(t7[pid]["draft_sha256"] != t5[pid]["draft_sha256"] for pid in ids):
        raise ValueError("T7 and T5 refined different draft texts")

    def human_tail(pid):
        first = min(t7_plan[pid]["masks"]["first_error"])
        return list(range(first, t5_plan[pid]["draft_tokens"]))

    same_start = [pid for pid in ids if t5_plan[pid]["arms"]["judge_tail"] == human_tail(pid)]
    deps = np.array([t7[pid]["arms"]["first_error_and_dependencies"]["correct"] for pid in ids
                     if "first_error_and_dependencies" in t7[pid]["arms"]], dtype=int)
    with_deps = [pid for pid in ids if "first_error_and_dependencies" in t7[pid]["arms"]]
    tail_all = np.array([t5[pid]["arms"]["judge_tail"]["correct"] for pid in with_deps], dtype=int)
    same = [pid for pid in with_deps if pid in same_start]
    deps_same = np.array([t7[pid]["arms"]["first_error_and_dependencies"]["correct"] for pid in same], dtype=int)
    tail_same = np.array([t5[pid]["arms"]["judge_tail"]["correct"] for pid in same], dtype=int)
    share = {pid: (len(t7[pid]["arms"]["first_error_and_dependencies"]["masked_tokens"]) / t7[pid]["draft_tokens"],
                   len(human_tail(pid)) / t7[pid]["draft_tokens"]) for pid in same}
    result = {
        "rq": "RQ6 and RQ9", "t7_drafts": len(ids), "with_dependency_arm": len(with_deps),
        "judge_start_equals_human_start": len(same),
        "on_all_drafts": {"human_line_plus_dependents_fixes": int(deps.sum()),
                          "judge_line_plus_tail_fixes": int(tail_all.sum()), "mcnemar": mcnemar_exact(tail_all, deps)},
        "on_same_start_drafts": {"n": len(same), "human_line_plus_dependents_fixes": int(deps_same.sum()),
                                 "human_line_plus_tail_fixes": int(tail_same.sum()),
                                 "mcnemar": mcnemar_exact(tail_same, deps_same),
                                 "masked_share_mean": {"dependents": float(np.mean([a for a, _ in share.values()])),
                                                       "tail": float(np.mean([b for _, b in share.values()]))}},
        "note": "CPU join of saved outcomes; the T5 run used the same drafts, refiner, seed and S=64 as T7"}
    with args.out.open("x") as f:
        f.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
