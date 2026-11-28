import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from t5_judge_requests import request_row
from t5_test_confirmation import MODEL, judge_record, mask_record, read_seal, receipt, summarize_test


def draft(text="1 + 1 = 3"):
    return {"id": "gsm8k-test-0", "question": "What is one plus one?", "draft": text,
            "line_spans": [[0, len(text)]] if text else [], "gold": "SECRET_GOLD",
            "checker": "SECRET", "before": 1, "edited": "SECRET", "token_spans": [[0, len(text)]],
            "entropy_norm": [0.3]}


def test_blind_failure_and_seal(tmp_path):
    row = request_row(draft())
    seen = []

    def create(**kwargs):
        seen.append(kwargs)
        return SimpleNamespace(status="completed", model=MODEL, output=[SimpleNamespace(type="message")],
                               output_text="null", usage=None)

    schema = {"type": "object"}
    record = judge_record(SimpleNamespace(responses=SimpleNamespace(create=create)), row, tmp_path, schema)
    assert record["disposition"] == "malformed"
    assert record["prediction"] is None
    request = seen[0]
    assert request["tools"] == [] and request["store"] is False
    assert "SECRET" not in str(request)
    assert set(json.loads(request["input"][0]["content"].splitlines()[-1])) == {"question", "lines"}
    assert judge_record(None, row, tmp_path, schema) == record
    assert len(seen) == 1
    seal = receipt([row], tmp_path)
    assert read_seal([row], tmp_path, seal) == [record]
    (tmp_path / "gsm8k-test-0.json").write_text(json.dumps({**record, "seconds": 42}))
    with pytest.raises(ValueError, match="seal"):
        read_seal([row], tmp_path, seal)


def test_preserves_empty_drafts_and_interrupted_attempts(tmp_path):
    row = request_row(draft(""))
    assert judge_record(None, row, tmp_path, {})["disposition"] == "empty"
    (tmp_path / "gsm8k-test-0.json").unlink()
    (tmp_path / "gsm8k-test-0.attempt").touch()
    row = request_row(draft())
    assert judge_record(None, row, tmp_path, {})["disposition"] == "interrupted"


def test_same_count_and_fixed_fraction():
    import numpy as np

    row = request_row(draft())
    pred = {"prediction": {"status": "localized", "first_wrong_line_id": "L001"}, "disposition": "valid"}
    record = mask_record(row, pred, {"L001": [2, 3]}, np.array([0.8, 0.1, 0.2, 0.0]), 0.27)
    assert record["arms"] == {"judge_tail": [2, 3], "judge_tail_entropy": [0, 2], "fixed_suffix": [2, 3]}
    record = mask_record(row, pred, {"L001": None}, np.zeros(4), 0.27)
    assert record["judge_disposition"] == "unaligned"
    assert record["arms"]["judge_tail"] == record["arms"]["judge_tail_entropy"] == []
    assert len(record["arms"]["fixed_suffix"]) == 2


def test_summary_gate_uses_identical_saved_edits():
    ids = ["a", "b", "c"]
    draft_before = {"a": 0, "b": 1, "c": 0}
    historical = {pid: {"before": draft_before[pid], "after": after, "masked_share": 0.5,
                        "counts": {"masked": 2}, "seconds": 1.0, "forward_passes": 3}
                  for pid, after in zip(ids, [1, 0, 1])}

    def cell(correct, edit):
        return dict(correct=correct, edited_draft=edit, masked_share=0.25 if edit else 0,
                    seconds=1.0 if edit else 0.0, forward_passes=int(edit))

    rows = []
    records = []
    for pid in ids:
        edit = pid == "a"
        cells = {"judge_tail": cell(int(edit) or draft_before[pid], edit),
                 "judge_tail_entropy": cell(draft_before[pid], edit),
                 "fixed_suffix": cell(draft_before[pid], True)}
        rows.append({"id": pid, "before": draft_before[pid], "arms": cells, "distinct_masks": 2 if edit else 1})
        positions = {"judge_tail": [0], "judge_tail_entropy": [1], "fixed_suffix": [1]}
        records.append({"id": pid, "draft_tokens": 4,
                        "arms": {name: positions[name] if c["edited_draft"] else [] for name, c in cells.items()}})
    result = summarize_test(rows, records, historical, [("judge_tail", "judge_tail_entropy"),
                                                         ("judge_gated_specref", "specref")])
    assert result["n"] == 3
    assert result["arms"]["judge_gated_specref"]["fixes"] == 1
    assert result["arms"]["judge_gated_specref"]["breaks"] == 0
    assert result["arms"]["specref"]["fixes"] == 2
    assert result["paired"]["judge_tail__vs__judge_tail_entropy"]["paired_break_ci95"] == (0.0, 0.0)


def test_collector_stops_when_modal_has_no_output_and_reports_terminal_failure():
    from t5_refine import wait_for_result

    def poll(timeout):
        raise TimeoutError

    failed = SimpleNamespace(get=poll, object_id="fixture",
                             get_call_graph=lambda: [SimpleNamespace(status=SimpleNamespace(name="FAILURE"))])
    with pytest.raises(RuntimeError, match="without returning a result"):
        wait_for_result(failed)
