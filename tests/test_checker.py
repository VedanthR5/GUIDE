from guide.checker import check, python_repair, split_lines

DRAFT = """She has 6 rows of 8 eggs.
6 × 8 = 42 eggs.
She buys 2 more, so 42 + 2 = 44.
She gives away 10, so 44 - 10 = 34.
The answer is 34."""
QUESTION = "A box holds 6 rows of 8 eggs. She buys 2 more and gives away 10. How many eggs?"


def test_split_lines():
    assert len(split_lines(DRAFT)) == 5


def test_flags_first_wrong_and_dependents():
    r = check(DRAFT, QUESTION)
    assert r.first_wrong_line == 1
    assert r.flagged_lines == [1]
    assert r.dependent_lines == [2, 3, 4]
    assert r.lines[0].status == "no_equation"


def test_question_numbers_not_dependent():
    r = check(DRAFT, QUESTION)
    assert 2 not in r.lines[2].dependent_values  # "2" comes from the question


def test_independent_second_error_is_flagged():
    d = "6 × 8 = 48.\n48 + 2 = 51.\nThe answer is 51."
    r = check(d)
    assert r.flagged_lines == [1]
    assert r.dependent_lines == [2]


def test_correct_draft_has_no_flags():
    r = check("6 × 8 = 48.\n48 + 2 = 50.\nThe answer is 50.")
    assert r.flagged_lines == [] and r.dependent_lines == []


def test_python_repair():
    fixed = python_repair(DRAFT, QUESTION)
    assert "6 × 8 = 48" in fixed and "48 + 2 = 50" in fixed and "50 - 10 = 40" in fixed
    assert fixed.strip().endswith("The answer is 40.")
