"""Frozen draft cohorts and their checks against main-branch sources.

Train: the 500 drafts of the 500-draft judge router, checked against each request's `draft_sha256`.
Dev and test: the frozen T1 drafts, checked against the `masked_view` text of the saved runs that used them.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .common import (
    DEV100_RUN,
    DEV400_RUNS,
    LABELS,
    PIN_CHECK_N,
    RESULTS,
    SEED,
    SPLIT_SIZES,
    TEST_RUNS,
    rows,
    sha256_text,
)

REQUEST_FILES = ("judge_requests_pilot200.jsonl", "judge_requests_ext300.jsonl")
INPUT_FIELDS = ("id", "question", "draft", "draft_sha256", "token_ids", "stop_reason")


def judge_requests() -> dict[str, dict]:
    out = {}
    for name in REQUEST_FILES:
        for r in rows(LABELS / name):
            out[r["id"]] = r
    return out


def judge_predictions() -> dict[str, dict]:
    """The GPT judge's train predictions, keyed by ID, with the draft hash each was made for."""
    out = {}
    for r in rows(LABELS / "judge_predictions_train500.jsonl"):
        p = r["prediction"] if isinstance(r["prediction"], dict) else json.loads(r["prediction"])
        out[r["id"]] = {"draft_sha256": r["draft_sha256"], "prediction": p}
    return out


def arithmetic_verified(drafts: dict[str, dict]) -> dict[str, set[str]]:
    """Human-verified arithmetic positives on train drafts, kept only for lines the judge request showed and
    only when the draft is the one that was reviewed."""
    shown = {pid: {line["line_id"] for line in r["input"]["lines"]} for pid, r in judge_requests().items()}
    out: dict[str, set[str]] = {}
    for r in rows(LABELS / "arithmetic_verified.jsonl"):
        pid = r["id"]
        if pid in drafts and r["draft_sha256"] == sha256_text(drafts[pid]["draft"]) and r["line_id"] in shown.get(pid, ()):
            out.setdefault(pid, set()).add(r["line_id"])
    return out


def saved_texts(run: str) -> dict[str, str]:
    """Draft texts recovered from a saved run: its masked view with the [[ ]] markers removed."""
    out = {}
    for r in rows(RESULTS / run / "per_problem.jsonl"):
        view = r["masked_view"]
        if view.count("[[") != view.count("]]"):
            raise ValueError(f"Unbalanced masked view for {r['id']} in {run}")
        out[r["id"]] = view.replace("[[", "").replace("]]", "")
    return out


def _merged(runs) -> dict[str, str]:
    out: dict[str, str] = {}
    for run in runs:
        for pid, text in saved_texts(run).items():
            if out.setdefault(pid, text) != text:
                raise ValueError(f"Saved runs disagree on the draft text of {pid}")
    return out


def dev100_ids() -> list[str]:
    return sorted(saved_texts(DEV100_RUN))


def dev400_ids() -> list[str]:
    sets = [set(saved_texts(run)) for run in DEV400_RUNS]
    if any(s != sets[0] for s in sets):
        raise ValueError("The two dev 400 runs cover different drafts")
    ids = sorted(sets[0])
    if set(ids) & set(dev100_ids()):
        raise ValueError("Dev 100 and dev 400 overlap")
    return ids


def saved_test_ids() -> list[str]:
    sets = [set(saved_texts(run)) for run in TEST_RUNS]
    if any(s != sets[0] for s in sets):
        raise ValueError("The two saved test runs cover different drafts")
    return sorted(sets[0])


def pin_check_ids(n: int = PIN_CHECK_N) -> list[str]:
    """The test drafts for the pinned SpecRef check: n drawn with seed 10423 from the sorted test IDs."""
    ids = saved_test_ids()
    return sorted(ids[i] for i in np.random.default_rng(SEED).choice(len(ids), n, replace=False))


def reference(split: str) -> tuple[dict[str, str], str]:
    """(id -> reference, kind). Train references are SHA-256 digests, dev and test references are texts."""
    if split == "train":
        return {pid: r["draft_sha256"] for pid, r in judge_requests().items()}, "sha256"
    if split == "dev":
        return _merged((DEV100_RUN, *DEV400_RUNS)), "text"
    if split == "test":
        return _merged(TEST_RUNS), "text"
    raise ValueError(f"unknown split {split}")


def verify(split: str, drafts: list[dict], ref: dict[str, str] | None = None, kind: str | None = None) -> dict:
    """Check one uploaded cohort: every reference ID present once, every text equal to its reference, and
    consistent token IDs. Raises on any failure, otherwise returns counts for the receipt."""
    if ref is None:
        ref, kind = reference(split)
    ids = [r["id"] for r in drafts]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{split}: duplicate draft IDs")
    if set(ids) != set(ref) or len(ids) != SPLIT_SIZES[split]:
        raise ValueError(f"{split}: {len(ids)} drafts, {len(ref)} references, expected {SPLIT_SIZES[split]}")
    for r in drafts:
        missing = [k for k in INPUT_FIELDS if k not in r]
        if missing:
            raise ValueError(f"{r['id']}: missing {missing}")
        if r["draft_sha256"] != sha256_text(r["draft"]):
            raise ValueError(f"{r['id']}: draft_sha256 does not match the text")
        want = ref[r["id"]]
        if (r["draft_sha256"] if kind == "sha256" else r["draft"]) != want:
            raise ValueError(f"{r['id']}: text differs from the frozen reference")
        ids_ = r["token_ids"]
        if not isinstance(ids_, list) or any(type(t) is not int for t in ids_) or (not ids_ and r["draft"]):
            raise ValueError(f"{r['id']}: token IDs missing or malformed")
    return {"split": split, "drafts": len(drafts), "reference": kind,
            "empty_drafts": sum(r["draft"] == "" for r in drafts)}


def load_inputs(path: Path, split: str) -> list[dict]:
    drafts = sorted(rows(path), key=lambda r: r["id"])
    verify(split, drafts)
    return drafts
