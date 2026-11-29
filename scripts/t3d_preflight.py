"""Prepare and replay T3-D statement masks on the archived MBPP validation cohort."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import fmean

import numpy as np
import yaml
from t3c import checked_shards, fingerprint, make_mask, read
from t3_freeze_code import sha
from t3_grade_control import save

from guide.align import transfer_scores
from guide.code_data import load_code_problems
from guide.code_draft import cut_cached_draft
from guide.code_prompt import EXTRACTION_VERSION, code_prompt
from guide.code_statement_mask import select_statements, statement_units
from guide.mask import fixed_count
from guide.refine import tokenize_draft


def build(config_path, *, include_drafts=False):
    from transformers import AutoTokenizer

    config = yaml.safe_load(config_path.read_text())
    if (config["data"] != {"dataset": "mbpp", "split": "validation", "limit": 90}
            or config["final"] or config["tune_on"] != "mbpp-validation"):
        raise ValueError("T3-D preflight is limited to the archived MBPP validation split")
    freeze_path = Path(config["source_freeze"])
    receipt_path = Path(config["calibration_receipt"])
    directory = Path(config["source_run"])
    freeze = yaml.safe_load(freeze_path.read_text())
    receipt = read(receipt_path)
    if (freeze["draft"]["extraction"] != EXTRACTION_VERSION or receipt["extraction"] != EXTRACTION_VERSION
            or receipt["freeze_config_sha256"] != sha(freeze_path)
            or receipt["target"] != config["target_share"]
            or receipt["validation_launch_sha256"] != sha(directory / "launch.json")):
        raise ValueError("T3-D inputs differ from the extraction-v3 calibration")
    drafts, baseline = checked_shards(directory, receipt["validation_shards_sha256"])
    ids = read(directory / "launch.json")["ids"]
    problems = {p.id: p for p in load_code_problems("mbpp", "validation")}
    if (len(ids) != config["data"]["limit"] or len(set(ids)) != len(ids)
            or set(ids) != drafts.keys() or drafts.keys() != problems.keys() or baseline.keys() != drafts.keys()):
        raise ValueError("Unexpected frozen MBPP validation cohort")
    phi = AutoTokenizer.from_pretrained(freeze["draft"]["model"], revision=freeze["draft"]["revision"],
                                        local_files_only=True)
    refine = freeze["refine"]
    llada = AutoTokenizer.from_pretrained(refine["model"], revision=refine["revision"],
                                           local_files_only=True, trust_remote_code=True)

    rows, masks, route_counts = [], [], Counter()
    for ident in ids:
        row = cut_cached_draft(drafts[ident], phi)
        problem = problems[ident]
        if row["prompt"] != code_prompt(problem):
            raise ValueError(f"Prompt differs for {ident}")
        text = row["draft"]
        _, _, spans = tokenize_draft(llada, row["prompt"], text)
        scores = transfer_scores(row["token_spans"], row["entropy_norm"], spans)
        if not np.isfinite(scores).all() or len(row["token_spans"]) != len(row["entropy_norm"]):
            raise ValueError(f"Invalid cached entropy for {ident}")
        units, route = statement_units(problem, text, spans)
        route_counts[route] += 1
        result = {"id": ident, "route": route, "tokens": len(spans),
                  "eligible": sum(map(len, units)), "units": units, "targets": {}}
        distinct = set()
        for target in config["targets"]:
            arm = {"seed": config["seed"], "mask": receipt["policies"][target]["mask"]}
            _, _, counts, seed = make_mask(llada, row, arm)
            wanted = counts["hidden"]
            selected = np.flatnonzero(select_statements(units, scores, wanted)).tolist()
            # TopK at the realized count, with no SpecRef widening.
            control = np.flatnonzero(fixed_count(scores, len(selected), "topk", np.random.default_rng(seed))).tolist()
            if len(control) != len(selected) or len(selected) > wanted:
                raise ValueError(f"Invalid matched counts for {ident}")
            result["targets"][target] = {"target": wanted, "actual": len(selected), "gap": wanted - len(selected),
                                          "statement": selected, "entropy": control}
            distinct.update(tuple(mask) for mask in (selected, control) if mask)
        rows.append(row)
        masks.append(result)
        result["distinct_nonempty_masks"] = len(distinct)
        result["planned_forward_passes"] = sum(min(refine["steps"], len(mask)) for mask in distinct)

    summaries = {}
    for target in config["targets"]:
        data = [row["targets"][target] for row in masks]
        summaries[target] = {
            "mean_target_share": fmean(x["target"] / (row["tokens"] or 1) for x, row in zip(data, masks)),
            "mean_actual_share": fmean(x["actual"] / (row["tokens"] or 1) for x, row in zip(data, masks)),
            "mean_gap_tokens": fmean(x["gap"] for x in data),
            "exact_target_drafts": sum(x["gap"] == 0 for x in data),
            "empty_masks": sum(x["actual"] == 0 for x in data),
        }
    passes = sum(row["planned_forward_passes"] for row in masks)
    historical_seconds_per_pass = (sum(row["refine_seconds"] for row in baseline.values())
                                   / sum(row["forward_passes"] for row in baseline.values()))
    sources = (config_path, freeze_path, receipt_path, Path("scripts/t3d_preflight.py"),
               Path("src/guide/code_statement_mask.py"), Path("src/guide/code_prompt.py"),
               Path("src/guide/code_draft.py"), Path("src/guide/mask.py"), Path("src/guide/align.py"))
    plan = {
        "config": config, "sources_sha256": {str(path): sha(path) for path in sources},
        "drafts_sha256": fingerprint(rows), "routes": dict(route_counts), "summaries": summaries,
        "estimated_validation_l40s_decode_seconds": passes * historical_seconds_per_pass,
        "distinct_nonempty_masks": sum(row["distinct_nonempty_masks"] for row in masks),
        "planned_forward_passes": passes, "per_problem": masks,
    }
    return (plan, rows, freeze) if include_drafts else plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/t3d_validation.yaml"))
    parser.add_argument("--out", type=Path, default=Path("results/t3d_validation/mask_plan.json"))
    args = parser.parse_args()
    result = build(args.config)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    save(args.out, result)
    print(json.dumps({key: result[key] for key in ("routes", "summaries", "distinct_nonempty_masks",
                                                  "estimated_validation_l40s_decode_seconds")}, indent=2))


if __name__ == "__main__":
    main()
