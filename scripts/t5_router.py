"""Fit the T5 line router on a provenance-checked train cache, or score frozen dev lines.

Train requires the complete configured train cohort and a generation receipt
with model_revision, ids_sha256, drafts_sha256 and, for hidden variants,
hidden_sha256. The separately reviewed arithmetic JSONL must supply id,
draft_sha256, line_id, rationale, reviewer, verification="human_verified" and
error_type="arithmetic" for each accepted train positive.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from contextlib import nullcontext
from pathlib import Path

import numpy as np
from t5_prepare import T1, read_rows, sha256

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide.config import load_config  # noqa: E402
from guide.pipeline import ids_sha256, run_ids  # noqa: E402
from guide.router import LineRouter, cross_validate_l2, fit_router, predict_router  # noqa: E402
from guide.router_data import judge_training_labels  # noqa: E402

T1_MERGE = ROOT / "results/t1_dev_draft_v2/merge_manifest.json"
T1_RUNTIME = ROOT / "results/t1_test_draft/manifest.json"
VARIANTS = ("entropy", "tokens", "tokens_checker", "hidden", "hidden_checker")
ENTROPY_FEATURES = ("entropy_mean", "entropy_max")


def verified_lines(label_file, drafts, allow_unreviewed=False):
    text_hashes = {row["id"]: hashlib.sha256(row["draft"].encode()).hexdigest() for row in drafts}
    accepted = defaultdict(set)
    allowed = {"human_verified"} | ({"unreviewed_checker_flag"} if allow_unreviewed else set())
    for row in read_rows(label_file):
        pid, lid = row["id"], row["line_id"]
        if pid not in text_hashes or row["draft_sha256"] != text_hashes[pid]:
            raise ValueError(f"Arithmetic review does not match the exact training draft for {pid}")
        if row["verification"] not in allowed or row["error_type"] != "arithmetic" or not all(
            isinstance(row.get(field), str) and row[field].strip() for field in ("reviewer", "rationale")
        ):
            raise ValueError(f"Arithmetic review requires a named verifier and rationale for {pid}, {lid}")
        if lid in accepted[pid]:
            raise ValueError(f"Duplicate arithmetic review for {pid}, {lid}")
        accepted[pid].add(lid)
    return accepted


def judge_predictions(directory, drafts):
    """Frozen-judge train predictions, one per draft, bound to the exact draft text and prompt."""
    frozen = {"prompt_sha256": sha256(ROOT / "data/labels/rq6/judge_prompt.txt"),
              "schema_sha256": sha256(ROOT / "data/labels/rq6/judge_output.schema.json"),
              "model_requested": "gpt-6.1-terra", "reasoning_effort": "medium"}
    found, blob = {}, b""
    for row in sorted(drafts, key=lambda r: r["id"]):
        path = directory / f"{row['id']}.json"
        if not path.exists():
            raise ValueError(f"Missing judge prediction for train draft {row['id']}")
        raw = path.read_bytes()
        record = json.loads(raw)
        if (record["draft_sha256"] != hashlib.sha256(row["draft"].encode()).hexdigest()
                or any(record[key] != value for key, value in frozen.items())):
            raise ValueError(f"Judge prediction does not match the frozen judge and draft for {row['id']}")
        found[row["id"]] = record["prediction"]
        blob += raw
    return found, hashlib.sha256(blob).hexdigest()


def train(args):
    config = load_config(args.config)
    if config["stage"] != "draft" or config["data"]["split"] != "train":
        raise ValueError("Select a train-only draft configuration")
    drafts = read_rows(args.drafts)
    ids = {row["id"] for row in drafts}
    if len(ids) != len(drafts) or ids != set(run_ids(config)):
        raise ValueError("Training cache does not exactly match the selected train cohort")

    receipt = json.loads(args.generation_receipt.read_text())
    settings = json.loads(args.drafts.with_name("draft_settings.json").read_text())
    merge = json.loads(T1_MERGE.read_text())
    runtime = json.loads(T1_RUNTIME.read_text())
    drafts_sha = sha256(args.drafts)
    hidden_sha = sha256(args.hidden) if args.hidden else None
    if (receipt["model_revision"] != runtime["model_revision"]
            or receipt["ids_sha256"] != ids_sha256(list(ids))
            or receipt["drafts_sha256"] != drafts_sha
            or settings != merge["settings"]
            or (hidden_sha and receipt.get("hidden_sha256") != hidden_sha)):
        raise ValueError("Train generation receipt or draft settings differ from frozen settings or input bytes")

    verified = verified_lines(args.arithmetic_labels, drafts, args.allow_unreviewed)
    statuses = {row["verification"] for row in read_rows(args.arithmetic_labels)}
    label_status = "human_verified" if statuses == {"human_verified"} else "provisional_unreviewed_checker_flags"
    options = {"include_checker": args.variant.endswith("_checker"), "pca_components": args.pca_components,
               **({"token_features": ENTROPY_FEATURES} if args.variant == "entropy" else {})}
    judge_sha = None
    if args.judge_dir:
        judged, judge_sha = judge_predictions(args.judge_dir, drafts)
        options["labels_for"] = lambda row: judge_training_labels(row, judged[row["id"]], verified.get(row["id"], set()))
        label_status = f"judge_train_labels+{label_status}"
    with np.load(args.hidden, allow_pickle=False) if args.hidden else nullcontext() as archive:
        if archive is not None and (len(archive.files) != len(ids) or set(archive.files) != ids):
            raise ValueError("Train hidden-state IDs differ from the configured cohort")
        hidden = {pid: archive[pid] for pid in archive.files} if archive is not None else None
        cv = None
        l2 = args.l2
        if args.l2_grid:
            cv = cross_validate_l2(drafts, verified, args.l2_grid, hidden=hidden, **options)
            l2 = cv["best_l2"]
        model, stats = fit_router(drafts, verified, l2=l2, hidden=hidden, **options)
    metadata = {
        "format_version": 1,
        "fit_split": "train",
        "variant": args.variant,
        "feature_names": model.feature_names,
        "label_status": label_status,
        "l2": l2,
        "l2_cross_validation": None if cv is None else {k: v for k, v in cv.items() if k != "fold_ids"},
        "pca_components_requested": args.pca_components if args.hidden else None,
        "train_ids_sha256": receipt["ids_sha256"],
        "train_drafts_sha256": drafts_sha,
        "train_hidden_sha256": hidden_sha,
        "train_generation_receipt_sha256": sha256(args.generation_receipt),
        "arithmetic_labels_sha256": sha256(args.arithmetic_labels),
        "judge_labels_sha256": judge_sha,
        "config_sha256": sha256(args.config),
        "model_revision": receipt["model_revision"],
        "fit_stats": stats,
    }
    with args.out.open("xb") as stream:
        np.savez_compressed(
            stream, metadata=json.dumps(metadata), hidden_mean=model.hidden_mean,
            hidden_components=model.hidden_components, mean=model.mean, scale=model.scale,
            weights=model.weights, intercept=model.intercept,
        )
    print(json.dumps(metadata, indent=2))


def predict_dev(args):
    manifest = json.loads((T1 / "manifest.json").read_text())
    if sha256(args.drafts) != manifest["source_cache_sha256"]:
        raise ValueError("Dev prediction requires the frozen T1 dev drafts")
    with np.load(args.model, allow_pickle=False) as saved:
        metadata = json.loads(str(saved["metadata"]))
        if metadata["format_version"] != 1 or metadata["fit_split"] != "train":
            raise ValueError("Model artifact does not record train-only fitting")
        model = LineRouter(
            tuple(metadata["feature_names"]), saved["hidden_mean"], saved["hidden_components"],
            saved["mean"], saved["scale"], saved["weights"], float(saved["intercept"]),
        )

    has_hidden = bool(model.hidden_components.size)
    if has_hidden:
        expected = json.loads(T1_MERGE.read_text())["hidden_sha256"]
        if not args.hidden or sha256(args.hidden) != expected:
            raise ValueError("This variant needs the frozen T1 dev hidden-state archive")
    model_hash = sha256(args.model)
    drafts = read_rows(args.drafts)
    results = []
    with np.load(args.hidden, allow_pickle=False) if has_hidden else nullcontext() as hidden:
        for row in drafts:
            pid = row["id"]
            results.append({
                "id": pid,
                "draft_sha256": hashlib.sha256(row["draft"].encode()).hexdigest(),
                "router_model_sha256": model_hash,
                "line_predictions": predict_router(model, row, hidden[pid] if hidden is not None else None),
            })
    with args.out.open("x", encoding="utf-8") as stream:
        for result in results:
            stream.write(json.dumps(result, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    fit = commands.add_parser("train")
    fit.add_argument("--config", type=Path, default=ROOT / "configs/draft_gsm8k_train.yaml")
    fit.add_argument("--drafts", type=Path, required=True)
    fit.add_argument("--generation-receipt", type=Path, required=True)
    fit.add_argument("--arithmetic-labels", type=Path, required=True)
    fit.add_argument("--hidden", type=Path)
    fit.add_argument("--variant", choices=VARIANTS, required=True)
    penalty = fit.add_mutually_exclusive_group(required=True)
    penalty.add_argument("--l2", type=float)
    penalty.add_argument("--l2-grid", type=float, nargs="+", help="choose by draft-grouped CV on train only")
    fit.add_argument("--pca-components", type=int, default=128)
    fit.add_argument("--judge-dir", type=Path,
                     help="private per-ID frozen-judge predictions on these train drafts (judge-label variant)")
    fit.add_argument("--allow-unreviewed", action="store_true",
                     help="diagnostic only: accept checker flags not yet verified by a person")
    fit.add_argument("--out", type=Path, required=True)
    predict = commands.add_parser("predict-dev")
    predict.add_argument("--model", type=Path, required=True)
    predict.add_argument("--drafts", type=Path, required=True)
    predict.add_argument("--hidden", type=Path)
    predict.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "train":
        if args.variant.startswith("hidden") != bool(args.hidden):
            parser.error("--hidden is required only for hidden-state variants")
        train(args)
    else:
        predict_dev(args)
