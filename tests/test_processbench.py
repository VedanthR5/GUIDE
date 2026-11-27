import pytest

from guide.processbench import first_flagged_step, line_steps, processbench_scores, solution_text, to_row


def test_solution_text_puts_one_step_per_line():
    assert solution_text(["First,\n  add 2.", "Then 4."]) == "First, add 2.\nThen 4."


def test_to_row_keeps_label_and_rejects_empty_steps():
    item = {"id": "gsm8k-3", "problem": "Q", "steps": ["a = 1", "b = 2"], "label": 1,
            "final_answer_correct": False, "generator": "m"}
    row = to_row(item)
    assert row["id"] == "processbench-gsm8k-3" and row["draft"] == "a = 1\nb = 2" and row["label"] == 1
    assert row["step_starts"] == [0, 6]
    with pytest.raises(ValueError):
        to_row({**item, "steps": ["a", "  "]})


def test_sentences_in_one_step_map_to_that_step():
    item = {"id": "gsm8k-4", "problem": "Q", "steps": ["We add. Then 2 + 2 = 4.", "So 4."], "label": 0,
            "final_answer_correct": False, "generator": "m"}
    steps = line_steps(to_row(item))
    assert steps == {"L001": 0, "L002": 0, "L003": 1}
    assert first_flagged_step(["L003", "L002"], steps) == 0
    assert first_flagged_step([], steps) == -1


def test_processbench_scores_match_the_benchmark_definition():
    rows = [{"id": "a", "label": 1}, {"id": "b", "label": 2}, {"id": "c", "label": -1}, {"id": "d", "label": -1}]
    s = processbench_scores(rows, {"a": 1, "b": 0, "c": -1, "d": 3})
    assert s["erroneous"] == {"k": 1, "n": 2} and s["correct"] == {"k": 1, "n": 2}
    assert s["early_on_erroneous"] == {"k": 1, "n": 2} and s["f1"] == pytest.approx(0.5)
