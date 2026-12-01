"""Constants, paths and small helpers shared by the T5 draft-gates code."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
LABELS = ROOT / "data/labels/rq6_train"
LEDGER = ROOT / "docs/compute_log_t5_gates_modal.csv"

SEED = 10423
PHI2_REVISION = "810d367871c1d460086d9f82db8696f2e0a0fcd0"
LLADA_REVISION = "08b83a6feb34df1a6011b80c3c00c7563e963b07"
CACHE_TAG = "t5g"
DRAFT_OPTIONS = {"prompt": "current", "quant_4bit": True, "max_new_tokens": 384}

# Draft inputs on the Modal volume, one row per draft: id, question, draft, draft_sha256, token_ids, stop_reason.
INPUT_FILES = {"train": "train500_drafts.jsonl", "dev": "dev500_drafts.jsonl", "test": "test1319_drafts.jsonl"}
SPLIT_SIZES = {"train": 500, "dev": 500, "test": 1319}

# Saved upstream runs whose drafts define the dev and test cohorts.
DEV100_RUN = "decomp_specref_dev"
DEV400_RUNS = ("t2_confirm400_fixed_only_dev", "t2_confirm400_count_entropy_dev")
TEST_RUNS = ("specref_topk_s64_test", "specref_topk_s8_test")
PIN_CHECK_N = 100  # test drafts rerun with the pinned LLaDA revision and compared with the saved test run

GATES = ("logreg", "trees", "gru", "transformer")
LINE_ROUTERS = ("router", "gru_line", "transformer_line")  # line plus tail arms
PRIMARY_GATE = "gru"
LINE_FIRE_RATE = 0.25
FEATURE_SECONDS = 60  # line features slower than this (a hung checker) leave a draft unscored


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump_json(path: Path, payload) -> None:
    """Write JSON through a temporary file so an interrupted write never leaves a partial file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".partial")
    tmp.write_text(json.dumps(payload, indent=2, allow_nan=False, default=_plain) + "\n")
    os.replace(tmp, path)


def _plain(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (set, tuple)):
        return list(value)
    raise TypeError(f"Not JSON serializable: {type(value).__name__}")


def folds_of(ids) -> list[list[str]]:
    """One fixed split of the train IDs into 5 folds, shared by every model."""
    order = sorted(ids)
    perm = np.random.default_rng(SEED).permutation(len(order))
    return [sorted(order[j] for j in perm[k::5]) for k in range(5)]
