"""Frozen GSM8K draft audit and first-error annotation records."""

from __future__ import annotations

import hashlib
from collections import Counter

from . import answers, checker

ERROR_TYPES = {"arithmetic", "wrong_operation", "misread_question", "other"}
LABEL_STATUSES = {"localized", "no_error", "unlocalizable", "extraction_only"}


def _line_id(index: int) -> str:
    return f"L{index + 1:03d}"


def _text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def blind_draft(row: dict) -> dict:
    """Return only the question and numbered, verbatim draft spans before any scorer stop."""
    text = row["draft"]
    lines = checker.split_lines(text)
    spans = row["line_spans"]
    if len(lines) != len(spans) or any(
        not 0 <= start < end <= len(text)
        or text[start:end] != line
        or (i and start < spans[i - 1][1])
        for i, (line, (start, end)) in enumerate(zip(lines, spans))
    ):
        raise ValueError(f"Frozen line spans differ from the checker for {row['id']}")
    prefix, _ = answers.trim_for_scoring(text)
    return {
        "id": row["id"],
        "draft_sha256": _text_hash(text),
        "question": row["question"],
        "lines": [
            {"line_id": _line_id(i), "start": start, "end": min(end, len(prefix)),
             "text": text[start:min(end, len(prefix))]}
            for i, (start, end) in enumerate(spans) if start < len(prefix)
        ],
    }


def audit_draft(row: dict) -> dict:
    """Recompute v3 correctness and independently census the current checker."""
    text = row["draft"]
    question = row["question"]
    prefix, marker = answers.trim_for_scoring(text)
    extracted, method = answers.extract_with_method(text)
    report = checker.check(text, question)
    prefix_report = checker.check(prefix, question) if marker else report
    status = Counter(line.status for line in report.lines)
    eq_ok = Counter(eq.ok for line in report.lines for eq in line.equations)
    return {
        "id": row["id"],
        "draft_sha256": _text_hash(text),
        "draft_correct": extracted is not None and extracted == answers.normalize_number(row["gold"]),
        "extracted_answer": str(extracted) if extracted is not None else None,
        "extract_method": method,
        "score_trim_marker": marker,
        "flagged_line_ids": [_line_id(i) for i in report.flagged_lines],
        "scoring_prefix_flagged_line_ids": [_line_id(i) for i in prefix_report.flagged_lines],
        "dependent_line_ids": [_line_id(i) for i in report.dependent_lines],
        "line_status_counts": dict(sorted(status.items())),
        "equation_counts": {"ok": eq_ok[True], "wrong": eq_ok[False], "unparsed": eq_ok[None]},
        "wrong_equations": [
            {"line_id": _line_id(line.index), "text": eq.text,
             "stated": str(eq.stated), "computed": str(eq.computed)}
            for line in report.lines for eq in line.equations if eq.ok is False
        ],
    }


def verify_reading(audit: dict, reading: dict) -> None:
    """Cross-check the new score and raw text against the committed v3 reading."""
    fields = {
        "id": audit["id"],
        "scorer_version": answers.SCORER_VERSION,
        "text_sha256": audit["draft_sha256"],
        "extracted_answer": audit["extracted_answer"],
        "extract_method": audit["extract_method"],
        "score_trim_marker": audit["score_trim_marker"],
        "correct": audit["draft_correct"],
    }
    differences = [key for key, value in fields.items() if key not in reading or reading[key] != value]
    if differences:
        raise ValueError(f"Committed v3 reading for {audit['id']} differs in {', '.join(differences)}")


def validate_line_decision(packet: dict, label: dict) -> None:
    """Check a submitted decision against the exact draft shown to its reviewer."""
    if any(label.get(key) != packet[key] for key in ("id", "draft_sha256")):
        raise ValueError("Decision draft identity differs from the packet")
    ordered = {line["line_id"]: i for i, line in enumerate(packet["lines"])}
    status = label["status"]
    line = label["first_wrong_line_id"]
    kind = label["error_type"]
    dependent = label["dependent_line_ids"]
    other = label["other_error_line_ids"]
    rationale = label["rationale"]
    if status not in LABEL_STATUSES or not isinstance(rationale, str) or not rationale.strip():
        raise ValueError("Decision requires a recognized status and a rationale")
    if not isinstance(dependent, list) or not isinstance(other, list):
        raise ValueError("Decision requires lists of downstream line IDs")
    if status != "localized":
        if line is not None or kind is not None or dependent or other:
            raise ValueError("A decision without a localized error requires null line and type, and empty lists")
        return
    if line not in ordered or kind not in ERROR_TYPES:
        raise ValueError("A localized decision requires a packet line ID and recognized error type")
    later = dependent + other
    if any(item not in ordered or ordered[item] <= ordered[line] for item in later):
        raise ValueError("Related line IDs must be in the packet and after the first error")
    if len(set(later)) != len(later):
        raise ValueError("Related line IDs must be distinct")


def judge_request(packet: dict) -> dict:
    """Allowlist the content actually sent to the judge, omitting local join keys."""
    return {
        "question": packet["question"],
        "lines": [{key: line[key] for key in ("line_id", "text")} for line in packet["lines"]],
    }
