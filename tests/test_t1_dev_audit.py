"""Privacy and evidence checks for the frozen-scorer development audit."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('t1_dev_audit', Path(__file__).parents[1] / 'scripts/t1_dev_audit.py')
audit = importlib.util.module_from_spec(spec)


def load_audit():
    spec.loader.exec_module(audit)
    return audit


def test_blind_export_excludes_gold_and_parser_fields():
    mod = load_audit()
    draft = dict(id='fresh', question='How many?', draft='The answer is 7.', gold='7',
                 extracted_answer='7', extract_method='phrase', draft_correct=1)
    selection = dict(n=1, ids=['fresh'], excluded_prior_ids=['old'])
    assert mod.make_blind_input([draft], selection) == [
        dict(id='fresh', kind='draft', question='How many?', text='The answer is 7.')]
    selection['excluded_prior_ids'] = ['fresh']
    with pytest.raises(ValueError, match='previously inspected'):
        mod.make_blind_input([draft], selection)


def test_compare_validates_evidence_before_comparing_readings():
    mod = load_audit()
    blind = [dict(id='fresh', kind='draft', question='How many?', text='The answer is 7.')]
    review = [dict(id='fresh', kind='draft', status='answer', answer='7', evidence='answer is 70')]
    predictions = {'fresh': ('7', 'phrase')}
    result = mod.compare_readings(blind, review, predictions)
    assert result[0]['validation_error'] == 'missing verbatim evidence'
    assert result[0]['issue'] == 'invalid_evidence'
    review[0]['evidence'] = 'The answer is 7.'
    assert mod.compare_readings(blind, review, predictions)[0]['issue'] == ''


def test_json_round_trip_features_keep_valid_line_alignment():
    import json

    import numpy as np

    mod = load_audit()

    class CharacterTokenizer:
        def decode(self, ids, **kwargs):
            return ''.join(chr(i) for i in ids)

    original = dict(draft='7\n8', token_ids=[55, 10, 56], token_spans=[(0, 1), (1, 2), (2, 3)],
                    line_spans=[(0, 1), (2, 3)], entropy_norm=[0.1] * 3, logprob=[-0.1] * 3,
                    top2_gap=[0.2] * 3)
    reloaded = json.loads(json.dumps(original))
    mod.validate_cached_alignment(reloaded, np.zeros((2, 4)), CharacterTokenizer())
    assert isinstance(reloaded['line_spans'][0], list)
    reloaded['line_spans'][0][1] = 2
    with pytest.raises(ValueError, match='line offsets'):
        mod.validate_cached_alignment(reloaded, np.zeros((2, 4)), CharacterTokenizer())


def test_hidden_features_require_model_width_and_finite_values():
    import numpy as np

    mod = load_audit()
    for hidden in (np.zeros((2, 0)), np.zeros((2, 3)), np.full((2, 4), np.nan)):
        with pytest.raises(ValueError, match='hidden'):
            mod.validate_hidden_features(hidden, n_lines=2, hidden_size=4)
    mod.validate_hidden_features(np.zeros((0, 4)), n_lines=0, hidden_size=4)


def test_compare_rejects_replaced_cache_even_when_text_is_unchanged(tmp_path):
    import hashlib

    mod = load_audit()
    path = tmp_path / 'drafts.jsonl'
    path.write_text('{"text":"same","correct":0}\n')
    saved_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    path.write_text('{"text":"same","correct":1}\n')
    with pytest.raises(ValueError, match='cache'):
        mod.verify_cache_hash(path, saved_hash)


def test_only_a_stated_answer_read_differently_counts_as_a_scorer_error():
    mod = load_audit()
    text = 'So she has 12 apples.\nThe answer is 12.'
    blind = [dict(id=i, kind='draft', question='How many?', text=text) for i in 'abcdef']
    review = [dict(id='a', kind='draft', status='answer', answer='12', evidence='The answer is 12.'),
              dict(id='b', kind='draft', status='answer', answer='12', evidence='The answer is 12.'),
              dict(id='c', kind='draft', status='incomplete', answer=None, evidence='So she has 12 apples.'),
              dict(id='d', kind='draft', status='ambiguous', answer=None, evidence='The answer is 12.'),
              dict(id='e', kind='draft', status='none', answer=None, evidence='So she has'),
              dict(id='f', kind='draft', status='answer', answer='12', evidence='answer is 120')]
    predictions = dict(a=('12', 'phrase'), b=('5', 'last_number'), c=('12', 'last_number'),
                       d=('12', 'phrase'), e=(None, 'ambiguous'), f=('12', 'phrase'))
    kinds = mod.disagreement_kinds(mod.compare_readings(blind, review, predictions))
    assert kinds == dict(text_states_answer_scorer_differs=['b'], text_gives_no_answer=['c'],
                         text_ambiguous=['d'], abstention_category=['e'], invalid_evidence=['f'])
