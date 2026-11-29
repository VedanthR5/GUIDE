"""Calibrate the frozen code masking policies using only archived MBPP validation features."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from statistics import fmean

import numpy as np
import yaml

from guide.align import transfer_scores
from guide.budgets import Draft, calibrate, mean_share
from guide.mask import specref_expand
from guide.pipeline import _make_mask
from guide.refine import MODEL_ID, tokenize_draft


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(freeze_path, run_path, *, extraction_v3=False):
    from transformers import AutoTokenizer

    freeze = yaml.safe_load(freeze_path.read_text())
    launch_path = run_path / "launch.json"
    launch = json.loads(launch_path.read_text())
    cfg = launch["config"]
    if cfg["data"] != {"dataset": "mbpp", "split": "validation", "limit": 90} or cfg["final"]:
        raise ValueError("Code calibration requires the frozen MBPP validation run")
    if (cfg["assets"]["llada"], cfg["assets"]["phi2"], cfg["mask"], cfg["refine"]["steps"]) != (
        freeze["refine"]["revision"], freeze["draft"]["revision"], freeze["policies"]["specref"]["mask"],
        freeze["refine"]["steps"],
    ):
        raise ValueError("Calibration draft provenance differs from the frozen control")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=cfg["assets"]["llada"],
                                             local_files_only=True, trust_remote_code=True)
    cut_drafts = 0
    if extraction_v3:
        from guide.code_draft import cut_cached_draft
        from guide.code_prompt import EXTRACTION_VERSION

        if freeze["draft"]["extraction"] != EXTRACTION_VERSION:
            raise ValueError("Frozen extraction differs from the cached draft cutter")
        phi = AutoTokenizer.from_pretrained(freeze["draft"]["model"], revision=cfg["assets"]["phi2"],
                                            local_files_only=True)
    validation, ids, shard_hashes = [], [], {}
    for idx in range(cfg["validation"]["shards"]):
        path = run_path / f"shard_{idx}.json"
        shard_hashes[path.name] = sha(path)
        shard = json.loads(path.read_text())
        if shard["source_sha"] != cfg["_git_sha"]:
            raise ValueError("Validation shard source differs from launch")
        if [row["id"] for row in shard["drafts"]] != launch["ids"][idx::cfg["validation"]["shards"]]:
            raise ValueError("Unexpected MBPP validation IDs")
        for row in shard["drafts"]:
            if extraction_v3:
                archived_text = row["draft"]
                row = cut_cached_draft(row, phi)
                cut_drafts += row["draft"] != archived_text
                if len(row["token_spans"]) != len(row["entropy_norm"]):
                    raise ValueError(f"Misaligned Phi-2 entropy on {row['id']}")
            text = row["draft"]
            _, _, spans = tokenize_draft(tokenizer, row["prompt"], text)
            scores = transfer_scores(row["token_spans"], row["entropy_norm"], spans)
            if not np.isfinite(scores).all():
                raise ValueError("Nonfinite transferred entropy")
            ids.append(row["id"])
            validation.append(Draft(scores, [text[a:b] for a, b in spans]))
    if len(ids) != len(set(ids)) or set(ids) != set(launch["ids"]):
        raise ValueError("MBPP validation cache does not match the launch cohort")

    comparison = freeze["comparison"]
    target, tolerance = comparison["target_share"], comparison["validation_share_tolerance"]
    resolved = {}
    for name, policy in freeze["policies"].items():
        rule = policy["mask"]
        autos = [k for k, v in rule.items() if v == "auto"]
        if not autos:
            shares = []
            for draft in validation:
                n = len(draft.scores)
                spans = [(i, i + 1) for i in range(n)]
                hide, _, _ = _make_mask(rule, spans, draft.scores, spans, draft.texts, None)
                shares.append(hide.sum() / n if n else 0.0)
            resolved[name] = {**policy, "validation_mean_share": fmean(shares)}
            continue
        (param,) = autos
        calibrated = calibrate(validation, rule, target)
        frozen_rule = {**rule, param: calibrated[param]}
        achieved = mean_share(validation, frozen_rule, calibrated[param])
        if abs(achieved - target) > tolerance:
            raise ValueError(f"{name} missed the validation mask budget: {achieved:.4f}")
        resolved[name] = {**policy, "mask": frozen_rule, "validation_expected_share_nonempty": achieved}
        if name == "soft":
            from guide.mask import soft
            resolved[name]["validation_touched_share_nonempty"] = fmean(
                float((soft(d.scores, frozen_rule[param], rule["w"]) > 0).mean()) for d in validation if len(d.scores)
            )

    extraction = {"extraction": EXTRACTION_VERSION, "cut_drafts": cut_drafts} if extraction_v3 else {}
    return {"split": "mbpp-validation", "n": len(ids), **extraction,
            "empty_drafts": sum(not len(d.scores) for d in validation),
            "freeze_config_sha256": sha(freeze_path), "validation_launch_sha256": sha(launch_path),
            "validation_shards_sha256": shard_hashes, "policies": resolved,
            "arena": comparison["arena"], "target": target,
            "math_window_mean_share": fmean(float(specref_expand(np.zeros(len(d.scores), bool), d.texts,
                                                                   position_cutoff=None).mean()) if len(d.scores)
                                            else 0.0 for d in validation)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, default=Path("configs/t3_code_freeze.yaml"))
    parser.add_argument("--run-dir", type=Path, default=Path("results/t3b_mbpp_validation"))
    parser.add_argument("--extraction-v3", action="store_true", help="Cut archived drafts before calibration")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.out is None:
        filename = "validation_masks_v3.json" if args.extraction_v3 else "validation_masks.json"
        args.out = Path("results/t3_code_freeze") / filename
    result = build(args.freeze, args.run_dir, extraction_v3=args.extraction_v3)
    content = json.dumps(result, indent=2, allow_nan=False) + "\n"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.out.exists():
        if args.out.read_text() != content:
            raise ValueError("The saved validation calibration differs from replay")
    else:
        with args.out.open("x") as out:
            out.write(content)
    print(content, end="")


if __name__ == "__main__":
    main()
