import hashlib

import pytest

from guide.finding import audit_draft, blind_draft, validate_line_decision, verify_reading


@pytest.fixture
def draft():
    text = "  Start here. Then 2 + 3 = 4.\n\nUse 4 again.\n"
    return {
        "id": "gsm8k-dev-1",
        "draft": text,
        "question": "How many?",
        "answer": "The reference solution",
        "gold": "5",
        "draft_correct": True,
        "line_spans": [[2, 13], [14, 29], [31, 43]],
    }


def test_blind_draft_projects_only_input_and_reuses_frozen_spans(draft):
    assert blind_draft(draft) == {
        "id": "gsm8k-dev-1",
        "draft_sha256": hashlib.sha256(draft["draft"].encode()).hexdigest(),
        "question": "How many?",
        "lines": [
            {"line_id": "L001", "start": 2, "end": 13, "text": "Start here."},
            {"line_id": "L002", "start": 14, "end": 29, "text": "Then 2 + 3 = 4."},
            {"line_id": "L003", "start": 31, "end": 43, "text": "Use 4 again."},
        ],
    }
    draft["line_spans"][0] = [0, 13]
    with pytest.raises(ValueError, match="line spans"):
        blind_draft(draft)


def test_audit_rescores_and_keeps_checker_signatures_distinct(draft):
    reading = audit_draft(draft)
    assert reading["draft_correct"] is False
    assert reading["flagged_line_ids"] == ["L002"]
    assert reading["dependent_line_ids"] == ["L003"]
    assert reading["equation_counts"] == {"ok": 0, "wrong": 1, "unparsed": 0}
    assert reading["wrong_equations"] == [
        {"line_id": "L002", "text": "2 + 3 = 4", "stated": "4", "computed": "5"}
    ]


def test_reading_mismatch_stops_the_audit(draft):
    row = audit_draft(draft)
    source = {
        "id": row["id"],
        "scorer_version": "gsm8k-v3",
        "text_sha256": row["draft_sha256"],
        "extracted_answer": row["extracted_answer"],
        "extract_method": row["extract_method"],
        "score_trim_marker": row["score_trim_marker"],
        "correct": False,
    }
    verify_reading(row, source)
    with pytest.raises(ValueError, match="v3 reading"):
        verify_reading(row, {**source, "correct": True})


def test_labels_require_real_in_order_line_ids(draft):
    label = {
        "id": draft["id"],
        "draft_sha256": hashlib.sha256(draft["draft"].encode()).hexdigest(),
        "status": "localized",
        "first_wrong_line_id": "L002",
        "error_type": "arithmetic",
        "dependent_line_ids": ["L003"],
        "other_error_line_ids": [],
        "rationale": "Two plus three is five.",
    }
    packet = blind_draft(draft)
    validate_line_decision(packet, label)
    with pytest.raises(ValueError, match="after"):
        validate_line_decision(packet, {**label, "dependent_line_ids": ["L001"]})
    with pytest.raises(ValueError, match="line ID"):
        validate_line_decision(packet, {**label, "first_wrong_line_id": "L009"})
    with pytest.raises(ValueError, match="requires null"):
        validate_line_decision(packet, {**label, "status": "extraction_only"})
    with pytest.raises(ValueError, match="draft identity"):
        validate_line_decision(packet, {**label, "draft_sha256": "0" * 64})


def test_judge_prompt_projection_excludes_join_keys_and_private_fields(draft):
    from guide.finding import judge_request

    request = judge_request({**blind_draft(draft), "checker_flag": True, "draft_correct": False, "gold": "98"})
    assert request == {
        "question": "How many?",
        "lines": [
            {"line_id": "L001", "text": "Start here."},
            {"line_id": "L002", "text": "Then 2 + 3 = 4."},
            {"line_id": "L003", "text": "Use 4 again."},
        ],
    }
