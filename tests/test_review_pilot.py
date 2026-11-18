import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "review_pilot.py"


def save(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def run_cli(command, folder, *args, check=True):
    return subprocess.run([sys.executable, SCRIPT, command, "--run", folder, "--drafts",
                           folder / "drafts.jsonl", *args], check=check, capture_output=True, text=True)


def setup_pilot(folder):
    drafts = [{"id": "a", "question": "How many?", "draft": "The answer is 8.", "gold": "8"},
              {"id": "b", "question": "How many?", "draft": "The answer is 18.", "gold": "18"}]
    edits = [{"id": "a", "draft_extracted_answer": "8", "seed_edits": [{"seed": 1, "edited": "The answer is forty-two.", "extracted_answer": None}]},
             {"id": "b", "draft_extracted_answer": "18", "seed_edits": [{"seed": 1, "edited": "The answer is 218.", "extracted_answer": "218"}]}]
    save(folder / "drafts.jsonl", drafts)
    save(folder / "per_problem.jsonl", edits)
    run_cli("export", folder)
    return [json.loads(line) for line in (folder / "review_input.jsonl").read_text().splitlines()]


def test_blind_comparison_with_invalid_evidence_and_confirmation(tmp_path):
    inputs = setup_pilot(tmp_path)
    assert all(set(row) == {"id", "kind", "question", "text"} for row in inputs)
    decisions = [
        ("incomplete", None, "The answer is 8."), ("answer", "42", "forty-two"),
        ("answer", "18", "18."), ("answer", "18", "218."),
    ]
    review = [dict(id=row["id"], kind=row["kind"], status=s, answer=a, evidence=e)
              for row, (s, a, e) in zip(inputs, decisions, strict=True)]
    save(tmp_path / "review_output.jsonl", reversed(review))
    run_cli("compare", tmp_path, "--model", "test-model")
    summary = json.loads((tmp_path / "review_summary.json").read_text())
    assert summary["reviewer_model"] == "test-model"
    assert (summary["valid_outputs"], summary["invalid_outputs"], summary["total_outputs"]) == (3, 1, 4)
    assert summary["comparable_pairs"] == summary["fix_or_break_flips"] == 1
    assert summary["individual_disagreements_changing_fix_or_break"] == 1
    path = tmp_path / "review_disagreements.csv"
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    assert {r["issue"] for r in rows} == {"invalid_evidence", "answer_disagreement"}
    assert all(r["human_confirm"] == "" and "gold" not in r for r in rows)
    rows[0]["human_confirm"] = "checked"
    with path.open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    run_cli("compare", tmp_path, "--model", "test-model")
    with path.open() as stream:
        assert next(csv.DictReader(stream))["human_confirm"] == "checked"


@pytest.mark.parametrize("corruption", ["duplicate", "missing", "unrequested"])
def test_comparison_requires_exact_keys(tmp_path, corruption):
    inputs = setup_pilot(tmp_path)
    rows = [dict(id=r["id"], kind=r["kind"], status="none", answer=None, evidence=r["text"]) for r in inputs]
    if corruption == "duplicate":
        rows.append(rows[0])
    elif corruption == "missing":
        rows.pop()
    else:
        rows[0]["id"] = "z"
    save(tmp_path / "review_output.jsonl", rows)
    assert run_cli("compare", tmp_path, "--model", "test", check=False).returncode != 0
    assert not (tmp_path / "review_summary.json").exists()


def test_numeric_and_verbatim_evidence(tmp_path):
    # Quoting a substring of another number must fail even if that substring is a valid number.
    cases = [(r"It is $1,200.50.", "$1,200.50", "1200.5", True),
             ("The answer is 0.25.", "25", "25", False),
             ("There are 18 people.", "18 People.", "18", False),
             (r"The share is \frac{3}{4}.", r"\frac{3}{4}", "0.75", True),
             ("It takes one hundred and five days.", "one hundred and five", "105", True),
             ("It costs forty-two dollars.", "two", "2", False)]
    save(tmp_path / "drafts.jsonl", [dict(id=str(i), question="How much?", draft=text, gold="1")
                                     for i, (text, *_) in enumerate(cases)])
    save(tmp_path / "per_problem.jsonl", [dict(id=str(i), draft_extracted_answer=None, seed_edits=[{"edited": "", "extracted_answer": None}]) for i in range(len(cases))])
    run_cli("export", tmp_path)
    review = []
    for i, (_, evidence, answer, _) in enumerate(cases):
        review.extend([dict(id=str(i), kind="draft", status="answer", answer=answer, evidence=evidence),
                       dict(id=str(i), kind="edit", status="none", answer=None, evidence="")])
    save(tmp_path / "review_output.jsonl", review)
    run_cli("compare", tmp_path, "--model", "test")
    with (tmp_path / "review_disagreements.csv").open() as stream:
        invalid = {r["id"] for r in csv.DictReader(stream) if r["issue"] == "invalid_evidence"}
    assert invalid == {str(i) for i, (*_, valid) in enumerate(cases) if not valid}


def test_export_rejects_other_prompt_cache(tmp_path):
    setup_pilot(tmp_path)
    (tmp_path / "manifest.json").write_text(json.dumps(dict(drafts_sha256="wrong")))
    result = run_cli("export", tmp_path, check=False)
    assert result.returncode != 0 and "cache hash" in result.stderr
