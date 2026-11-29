"""Boundary and selection checks for syntax-aware code masks."""
import numpy as np

from guide.code_data import CodeProblem
from guide.code_statement_mask import select_statements, statement_units


def problem():
    return CodeProblem("Mbpp/1", "mbpp", "solve", "def solve(x):\n", "", ())


def characters(text):
    return [(i, i + 1) for i in range(len(text))]


def unit_texts(text, units):
    return ["".join(text[i] for i in unit) for unit in units]


def test_compound_headers_stay_visible_and_multiline_statement_stays_together():
    draft = "    if x:\n        y = (x +\n             2)\n    else:\n        y = 0\n    return y\n"
    units, route = statement_units(problem(), draft, characters(draft))
    assert route == "ast"
    assert unit_texts(draft, units) == ["y = (x +\n2)", "y = 0", "return y"]


def test_unicode_offsets_and_tokens_crossing_indentation():
    draft = "    café = 'é'\n    return café\n"
    # The first token includes indentation and the start of the assignment.
    spans = [(0, 5), *characters(draft)[5:]]
    units, route = statement_units(problem(), draft, spans)
    assert route == "ast"
    assert 0 not in units[0]
    assert "".join(draft[spans[i][0]:spans[i][1]] for i in units[0]) == "afé = 'é'"


def test_fenced_module_spans_stay_in_editable_code():
    draft = "```python\ndef solve(x):\n    return x\n```"
    units, route = statement_units(problem(), draft, characters(draft))
    assert route == "ast"
    assert unit_texts(draft, units) == ["return x"]


def test_fallback_keeps_header_visible_and_discards_unfinished_suffix():
    draft = "    if x:\n        y = (x +\n             2)\n        return ("
    units, route = statement_units(problem(), draft, characters(draft))
    assert route == "fallback"
    assert unit_texts(draft, units) == ["y = (x +\n2)"]
    assert statement_units(problem(), "  ", [(0, 2)]) == ([], "empty")


def test_selection_prioritizes_count_then_mean_entropy_then_source_order():
    units = [(0, 1), (2, 3), (4, 5, 6)]
    scores = np.array([0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0])
    assert np.flatnonzero(select_statements(units, scores, 4)).tolist() == [0, 1, 2, 3]
    assert np.flatnonzero(select_statements(units, scores, 5)).tolist() == [0, 1, 4, 5, 6]
    assert not select_statements(units, scores, 1).any()
