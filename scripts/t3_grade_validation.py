"""Verify and grade the one paired SpecRef run on MBPP validation in the local sandbox."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import fmean

import numpy as np

from guide.code_data import CODE_REVISIONS, load_code_problems
from guide.code_execution import SANDBOX_VERSION
from guide.code_pairs import evaluate_code_pairs
from guide.code_prompt import EXTRACTION_VERSION, code_prompt, trim_code_stop
from guide.draft import MODEL_ID as PHI2_ID
from guide.draft import _token_spans
from guide.evaluate import bootstrap_ci
from guide.pipeline import _make_mask
from guide.refine import MODEL_ID, tokenize_draft


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_shards(run_dir, cfg, problems, tokenizer, phi_tokenizer):
    draft_rows, edit_rows = {}, {}
    evidence = []
    for shard in range(cfg["validation"]["shards"]):
        path = run_dir / f"shard_{shard}.json"
        raw = json.loads(path.read_text())
        expect = (shard, cfg["run_name"], cfg["_git_sha"], cfg["assets"]["phi2"], cfg["assets"]["llada"])
        if tuple(raw[k] for k in ("shard", "run_name", "source_sha", "phi2_revision", "llada_revision")) != expect:
            raise ValueError(f"Inconsistent run settings in {path}")
        expected_ids = [p.id for p in problems[shard::cfg["validation"]["shards"]]]
        if any([row["id"] for row in raw[key]] != expected_ids for key in ("drafts", "edits")):
            raise ValueError(f"Shard {shard} does not contain the exact paired IDs")
        evidence.append({"shard": shard, "sha256": digest(path), "seconds": raw["seconds"], "gpu": raw["gpu"]})
        for problem, d, e in zip(problems[shard::cfg["validation"]["shards"]], raw["drafts"], raw["edits"], strict=True):
            if d["prompt"] != code_prompt(problem) or trim_code_stop(d["draft"])[0] != d["draft"]:
                raise ValueError(f"Draft uses an unexpected code prompt or stop boundary on {d['id']}")
            ids = d["token_ids"]
            decoded, spans = _token_spans(phi_tokenizer, ids)
            if decoded != d["draft"] or list(map(list, spans)) != d["token_spans"]:
                raise ValueError(f"Retained Phi-2 IDs and spans do not reproduce the draft on {d['id']}")
            features = [d[key] for key in ("entropy_norm", "logprob", "top2_gap")]
            if any(len(values) != len(ids) or not np.isfinite(values).all() for values in features):
                raise ValueError(f"Invalid token-aligned features on {d['id']}")
            _, _, offsets = tokenize_draft(tokenizer, d["prompt"], d["draft"])
            texts = [d["draft"][a:b] for a, b in offsets]
            _, _, counts = _make_mask(cfg["mask"], d["token_spans"], d["entropy_norm"], offsets, texts, None)
            if e["counts"] != counts or e["forward_passes"] != min(cfg["refine"]["steps"], counts["hidden"]):
                raise ValueError(f"Mask geometry does not replay on {d['id']}")
            draft_rows[d["id"]] = d
            edit_rows[e["id"]] = e
    return draft_rows, edit_rows, evidence


def add_summary(result, drafts, edits):
    rows = result.pop("per_problem")
    before, after = (np.array([r[key]["correct"] for r in rows], dtype=int) for key in ("draft", "edit"))
    samples = {"draft_accuracy": before, "edit_accuracy": after, "delta": after - before,
               "fix_rate": after[before == 0], "break_rate": 1 - after[before == 1]}
    result["ci95"] = {name: bootstrap_ci(a) if len(a) else None for name, a in samples.items()}
    result["extraction_failures"] = {key: sum(r[key]["status"] == "extraction_failed" for r in rows)
                                     for key in ("draft", "edit")}
    result["status_counts"] = {key: dict(Counter(r[key]["status"] for r in rows)) for key in ("draft", "edit")}
    result["mean_mask_share"] = fmean(e["counts"]["hidden"] / (e["counts"]["tokens"] or 1) for e in edits.values())
    result["mean_forward_passes"] = fmean(e["forward_passes"] for e in edits.values())
    result["mean_draft_seconds"] = fmean(d["draft_seconds"] for d in drafts.values())
    result["mean_edit_seconds"] = fmean(e["refine_seconds"] for e in edits.values())
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, default=Path("docs/compute_log.csv"))
    args = parser.parse_args()
    from transformers import AutoTokenizer

    launch_path = args.run_dir / "launch.json"
    launch = json.loads(launch_path.read_text())
    cfg = launch["config"]
    if (cfg["data"]["dataset"], cfg["data"]["split"], cfg["final"], launch["mbpp_revision"]) != (
        "mbpp", "validation", False, CODE_REVISIONS["mbpp"]
    ):
        raise ValueError("Only the pinned MBPP full validation run may be graded here")
    if digest(args.config) != launch["config_sha256"]:
        raise ValueError("Configuration differs from launch")
    problems = sorted(load_code_problems("mbpp", "validation"), key=lambda p: p.id)
    prompts = [{"id": p.id, "prompt": code_prompt(p)} for p in problems]
    if (launch["ids"] != [p.id for p in problems]
            or launch["prompts_sha256"] != hashlib.sha256(json.dumps(prompts).encode()).hexdigest()):
        raise ValueError("Pinned MBPP cohort differs from launch")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=cfg["assets"]["llada"],
                                             local_files_only=True, trust_remote_code=True)
    phi_tokenizer = AutoTokenizer.from_pretrained(PHI2_ID, revision=cfg["assets"]["phi2"], local_files_only=True)
    drafts, edits, shards = read_shards(args.run_dir, cfg, problems, tokenizer, phi_tokenizer)
    result = evaluate_code_pairs(problems, {k: d["draft"] for k, d in drafts.items()},
                                 {k: e["edit"] for k, e in edits.items()})
    per_problem = add_summary(result, drafts, edits)
    with args.ledger.open() as f:
        names = {f"{cfg['run_name']}_{i}" for i in range(cfg["validation"]["shards"])}
        compute = [row for row in csv.DictReader(f) if row["run_name"] in names]
    if len(compute) != len(shards) or {row["run_name"] for row in compute} != names:
        raise ValueError("Missing or duplicate compute rows")
    result.update(run_name=cfg["run_name"], final=False, split="mbpp-validation", score_suite="base",
                  sandbox=SANDBOX_VERSION, extraction_version=EXTRACTION_VERSION, launch_sha256=digest(launch_path),
                  shards=shards, estimated_usd=round(sum(float(row["usd_estimate"]) for row in compute), 4),
                  gpu_hours=round(sum(float(row["gpu_hours"]) for row in compute), 4))
    for name, payload in (("paired_summary.json", result), ("paired_outcomes.json", per_problem)):
        path = args.run_dir / name
        content = json.dumps(payload, allow_nan=False, indent=2) + "\n"
        if path.exists():
            if path.read_text() != content:
                raise ValueError(f"Grading replay differs from {path}")
        else:
            with path.open("x") as f:
                f.write(content)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
