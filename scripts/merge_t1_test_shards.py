"""Merge the eight unscored T1 test shards and record their verified handoff.

Pass --launch-worktree with the detached launch worktree after downloading the
completed shard caches under cache/. Pass --roundtrip with a fresh download of
the canonical volume directory to finalize volume verification.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from merge_t1_shards import ROOT, digest, merge_parts, read_part
from t1_dev_audit import validate_cached_alignment, validate_hidden_features, write_json

from guide.config import load_config
from guide.data import problem_ids
from guide.draft import save_hidden
from guide.pipeline import _draft_settings, cache_dir

CACHE = ROOT / "cache/gsm8k_test_t1_frozen_v2_cap384"
MANIFEST = ROOT / "results/t1_test_draft/manifest.json"
FILES = {"drafts.jsonl", "line_hidden.npz", "draft_settings.json"}
SCORE_FIELDS = {"draft_correct", "scorer_version", "extract_method", "extracted_answer"}


def cache_hashes(path):
    if {p.name for p in path.iterdir()} != FILES:
        raise ValueError(f"Unexpected cache files in {path}")
    return {name: digest(path / name) for name in sorted(FILES)}


def merge(launch):
    from transformers import AutoTokenizer

    sha = subprocess.check_output(["git", "-C", str(launch), "rev-parse", "HEAD"], text=True).strip()
    if not sha.startswith("2277082"):
        raise ValueError("Unexpected generation source commit")
    expected = problem_ids("test")
    if len(expected) != 1319 or len(set(expected)) != len(expected):
        raise ValueError("Unexpected test split size or duplicate IDs")
    settings = _draft_settings(load_config(ROOT / "configs/t1_test_shard0.yaml"))
    revision = "810d367871c1d460086d9f82db8696f2e0a0fcd0"
    with (launch / "docs/compute_log.csv").open() as file:
        compute = list(csv.DictReader(file))
    parts, sources = [], []
    for index in range(8):
        config = f"configs/t1_test_shard{index}.yaml"
        config_hash = digest(ROOT / config)
        if digest(launch / config) != config_hash:
            raise ValueError(f"Launch configuration changed: {config}")
        cfg = load_config(ROOT / config)
        name = cfg["run_name"]
        path = cache_dir(cfg)
        if (cfg["stage"], cfg["data"]["split"], cfg["score_drafts"], cfg["final"],
            cfg["assets"]["revision"], cfg["assets"]["model"]) != (
                "draft", "test", False, False, revision, settings["model"]):
            raise ValueError(f"Unexpected generation configuration: {config}")
        if cfg["data"]["ids"] != expected[index::8]:
            raise ValueError(f"Unexpected shard partition: {config}")
        log = (launch / f"shard{index}.log").read_text()
        app_ids = set(re.findall(r"ap-[A-Za-z0-9]+", log))
        if len(app_ids) != 1 or f"done: /vol/{path.as_posix()} " not in log:
            raise ValueError(f"Missing completion or app ID: {name}")
        app_id = app_ids.pop()
        runtime = json.loads((launch / f"shard{index}.runtime.json").read_text())
        if (runtime["app_id"], runtime["hf_hub_offline"], runtime["hf_datasets_offline"],
            runtime["cached_main_revision"], runtime["prepared_revision"],
            runtime["prepared_model"], runtime["hidden_size"]) != (
                app_id, "1", "1", revision, revision, settings["model"], 2560):
            raise ValueError(f"Unexpected model snapshot in running container: {name}")
        for remote, sha256 in runtime["mounted_source_sha256"].items():
            local = remote.removeprefix("/root/").replace("guide_src/", "src/")
            if digest(launch / local) != sha256:
                raise ValueError(f"Mounted source differs from launch worktree: {local}")
        records = [r for r in compute if r["run_name"] == name]
        if len(records) != 1 or records[0]["config"] != config:
            raise ValueError(f"Missing or ambiguous compute record: {name}")
        rows, hidden = read_part(ROOT / path, settings)
        if {row["id"] for row in rows} != set(cfg["data"]["ids"]):
            raise ValueError(f"Unexpected cached shard membership: {name}")
        parts.append((rows, hidden))
        sources.append(dict(run_name=name, modal_app_id=app_id, config=config, runtime=runtime,
                            config_sha256=config_hash, volume_source=f"guide-data:/{path.as_posix()}",
                            rows=len(rows), file_sha256=cache_hashes(ROOT / path), compute=records[0]))

    rows, hidden = merge_parts(parts, expected)
    tokenizer = AutoTokenizer.from_pretrained(settings["model"], revision=revision, local_files_only=True)
    features = ("entropy_norm", "logprob", "top2_gap")
    for row in rows:
        vectors = hidden[row["id"]]
        if SCORE_FIELDS.intersection(row):
            raise ValueError("A draft row contains score fields")
        validate_cached_alignment(row, vectors, tokenizer)
        validate_hidden_features(vectors, len(row["line_spans"]), 2560)
        token_count = len(row["token_ids"])
        if vectors.dtype != np.float16 or token_count > settings["max_new_tokens"]:
            raise ValueError("Unexpected cached hidden-state dtype or token count")
        for key in features:
            values = np.asarray(row[key])
            if values.shape != (token_count,) or not np.isfinite(values).all():
                raise ValueError("Unexpected token feature dimensions or nonfinite values")

    if CACHE.exists():
        raise FileExistsError(CACHE)
    with tempfile.TemporaryDirectory(prefix="t1-test-merge-", dir=CACHE.parent) as tmp:
        staging = Path(tmp) / CACHE.name
        staging.mkdir()
        (staging / "drafts.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
        save_hidden(staging / "line_hidden.npz", hidden)
        write_json(staging / "draft_settings.json", settings)
        saved_rows, saved_vectors = read_part(staging, settings)
        if saved_rows != rows or saved_vectors.keys() != hidden.keys() or any(
            not np.array_equal(saved_vectors[key], vectors) for key, vectors in hidden.items()
        ):
            raise ValueError("Canonical cache changed during serialization")
        hashes = cache_hashes(staging)
        staging.rename(CACHE)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    write_json(MANIFEST, dict(
        split="test", stage="draft", final=False, score_drafts=False, generation_git_sha=sha,
        model_revision=revision, settings=settings, sources=sources, n=len(rows),
        verification=dict(expected_unique_ids=len(expected), token_features=list(features),
                          token_alignment=True, finite=True, line_hidden_size=2560,
                          line_hidden_dtype="float16", score_fields_present=False),
        canonical_cache=str(CACHE.relative_to(ROOT)),
        modal_destination=f"guide-data:/{CACHE.relative_to(ROOT)}", file_sha256=hashes,
    ))
    print(f"Verified and merged {len(rows)} unscored drafts.")


def verify_roundtrip(path):
    manifest = json.loads(MANIFEST.read_text())
    expected = manifest["file_sha256"]
    roundtrip = cache_hashes(path)
    if cache_hashes(CACHE) != expected or roundtrip != expected:
        raise ValueError("Roundtrip or local canonical cache hashes differ from the manifest")
    manifest["volume_roundtrip_sha256"] = roundtrip
    write_json(MANIFEST, manifest)
    print(f"Verified {len(roundtrip)} roundtrip file hashes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--launch-worktree", type=Path)
    action.add_argument("--roundtrip", type=Path)
    args = parser.parse_args()
    if args.roundtrip:
        verify_roundtrip(args.roundtrip)
    else:
        merge(args.launch_worktree)
