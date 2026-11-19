import pytest

from guide.finder_eval import compare_finders, human_reference, judge_prediction


def _case(pid, status, *, correct, line=None, kind=None, checker=(), entropy="L002", judge=None):
    return {
        "id": pid,
        "gold": {"status": status, "first_wrong_line_id": line, "error_type": kind},
        "scorer_correct": correct,
        "checker_lines": list(checker),
        "predictions": {
            "checker": {"line_id": checker[0] if checker else None},
            "entropy_top1": {"line_id": entropy},
            "judge": judge,
        },
    }


def test_report_compares_all_finders_on_same_labeled_drafts():
    cases = [
        _case("arithmetic", "localized", correct=True, line="L002", kind="arithmetic", checker=("L001", "L002"),
              judge={"line_id": "L002", "error_type": "arithmetic", "status": "localized"}),
        _case("missed", "localized", correct=False, line="L001", kind="wrong_operation",
              judge={"line_id": "L002", "error_type": "other", "status": "localized"}),
        _case("clean", "no_error", correct=True, checker=("L001",),
              judge={"line_id": None, "status": "no_error"}),
        _case("extraction", "extraction_only", correct=False,
              judge={"line_id": None, "status": "no_error"}),
        _case("unlocated", "unlocalizable", correct=False,
              judge={"line_id": None, "status": "no_error"}),
        _case("missing_prediction", "no_error", correct=True),
    ]
    report = compare_finders(cases, ("checker", "entropy_top1", "judge"))
    assert report["n_annotated"] == 6
    assert report["n_common"] == 5
    assert report["missing_predictions"] == {"checker": 0, "entropy_top1": 0, "judge": 1}
    total = report["strata"]["all"]
    assert total["n_human_clean"] == 1
    assert total["n_scorer_correct"] == 2
    assert total["methods"]["judge"]["first_error_recall"] == {"numerator": 1, "denominator": 2, "rate": 0.5}
    assert total["methods"]["checker"]["first_error_recall"]["numerator"] == 0
    assert total["checker_any_flag_contains_first_error"]["numerator"] == 1
    assert total["methods"]["checker"]["human_clean_false_alarm"]["numerator"] == 1
    assert total["methods"]["checker"]["scorer_correct_flag_rate"]["numerator"] == 2
    assert total["methods"]["judge"]["human_status_agreement"] == {"numerator": 3, "denominator": 4, "rate": 0.75}
    assert total["methods"]["judge"]["first_error_line_and_type"]["numerator"] == 1
    assert report["strata"]["checker_missed"]["n_human_localized"] == 1
    assert report["strata"]["error_type:arithmetic"]["n"] == 1


def test_label_provenance_and_judge_join_are_enforced():
    packet = {"id": "sample", "draft_sha256": "hash", "lines": [{"line_id": "L001"}]}
    label = {
        "id": "sample",
        "draft_sha256": "hash",
        "status": "localized",
        "first_wrong_line_id": "L001",
        "error_type": "arithmetic",
        "dependent_line_ids": [],
        "dependencies_reviewed": True,
        "other_error_line_ids": [],
        "rationale": "The sum is wrong.",
        "verification": "human_independent",
        "reviewer": "Human",
    }
    with pytest.raises(ValueError, match="adjudicated"):
        human_reference(packet, label, "human_adjudicated")
    human_reference(packet, label, "human_independent")
    answer = {key: label[key] for key in ("status", "first_wrong_line_id", "error_type", "rationale")}
    with pytest.raises(ValueError, match="draft identity"):
        judge_prediction(packet, {"id": "sample", "draft_sha256": "changed", "prediction": answer})
    with pytest.raises(ValueError, match="line ID"):
        judge_prediction(packet, {"id": "sample", "draft_sha256": "hash", "prediction": {
            **answer, "first_wrong_line_id": "L099",
        }})


def test_submission_intake_distinguishes_none_from_unknown(tmp_path):
    import csv
    import json
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts/t5_review.py"
    packet_path = tmp_path / "packet.jsonl"
    response_path = tmp_path / "response.csv"
    locked_path = tmp_path / "locked.jsonl"
    columns = (
        "id", "draft_sha256", "status", "first_wrong_line_id", "error_type",
        "dependent_line_ids", "other_error_line_ids", "rationale",
    )
    packet_path.write_text("".join(json.dumps({
        "id": pid, "draft_sha256": pid, "lines": [{"line_id": "L001"}],
    }) + "\n" for pid in ("example_none", "example_unknown")))
    with response_path.open("w") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        for pid, dependency in (("example_none", "NONE"), ("example_unknown", "?")):
            writer.writerow((pid, pid, "localized", "L001", "arithmetic", dependency, "", "Test fixture."))
    subprocess.run([
        sys.executable, str(script), "submit", "--packet", str(packet_path),
        "--responses", str(response_path), "--reviewer", "Fixture", "--out", str(locked_path),
    ], check=True)
    rows = [json.loads(line) for line in locked_path.read_text().splitlines()]
    assert [row["dependencies_reviewed"] for row in rows] == [True, False]
    assert [row["dependent_line_ids"] for row in rows] == [[], []]
