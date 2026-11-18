"""The sensitivity column follows the released parser, including its quirks."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('rescore_t0b', Path(__file__).parents[1] / 'scripts/rescore_t0b.py')
rescore = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rescore)


def test_released_rule_uses_literal_question_boundary_and_unmodified_numbers():
    assert rescore.released_answer('55 minutes for 5 smoothies. Question: 99') == '5'
    assert rescore.released_answer('4,000 pictures') == '000'
    assert rescore.released_answer('Result -3.5') == '-3.5'
    assert rescore.released_answer('No answer.') == 'NULL'


def test_released_equality_matches_integer_reference_tolerance():
    assert rescore.released_correct('3.0000001', '3')
    assert not rescore.released_correct('3.1', '3')
    assert not rescore.released_correct(None, '3')


def test_review_replay_keeps_matching_human_calls_and_uses_approved_defaults(tmp_path):
    import csv
    import sys

    sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
    from review_pilot import FIELDS, write_disagreements

    path = tmp_path / 'review.csv'
    row = {field: '' for field in FIELDS}
    row.update(id='gsm8k-dev-1', kind='draft', extractor_answer='21', human_confirm='human: incomplete')
    write_disagreements(path, [row.copy()])
    assert list(csv.DictReader(path.open()))[0]['human_confirm'] == 'human: incomplete'
    replay = {**row, 'human_confirm': ''}
    write_disagreements(path, [replay])
    assert list(csv.DictReader(path.open()))[0]['human_confirm'] == 'human: incomplete'
    changed = {**row, 'extractor_answer': '31', 'human_confirm': ''}
    write_disagreements(path, [changed])
    assert list(csv.DictReader(path.open()))[0]['human_confirm'] == ''
