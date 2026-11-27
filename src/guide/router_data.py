"""Prepare aligned Phi-2 features and protocol-qualified router training labels."""

from __future__ import annotations

import hashlib
from collections.abc import Set
from functools import lru_cache
from math import isfinite
from statistics import fmean

import numpy as np

from . import answers, checker
from .data import problem_ids
from .finding import blind_draft, line_id


def line_features(row: dict) -> list[dict]:
    """Aggregate stored Phi-2 token features without using outcomes or gold."""
    draft = blind_draft(row)
    text = row["draft"]
    spans = row["token_spans"]
    entropy, logprob, gap = (row[name] for name in ("entropy_norm", "logprob", "top2_gap"))
    n = len(row["token_ids"])
    if len(spans) != n or any(len(values) != n for values in (entropy, logprob, gap)):
        raise ValueError(f"Misaligned token features for {row['id']}")
    if any(not 0 <= start <= end <= len(text) for start, end in spans):
        raise ValueError(f"Invalid token span for {row['id']}")
    if any(not isfinite(value) for values in (entropy, logprob, gap) for value in values):
        raise ValueError(f"Non-finite token feature for {row['id']}")

    flags = {line_id(i) for i in checker.check(text, row["question"]).flagged_lines}
    lines = draft["lines"]
    features = []
    for i, line in enumerate(lines):
        start, end = line["start"], line["end"]
        positions = [j for j, (a, b) in enumerate(spans) if a < end and b > start]
        if not positions:
            continue
        features.append({
            "id": draft["id"],
            "draft_sha256": draft["draft_sha256"],
            "line_id": line["line_id"],
            "line_index": i,
            "tokens": len(positions),
            "numeric_tokens": sum(
                any(char.isdecimal() for char in text[max(spans[j][0], start):min(spans[j][1], end)])
                for j in positions
            ),
            "relative_position": i / max(1, len(lines) - 1),
            "entropy_mean": fmean(entropy[j] for j in positions),
            "entropy_max": max(entropy[j] for j in positions),
            "logprob_min": min(logprob[j] for j in positions),
            "top2_gap_min": min(gap[j] for j in positions),
            "checker_flag": line["line_id"] in flags,
        })
    return features


def hidden_for_features(row: dict, features: list[dict], hidden: np.ndarray) -> np.ndarray:
    """Join cached hidden states to line feature rows by the original draft index."""
    spans = row["line_spans"]
    if hidden.ndim != 2 or hidden.shape[0] != len(spans) or not hidden.shape[1]:
        raise ValueError(f"Hidden-state line count or shape disagrees for {row['id']}")
    if not np.issubdtype(hidden.dtype, np.floating) or not np.isfinite(hidden).all():
        raise ValueError(f"Invalid hidden-state values for {row['id']}")
    prefix, _ = answers.trim_for_scoring(row["draft"])
    indices = []
    for feature in features:
        i = feature["line_index"]
        if not 0 <= i < len(spans) or feature["line_id"] != line_id(i) or spans[i][1] > len(prefix):
            raise ValueError(f"Hidden-state line identity or display boundary disagrees for {row['id']}")
        indices.append(i)
    return hidden[np.asarray(indices, dtype=np.intp)]


REVIEW_VERDICTS = {"arithmetic_error", "not_an_error", "unsure"}


def arithmetic_candidates(row: dict) -> list[dict]:
    """Checker-flagged lines in the scoring prefix, with each wrong equation's stated and computed values."""
    text, _ = answers.trim_for_scoring(row["draft"])
    report = checker.check(text, row["question"])
    flagged = set(report.flagged_lines)
    return [
        {
            "line_id": line_id(line.index),
            "text": line.text,
            "equations": [{"text": eq.text, "stated": str(eq.stated), "computed": str(eq.computed)}
                          for eq in line.equations if eq.ok is False],
            "dependent": bool(line.dependent_values),
        }
        for line in report.lines if line.index in flagged
    ]


