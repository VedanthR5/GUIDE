"""Training-size check for the judge-supervised router on train data only (fit_plan_judge.json).

Five draft-grouped folds of the 500 cohort (seed 10423). In each fold, one router is fitted on the
non-held-out pilot drafts (the 200 cohort's share) and one on all non-held-out drafts (the 500 cohort's
share), each with the penalty its full-cohort fit chose. Both are scored on the same held-out drafts the
judge localized: exact top-1 means the router's highest line is the judge's first wrong line.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from t5_router import ENTROPY_FEATURES, judge_predictions, verified_lines  # noqa: E402

from guide.data import problem_ids  # noqa: E402
from guide.router import fit_router, predict_router  # noqa: E402
from guide.router_data import judge_training_labels  # noqa: E402

VARIANTS = ("entropy", "tokens", "tokens_checker", "hidden", "hidden_checker")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drafts", type=Path, required=True, help="merged 500 cohort drafts.jsonl")
    parser.add_argument("--hidden", type=Path, required=True)
    parser.add_argument("--judge-dir", type=Path, required=True)
    parser.add_argument("--arithmetic-labels", type=Path, required=True)
    parser.add_argument("--fits", type=Path, nargs=2, required=True, metavar=("FITS200_DIR", "FITS500_DIR"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    drafts = [json.loads(line) for line in args.drafts.read_text().splitlines()]
    by_id = {row["id"]: row for row in drafts}
    pilot = set(problem_ids("train", 200, 10423))
    judged, judge_sha = judge_predictions(args.judge_dir, drafts)
    verified = verified_lines(args.arithmetic_labels, drafts)
    with np.load(args.hidden, allow_pickle=False) as archive:
        hidden = {pid: archive[pid] for pid in archive.files}

    def labels_for(row):
        return judge_training_labels(row, judged[row["id"]], verified.get(row["id"], set()))

    order = sorted(by_id)
    permutation = np.random.default_rng(10423).permutation(len(order))
    folds = [sorted(order[j] for j in permutation[k::5]) for k in range(5)]
    targets = {pid: p["first_wrong_line_id"] for pid, p in judged.items()
               if p["status"] == "localized" and labels_for(by_id[pid]).get(p["first_wrong_line_id"]) == (1, 1.0)}
    result = {"rq": "RQ6", "folds": 5, "seed": 10423, "judge_predictions_sha256": judge_sha,
              "held_out_targets": len(targets), "variants": {}}
    for variant in VARIANTS:
        options = {"include_checker": variant.endswith("_checker"), "pca_components": 32,
                   **({"token_features": ENTROPY_FEATURES} if variant == "entropy" else {})}
        uses_hidden = variant.startswith("hidden")
        hits = {"200": 0, "500": 0}
        for size, directory in zip(("200", "500"), args.fits):
            l2 = json.loads((directory / f"{variant}.fit.json").read_text())["l2"]
            for held in folds:
                held_set = set(held)
                train = [by_id[pid] for pid in order if pid not in held_set and (size == "500" or pid in pilot)]
                model, _ = fit_router(train, {}, l2=l2, hidden=hidden if uses_hidden else None,
                                      labels_for=labels_for, **options)
                for pid in held:
                    if pid not in targets:
                        continue
                    scores = predict_router(model, by_id[pid], hidden[pid] if uses_hidden else None)
                    hits[size] += max(scores, key=lambda s: s["probability"])["line_id"] == targets[pid]
        result["variants"][variant] = {size: {"k": k, "n": len(targets)} for size, k in hits.items()}
        result["variants"][variant]["gain_points"] = round(100 * (hits["500"] - hits["200"]) / len(targets), 1)
        print(variant, result["variants"][variant], flush=True)
    best = max(VARIANTS, key=lambda v: result["variants"][v]["500"]["k"])
    result["best_variant_500"] = best
    result["expand_to_1000_by_rule"] = result["variants"][best]["gain_points"] >= 5
    with args.out.open("x") as f:
        f.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "variants"}, indent=2))


if __name__ == "__main__":
    main()
