from guide.finder_masks import line_mask_tokens, trace_dependents

QUESTION = "He drives 55 miles out and comes back 10 miles farther. Each mile takes 2 minutes. He stays 2 hours."
DRAFT = "\n".join([
    "Step 1: 55 + 10 = 65 miles",
    "Step 2: 65 x 2 = 130 minutes",
    "Step 3: 130 / 60 = 2.17 hours",
    "Step 4: 2.17 + 2 = 4.17 hours",
    "Step 5: He stays 2 hours at the destination.",
    "Answer: 4.17",
])


def test_trace_follows_values_stated_on_the_start_line_through_later_equations():
    assert trace_dependents(DRAFT, QUESTION, 0) == [1, 2, 3, 5]


def test_trace_from_a_later_line_ignores_earlier_lines_and_question_values():
    assert trace_dependents(DRAFT, QUESTION, 2) == [3, 5]
    assert trace_dependents(DRAFT, QUESTION, 4) == []


def test_trace_seeds_from_new_numbers_when_the_start_line_has_no_equation():
    draft = "He needs 3 boxes.\nSo 3 x 4 = 12 pencils.\nThe answer is 12."
    assert trace_dependents(draft, "Each box has 4 pencils.", 0) == [1, 2]


def test_line_mask_tokens_unions_line_ranges_and_optional_tail():
    ranges = {"L001": (0, 3), "L002": (3, 5), "L003": (6, 9), "L004": (9, 12)}
    assert line_mask_tokens(ranges, ["L002", "L004"], n_tokens=12) == [3, 4, 9, 10, 11]
    assert line_mask_tokens(ranges, ["L002"], n_tokens=14, tail_from="L002") == list(range(3, 14))
    assert line_mask_tokens(ranges, [], n_tokens=12) == []