def arithmetic_review_records(drafts: list[dict], reviews: list[dict], *, reviewer: str) -> list[dict]:
    """Turn one reviewer's verdicts on every non-dependent checker flag into human-verified positives."""
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("Arithmetic reviews require a named reviewer")
    hashes = {row["id"]: hashlib.sha256(row["draft"].encode("utf-8")).hexdigest() for row in drafts}
    candidates = {
        (row["id"], candidate["line_id"]): candidate
        for row in drafts for candidate in arithmetic_candidates(row) if not candidate["dependent"]
    }
    seen, records = set(), []
    for review in reviews:
        key = (review["id"], review["line_id"])
        if hashes.get(review["id"]) != review["draft_sha256"]:
            raise ValueError(f"Review does not match the exact training draft for {key}")
        if key not in candidates or key in seen:
            raise ValueError(f"Review {key} is not a single review of a listed candidate")
        if review.get("verdict") not in REVIEW_VERDICTS:
            raise ValueError(f"Review {key} needs a verdict in {sorted(REVIEW_VERDICTS)}")
        if not isinstance(review.get("rationale"), str) or not review["rationale"].strip():
            raise ValueError(f"Review {key} needs a rationale")
        seen.add(key)
        if review["verdict"] == "arithmetic_error":
            records.append({
                "id": review["id"], "draft_sha256": review["draft_sha256"], "line_id": review["line_id"],
                "error_type": "arithmetic", "verification": "human_verified", "reviewer": reviewer.strip(),
                "rationale": review["rationale"].strip(), "equations": candidates[key]["equations"],
            })
    if seen != candidates.keys():
        raise ValueError("Review every candidate before ingesting; missing rows would bias the labels")
    return records


@lru_cache(maxsize=1)
def _train_ids() -> frozenset[str]:
    return frozenset(problem_ids("train"))


def qualified_training_labels(row: dict, verified_positive_lines: Set[str]) -> dict[str, tuple[int, float]]:
    """Return label and loss weight on train only.

    The caller provides checker flags verified as arithmetic errors for this draft.
    Checker passes in v3-wrong drafts and dependency signatures stay unlabeled.
    """
    if row["id"] not in _train_ids():
        raise ValueError("Router training labels may only come from the frozen GSM8K train split")
    text, _ = answers.trim_for_scoring(row["draft"])
    report = checker.check(text, row["question"])
    flags = {line_id(i) for i in report.flagged_lines}
    if not verified_positive_lines <= flags:
        raise ValueError("A verified checker positive must use a flagged line ID in this draft")
    extracted, _ = answers.extract_with_method(row["draft"])
    correct = extracted is not None and extracted == answers.normalize_number(row["gold"])
    labels = {}
    for line in report.lines:
        if line.dependent_values:
            continue
        lid = line_id(line.index)
        if lid in verified_positive_lines:
            labels[lid] = (1, 1.0)
        elif correct and line.equations and all(eq.ok is True for eq in line.equations):
            labels[lid] = (0, 1.0)
        elif correct and line.status == "no_equation" and "=" not in line.text:
            labels[lid] = (0, 0.5)
    return labels


def judge_training_labels(row: dict, prediction: dict, verified_positive_lines: Set[str]) -> dict[str, tuple[int, float]]:
    """Train-only labels from the frozen judge (decisions.md, 2026-11-27, judge labels for router training).

    The judge's first wrong line is positive and the lines before it are full-weight negatives. Later lines
    stay unlabeled. A correct-answer draft the judge calls clean gets the protocol negatives. Drafts where
    the judge and the final-answer score disagree, and unlocalizable drafts, keep only human-verified positives.
    """
    if row["id"] not in _train_ids():
        raise ValueError("Router training labels may only come from the frozen GSM8K train split")
    extracted, _ = answers.extract_with_method(row["draft"])
    correct = extracted is not None and extracted == answers.normalize_number(row["gold"])
    status = prediction["status"]
    verified = {lid: (1, 1.0) for lid in verified_positive_lines}
    if status == "no_error" and correct:
        return qualified_training_labels(row, verified_positive_lines)
    if status != "localized" or correct:
        return verified
    first = prediction["first_wrong_line_id"]
    order = [line["line_id"] for line in line_features(row)]
    if first not in order:
        raise ValueError(f"Judge line {first} has no aligned Phi-2 features in {row['id']}")
    labels = {lid: (0, 1.0) for lid in order[:order.index(first)]}
    labels[first] = (1, 1.0)
    return {**labels, **verified}
