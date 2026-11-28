"""Training-label yield and error-type mix for arithmetic (protocol) and judge labels on the same train drafts."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from t5_router import judge_predictions, verified_lines  # noqa: E402

from guide.data import problem_ids  # noqa: E402
from guide.router_data import judge_training_labels, qualified_training_labels  # noqa: E402


def tally(rows, labeler, kinds=None):
    pos = neg = weight_neg = drafts_pos = drafts_any = 0
    types = Counter()
    for row in rows:
        labels = labeler(row)
        drafts_any += bool(labels)
        p = [lid for lid, (y, _) in labels.items() if y == 1]
        pos += len(p)
        drafts_pos += bool(p)
        neg += sum(y == 0 for y, _ in labels.values())
        weight_neg += sum(w for y, w in labels.values() if y == 0)
        if kinds and p:
            types[kinds(row)] += 1
    return {"drafts": len(rows), "drafts_with_any_label": drafts_any, "drafts_with_positive": drafts_pos,
            "positive_lines": pos, "negative_lines": neg, "negative_weight": weight_neg,
            **({"positive_drafts_by_error_type": dict(types)} if kinds else {})}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drafts", type=Path, required=True, help="merged 500 cohort drafts.jsonl")
    parser.add_argument("--judge-dir", type=Path, required=True)
    parser.add_argument("--arithmetic-labels", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    drafts = [json.loads(line) for line in args.drafts.read_text().splitlines()]
    pilot = set(problem_ids("train", 200, 10423))
    judged, judge_sha = judge_predictions(args.judge_dir, drafts)
    verified = verified_lines(args.arithmetic_labels, drafts)

    def judge(row):
        return judge_training_labels(row, judged[row["id"]], verified.get(row["id"], set()))

    def arithmetic(row):
        return qualified_training_labels(row, verified.get(row["id"], set()))

    def kind(row):
        p = judged[row["id"]]
        return p["error_type"] if p["status"] == "localized" else "human_verified_arithmetic_only"

    cohorts = {"200": [r for r in drafts if r["id"] in pilot], "500": drafts}
    result = {"rq": "RQ6", "judge_predictions_sha256": judge_sha,
              "judge_status_500": dict(Counter(p["status"] for p in judged.values())),
              "arithmetic": {"200": tally(cohorts["200"], arithmetic)},
              "judge": {size: tally(rows, judge, kind) for size, rows in cohorts.items()}}
    with args.out.open("x") as f:
        f.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
