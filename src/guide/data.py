"""Datasets and fixed splits (see docs/protocol.md).

GSM8K: 7,473 train / 1,319 test. 500 train problems are held out as `dev`
using a fixed permutation (seed 10423), stored in data/splits/ and committed.
Never tune anything on `test`.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SPLITS = ROOT / "data" / "splits"
GSM8K_TRAIN_SIZE = 7473
DEV_SIZE = 500
SPLIT_SEED = 10423

HF_IDS = {
    "gsm8k": ("openai/gsm8k", "main"),
    "humaneval": ("openai/openai_humaneval", None),
    "mbpp": ("google-research-datasets/mbpp", "full"),
    "math500": ("HuggingFaceH4/MATH-500", None),
}


def make_gsm8k_splits() -> dict[str, list[int]]:
    perm = np.random.default_rng(SPLIT_SEED).permutation(GSM8K_TRAIN_SIZE)
    return {"dev": sorted(perm[:DEV_SIZE].tolist()), "train": sorted(perm[DEV_SIZE:].tolist())}


def load_split_ids() -> dict[str, list[int]]:
    path = SPLITS / "gsm8k_splits.json"
    return json.loads(path.read_text())


GSM8K_TEST_SIZE = 1319


def subset_indices(split: str, limit: int | None = None, subset_seed: int = 0) -> list[int]:
    """Dataset indices for a split, or a fixed random subset of them. No download needed, so the
    draft and refine stages (and CPU scripts) all select exactly the same problems."""
    ids = list(range(GSM8K_TEST_SIZE)) if split == "test" else load_split_ids()[split]
    if limit is not None and limit < len(ids):
        ids = sorted(np.random.default_rng(subset_seed).choice(ids, size=limit, replace=False).tolist())
    return ids


def problem_ids(split: str, limit: int | None = None, subset_seed: int = 0, dataset: str = "gsm8k") -> list[str]:
    return [f"{dataset}-{split}-{i}" for i in subset_indices(split, limit, subset_seed)]


def load_gsm8k(split: str, limit: int | None = None, subset_seed: int = 0) -> list[dict]:
    """split in {'train', 'dev', 'test'}. Returns dicts with id, question, answer."""
    from datasets import load_dataset  # imported lazily so CPU tests don't need it

    name, cfg = HF_IDS["gsm8k"]
    ds = load_dataset(name, cfg, split="test" if split == "test" else "train")
    if split == "test":
        assert len(ds) == GSM8K_TEST_SIZE
    return [{"id": f"gsm8k-{split}-{i}", "index": i, "question": ds[i]["question"], "answer": ds[i]["answer"]}
            for i in subset_indices(split, limit, subset_seed)]


if __name__ == "__main__":
    SPLITS.mkdir(parents=True, exist_ok=True)
    (SPLITS / "gsm8k_splits.json").write_text(json.dumps(make_gsm8k_splits()))
    print("wrote", SPLITS / "gsm8k_splits.json")
