"""CPU-only audit of the frozen T1 dev draft cache.

export: verify cache/features, save non-final draft metrics, export preselected
blind texts. compare: validate the saved blind review and write disagreements.
No generation, scorer changes, or test data access.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts'))
from review_pilot import index, rows, validate, write_disagreements  # noqa: E402

from guide.answers import SCORER_VERSION, extract_with_method, normalize_number  # noqa: E402
from guide.config import load_config  # noqa: E402
from guide.evaluate import bootstrap_ci  # noqa: E402
from guide.pipeline import _draft_settings, cache_dir, ids_sha256, run_ids  # noqa: E402

RUN = ROOT / 'results/t1_dev_draft_v2'
CONFIG = ROOT / 'configs/t1_dev_draft.yaml'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def make_blind_input(drafts, selection):
    if len(selection['ids']) != selection['n'] or len(set(selection['ids'])) != selection['n']:
        raise ValueError('blind selection count or uniqueness differs')
    if set(selection['ids']) & set(selection['excluded_prior_ids']):
        raise ValueError('blind selection contains previously inspected problems')
    by_id = index(drafts, 'id')
    if not all((pid,) in by_id for pid in selection['ids']):
        raise ValueError('blind selection is missing from the cache')
    return [dict(id=pid, kind='draft', question=by_id[pid,]['question'], text=by_id[pid,]['draft'])
            for pid in selection['ids']]


def compare_readings(blind, reviews, predictions):
    inputs = index(blind, 'id', 'kind')
    outputs = index(reviews, 'id', 'kind')
    if inputs.keys() != outputs.keys():
        raise ValueError('blind output IDs differ from input')
    compared = []
    for key, item in inputs.items():
        review = outputs[key]
        if set(item) != {'id', 'kind', 'question', 'text'}:
            raise ValueError('blind input contains extra fields')
        if set(review) != {'id', 'kind', 'status', 'answer', 'evidence'}:
            raise ValueError('blind output contains extra fields')
        value, error = validate(review, item['text'])
        raw, method = predictions[key[0]]
        predicted = normalize_number(raw)
        issue = 'invalid_evidence' if error else 'answer_disagreement' if value != predicted else ''
        if not issue and (method == 'ambiguous') != (review['status'] == 'ambiguous'):
            issue = 'abstention_category_disagreement'
        compared.append(dict(id=key[0], kind=key[1], issue=issue, question=item['question'], text=item['text'],
                             extractor_answer=raw if raw is not None else '', status=review['status'],
                             answer=review['answer'] if review['answer'] is not None else '',
                             evidence=review['evidence'], validation_error=error, human_confirm=''))
    return compared


def disagreement_kinds(compared):
    """Split disputes without gold. Only a stated answer that the scorer reads differently is a scorer error."""
    kinds = dict(text_states_answer_scorer_differs=[], text_gives_no_answer=[], text_ambiguous=[],
                 abstention_category=[], invalid_evidence=[])
    for row in compared:
        if row['issue'] == 'invalid_evidence':
            kinds['invalid_evidence'].append(row['id'])
        elif row['issue'] == 'abstention_category_disagreement':
            kinds['abstention_category'].append(row['id'])
        elif row['issue'] == 'answer_disagreement':
            key = {'answer': 'text_states_answer_scorer_differs', 'ambiguous': 'text_ambiguous'}
            kinds[key.get(row['status'], 'text_gives_no_answer')].append(row['id'])
    return kinds


def validate_hidden_features(hidden, n_lines, hidden_size):
    if hidden.shape != (n_lines, hidden_size) or not np.isfinite(hidden).all():
        raise ValueError('cached hidden feature shape or values differ from the model')


def verify_cache_hash(path, expected):
    if digest(path) != expected:
        raise ValueError('draft cache differs from the exported manifest')


def validate_cached_alignment(row, hidden, tokenizer):
    from guide.draft import validate_alignment

    # JSON arrays reload as lists. The production validator compares line
    # offsets against tuples created in memory by _line_spans.
    validate_alignment({**row, 'line_spans': [tuple(span) for span in row['line_spans']],
                        '_line_hidden': hidden}, tokenizer)


def export_cache():
    from transformers import AutoTokenizer

    from guide.draft import MODEL_ID

    cfg = load_config(CONFIG)
    assert cfg['data']['split'] == 'dev' and cfg['final'] is False
    cache = ROOT / cache_dir(cfg)
    path = cache / 'drafts.jsonl'
    drafts = rows(path)
    by_id = index(drafts, 'id')
    checkpoint_path = RUN / 'interrupted_checkpoint.json'
    if checkpoint_path.exists():
        checkpoint = json.loads(checkpoint_path.read_text())
        for pid, expected_hash in checkpoint['complete_row_sha256'].items():
            actual = hashlib.sha256(json.dumps(by_id[pid,], sort_keys=True).encode()).hexdigest()
            assert actual == expected_hash, ('resumed row changed', pid)
    expected = set(run_ids(cfg))
    assert len(drafts) == 500 and {key[0] for key in by_id} == expected
    assert json.loads((cache / 'draft_settings.json').read_text()) == _draft_settings(cfg)
    lock = json.loads((RUN / 'source_lock.json').read_text())
    for source, expected_hash in lock['frozen_source_sha256'].items():
        assert digest(ROOT / source) == expected_hash, source
    runtime = json.loads((RUN / 'model_runtime.json').read_text())
    assert runtime['model'] == MODEL_ID
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=runtime['revision'], trust_remote_code=True,
                                               local_files_only=True)
    audit_rows = []
    with np.load(cache / 'line_hidden.npz') as hidden:
        assert set(hidden.files) == expected
        for row in drafts:
            assert row['scorer_version'] == SCORER_VERSION
            validate_hidden_features(hidden[row['id']], len(row['line_spans']), runtime['hidden_size'])
            validate_cached_alignment(row, hidden[row['id']], tokenizer)
            for feature in ('entropy_norm', 'logprob', 'top2_gap'):
                assert np.isfinite(row[feature]).all(), (row['id'], feature)
            value, method = extract_with_method(row['draft'])
            raw = str(value) if value is not None else None
            assert (raw, method) == (row['extracted_answer'], row['extract_method'])
            correct = int(value is not None and value == normalize_number(row['gold']))
            assert row['draft_correct'] == correct
            audit_rows.append(dict(id=row['id'], scorer_version=SCORER_VERSION, correct=correct,
                                   extracted_answer=raw, extract_method=method, stop_reason=row['stop_reason'],
                                   kept_tokens=len(row['token_ids']), lines=len(row['line_spans']),
                                   draft_seconds=row['draft_seconds'], text_sha256=hashlib.sha256(row['draft'].encode()).hexdigest()))
    selection = json.loads((RUN / 'blind_selection.json').read_text())
    assert selection['n'] == 50 and selection['dev_split_sha256'] == digest(ROOT / 'data/splits/gsm8k_splits.json')
    blind = make_blind_input(drafts, selection)
    (RUN / 'review_input.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in blind))
    (RUN / 'draft_readings.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in audit_rows))
    # per_problem is the conventional local, uncommitted per-example score file.
    (RUN / 'per_problem.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in audit_rows))
    correct = np.array([row['correct'] for row in audit_rows], dtype=float)
    seconds = sum(row['draft_seconds'] for row in audit_rows)
    lengths = np.array([row['kept_tokens'] for row in audit_rows])
    metrics = dict(stage='draft', scorer_version=SCORER_VERSION, n=len(drafts), a0=float(correct.mean()),
                   a0_ci95=bootstrap_ci(correct), a=None, fix_rate=None, break_rate=None,
                   seconds=seconds, seconds_per_problem=seconds / len(drafts),
                   stop_reason=dict(Counter(row['stop_reason'] for row in audit_rows)),
                   extract_method=dict(Counter(row['extract_method'] for row in audit_rows)),
                   kept_tokens_mean=float(lengths.mean()), kept_tokens_median=float(np.median(lengths)),
                   kept_tokens_total=int(lengths.sum()), at_cap=sum(row['stop_reason'] == 'max_tokens' for row in audit_rows),
                   interpretation='Draft-only dev audit. F and B are undefined. Blind review is not human verification or task accuracy.')
    write_json(RUN / 'metrics.json', metrics)
    write_json(RUN / 'manifest.json', dict(config=cfg, stage='draft', git_sha=lock['generation_git_sha'],
                                         date=lock['predeclared_utc'], n=len(drafts), seeds=0,
                                         scorer_version=SCORER_VERSION, ids_sha256=ids_sha256(sorted(expected)),
                                         drafts=str(path.relative_to(ROOT)), drafts_sha256=digest(path)[:12],
                                         source_cache_sha256=digest(path), hidden_sha256=digest(cache / 'line_hidden.npz'),
                                         frozen_source_sha256=lock['frozen_source_sha256'], model_runtime=runtime,
                                         generation_sessions=json.loads((RUN / 'generation_sessions.json').read_text()),
                                         blind_selection_sha256=digest(RUN / 'blind_selection.json')))
    print(json.dumps(metrics))


def compare_review(reviewer):
    cache_path = ROOT / cache_dir(load_config(CONFIG)) / 'drafts.jsonl'
    manifest = json.loads((RUN / 'manifest.json').read_text())
    verify_cache_hash(cache_path, manifest['source_cache_sha256'])
    drafts = rows(cache_path)
    blind = rows(RUN / 'review_input.jsonl')
    selection = json.loads((RUN / 'blind_selection.json').read_text())
    assert blind == make_blind_input(drafts, selection)
    predictions = {r['id']: (r['extracted_answer'], r['extract_method']) for r in drafts}
    compared = compare_readings(blind, rows(RUN / 'review_output.jsonl'), predictions)
    disputes = [row for row in compared if row['issue']]
    write_disagreements(RUN / 'review_disagreements.csv', disputes)
    invalid = sum(bool(row['validation_error']) for row in compared)
    valid = len(compared) - invalid
    numerical = sum(row['issue'] == 'answer_disagreement' for row in compared)
    category = sum(row['issue'] == 'abstention_category_disagreement' for row in compared)
    kinds = disagreement_kinds(compared)
    # Only after the gold-free readings have been compared, measure score sensitivity.
    by_id = {row['id']: row for row in drafts}
    flips = 0
    for row in compared:
        if row['validation_error']:
            continue
        review_value = normalize_number(str(row['answer'])) if row['status'] == 'answer' else None
        gold = normalize_number(by_id[row['id']]['gold'])
        flips += int(review_value is not None and review_value == gold) != by_id[row['id']]['draft_correct']
    summary = dict(scorer_version=SCORER_VERSION, reviewer_model=reviewer,
                   total_outputs=len(compared), valid_outputs=valid, invalid_outputs=invalid,
                   answer_agreements=valid - numerical, answer_disagreements=numerical,
                   abstention_category_disagreements=category, agreement_rate=(valid - numerical) / valid if valid else None,
                   scorer_errors_text_states_answer=len(kinds['text_states_answer_scorer_differs']),
                   disagreement_kinds={k: dict(n=len(v), ids=v) for k, v in kinds.items()},
                   valid_status_counts=dict(Counter(row['status'] for row in compared if not row['validation_error'])),
                   correctness_labels_changing_under_blind_reading=flips, human_disputes=len(disputes),
                   human_confirmations=sum(bool(row['human_confirm']) for row in disputes),
                   review_input_sha256=digest(RUN / 'review_input.jsonl'), review_output_sha256=digest(RUN / 'review_output.jsonl'),
                   interpretation='Gold excluded from review inputs and reading comparison. Gold joined afterward only for score sensitivity. '
                                  'Agreement does not establish accuracy. New disputes require human review. Frozen scorer unchanged.')
    write_json(RUN / 'review_summary.json', summary)
    print(json.dumps(summary))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['export', 'compare'])
    parser.add_argument('--reviewer', help='who produced review_output.jsonl (required for compare)')
    args = parser.parse_args()
    if args.command == 'compare':
        if not args.reviewer:
            parser.error('compare requires --reviewer')
        compare_review(args.reviewer)
    else:
        export_cache()
