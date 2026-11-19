"""Measure frozen code mask budgets and forward-pass exposure without editing."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import fmean

import numpy as np
from t3_grade_control import save, verified_inputs

from guide.pipeline import _make_mask, problem_seed
from guide.refine import MODEL_ID, tokenize_draft


def replay(run_dir):
    from transformers import AutoTokenizer

    launch, problems, drafts, _, _ = verified_inputs(run_dir)
    cfg = launch["config"]
    frozen = json.loads(Path("results/t3_code_freeze/validation_masks.json").read_text())
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=cfg["assets"]["llada"],
                                             local_files_only=True, trust_remote_code=True)
    realized = {name: [] for name in frozen["policies"]}
    for problem in problems:
        row = drafts[problem.id]
        text = row["draft"]
        _, _, spans = tokenize_draft(tokenizer, row["prompt"], text)
        tokens = [text[a:b] for a, b in spans]
        for name, entry in frozen["policies"].items():
            for seed in entry["seeds"]:
                rng = np.random.default_rng(problem_seed(seed, problem.id))
                hide, strengths, counts = _make_mask(entry["mask"], row["token_spans"], row["entropy_norm"],
                                                       spans, tokens, rng)
                size = len(hide) or 1
                touched = counts["hidden"]
                realized[name].append({"share": float((strengths if strengths is not None else hide).sum()) / size,
                                       "touched": touched / size, "passes": min(cfg["refine"]["steps"], touched),
                                       "empty": not len(hide)})
    return {"benchmark": launch["benchmark"], "n": len(problems),
            "freeze_config_sha256": launch["freeze_config_sha256"],
            "validation_receipt_sha256": launch["mask_receipt_sha256"],
            "policies": {
                name: {"seeds": len(frozen["policies"][name]["seeds"]),
                       "mean_share_all": fmean(r["share"] for r in rows),
                       "mean_share_nonempty": fmean(r["share"] for r in rows if not r["empty"]),
                       "mean_touched_all": fmean(r["touched"] for r in rows),
                       "total_projected_passes": sum(r["passes"] for r in rows)}
                for name, rows in realized.items()
            }}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    save(args.run_dir / "frozen_policy_mask_replay.json", replay(args.run_dir))


if __name__ == "__main__":
    main()
