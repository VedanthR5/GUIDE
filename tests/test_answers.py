from fractions import Fraction

from guide.answers import (
    STOP_STRINGS,
    extract_answer,
    extract_with_method,
    gold_answer,
    is_correct,
    normalize_number,
    trim_at_stop,
)


def test_normalize():
    assert normalize_number("1,200") == normalize_number("$1200") == normalize_number("1200.0") == Fraction(1200)


def test_gold():
    assert gold_answer("blah <<6*8=48>> 48\n#### 48") == 48


def test_extract_patterns():
    assert extract_answer("so 6 x 8 = 48.\nThe answer is 50.") == 50
    assert extract_answer("#### 72") == 72
    assert extract_answer("total 3 then 9") == 9
    assert is_correct("The answer is $1,200.", Fraction(1200))


def test_stop_at_first_line_marker_and_keep_reasoning_headings():
    reasoning = "\nQuestion 1:\nA sample Follow-up Question asks why.\n3 hours.\n"
    for heading in (
        "Follow-up Question 1:",
        "Follow-up Questions:",
        "Complete detailed textbook-level solutions",
        "Question:",
    ):
        text = reasoning + "\n" + heading + "\nAnswer: 8.\nFollow-up Question 2:"
        kept, marker = trim_at_stop(text)
        assert kept == reasoning
        assert marker in STOP_STRINGS
        assert text[len(kept) :].startswith(marker)
    assert trim_at_stop(reasoning) == (reasoning, None)


def test_numbered_and_plural_followups_from_smoke_drafts():
    ants = (
        "6. Therefore, they will need 12 / 4 = 3 more hours to harvest the remaining sugar.\n\n"
        "Follow-up Question 1: If the ants were to remove 6 ounces of sugar every hour instead, "
        "how many more hours would it take for them to finish the remaining sugar?\n"
        "Answer: It would take 2 more hours for the ants to finish the remaining sugar."
    )
    coffee = (
        "5. Therefore, she now drinks 5 ounces of coffee in a week.\n\n"
        "Follow-up Questions:\n1. If Colston's teacher decides to drink 1/3 of what she "
        "normally drinks, how many ounces of coffee will she drink in a week?"
    )
    assert extract_with_method(ants) == (3, "last_number")
    assert extract_with_method(coffee) == (5, "conclusion")


def test_damaged_or_unfinished_smoke_answers_abstain():
    for text in (
        r"The total cost is $182 + $286 = $468" "\n\n" r"Harrison Harrison \boxed{48888 on croiss{ in a6}",
        "Remaining calories = 1760 - (5 x 110)\nRemaining calories =",
        "- So, Sn = (8/2)(2(1) + (8-1)2) = 4(2 + 14) = 4(16) =",
        "There are no numbers here.",
    ):
        assert extract_with_method(text) == (None, "none")
        assert not is_correct(text, None)


def test_conflicting_claims_abstain():
    assert extract_with_method(r"\boxed{1} and \boxed{2}. #### 3. Final answer: 4.") == (None, "ambiguous")
    assert extract_with_method("#### 1\n#### 2\nThe answer is 3.") == (None, "ambiguous")
    assert extract_with_method("The answer is 3. Final answer: 4. Step 9.") == (None, "ambiguous")


def test_complete_signed_decimal_and_fraction_answers():
    cases = [
        (r"\boxed{-\frac{3}{4}}", Fraction(-3, 4), "boxed"),
        (r"\boxed{\frac{-3}{4}}", Fraction(-3, 4), "boxed"),
        (r"\boxed{\$1,234.50}", Fraction(2469, 2), "boxed"),
        ("#### -3/4", Fraction(-3, 4), "hash"),
        (r"The final answer is \(-3/4\).", Fraction(-3, 4), "phrase"),
        ("Final answer: $-1,234.50", Fraction(-2469, 2), "phrase"),
        ("The total equals .75 pounds.", Fraction(3, 4), "last_number"),
    ]
    for text, expected, method in cases:
        assert extract_with_method(text) == (expected, method)
        assert extract_answer(text) == expected
        assert is_correct(text, expected)
    assert extract_with_method(r"\boxed{\frac{1}{0}}") == (None, "none")


def test_pilot_regressions():
    import json
    from pathlib import Path

    fixtures = json.loads((Path(__file__).parent / 'fixtures/t0b_parser_texts.json').read_text())
    expected = {
        ('current', 'draft', '4210'): (Fraction('64.32'), 'conclusion'),
        ('current', 'draft', '3193'): (55, 'conclusion'),
        ('current', 'edit', '3193'): (55, 'conclusion'),
        ('current', 'draft', '6171'): (25, 'conclusion'),
        ('current', 'draft', '2057'): (10, 'conclusion'),
        ('current', 'draft', '5613'): (4000, 'conclusion'),
        ('boxed', 'edit', '5695'): (60, 'boxed'),
        ('boxed', 'edit', '6297'): (None, 'ambiguous'),
    }
    for row in fixtures:
        key = row['arm'], row['kind'], row['id'].split('-')[-1]
        assert extract_with_method(row['text']) == expected[key], key


def test_widened_pilot_markers_keep_numbered_steps():
    solution = '\nQuestion 1:\nFirst find 5.\nQuestion 2:\nThen find 8.'
    for heading in ('Follow-up questions:', 'Follow-up Puzzle:', 'Exercise 2:', 'Exercise:',
                    'Ph.D.-level Essay:', 'Topic: <biography>'):
        assert trim_at_stop(solution + '\n' + heading + '\nAnswer: 90')[0] == solution
    assert trim_at_stop(solution) == (solution, None)


def test_explicit_answer_conflicts_and_agreements():
    assert extract_with_method(r'\boxed{20} #### 20. The answer is 20.') == (20, 'boxed')
    assert extract_with_method('<|answer_1|>28\n#### 20') == (None, 'ambiguous')
    assert extract_with_method('Answer: 1.\n2. Next reason.\nTherefore, the total is 64.') == (64, 'conclusion')
    assert extract_with_method('Answer: 1.') == (1, 'phrase')


def test_conclusion_does_not_read_equation_or_step_number_as_answer():
    assert extract_with_method('5. To reach 40 pounds, Jack needs to hold 10 4-pound rocks.') == (10, 'conclusion')
    assert extract_with_method('Therefore, the cost is $10 + $15 = $25.') == (25, 'last_number')
    assert extract_with_method('The total cost is') == (None, 'none')


def test_t1_v3_frozen_draft_regressions():
    import json
    from pathlib import Path

    fixtures = json.loads((Path(__file__).parent / "fixtures/t1_v3_parser_texts.json").read_text())
    for row in fixtures:
        assert extract_answer(row["text"]) == row["answer"], row["id"]


def test_t1_v3_scoring_only_markers_leave_generation_trimming_intact():
    for marker in ("\nNow, let's move on to", "<|begin_logical_puzzles|>"):
        text = "Answer: 5." + marker + "\nAnswer: 9."
        assert trim_at_stop(text) == (text, None)
        assert extract_answer(text) == 5


def test_t1_v3_numbered_headings_do_not_count_as_answers():
    assert extract_answer("Answer: 1. Compute the price.\n2. Report the result.") is None
    assert extract_answer("Step 1: Calculate the amount from 20 tickets.") is None
    assert extract_answer("Step 1: The price is 5 dollars.") == 5
