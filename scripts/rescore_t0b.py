"""CPU-only, versioned rescoring of the two saved T0b pilots. No inference.

Original metrics, per-problem outputs, caches, and blind-review records are read
only. Run from any directory with `python scripts/rescore_t0b.py`.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from guide import answers  # noqa: E402
from guide.evaluate import check_eq1, fix_break  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
VERSION = answers.SCORER_VERSION
RELEASED_VERSION = 'llada-opencompass-9182493'


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def released_answer(text):
    """Exact released gsm8k_postprocess, including its handling of commas.

    Source: ML-GSAI/LLaDA@9182493720ed723ef8031210d85959364e51cbe0,
    opencompass/opencompass/datasets/gsm8k.py, lines 43-48.
    Applied to saved text, before GUIDE's additional scoring-time trimming.
    """
    numbers = re.findall(r'\-?\d+\.\d+|\-?\d+', text.split('Question:')[0])
    return numbers[-1] if numbers else 'NULL'


def released_correct(pred, gold):
    try:
        return pred == str(gold) or abs(float(pred) - int(str(gold))) < 1e-6
    except (TypeError, ValueError):
        return False


def rates(before, after):
    fb = fix_break(np.array(before, dtype=float), np.array(after, dtype=float))
    assert check_eq1(fb)
    out = fb.as_dict()
    if fb.n_wrong == 0:
        out['fix_rate'] = None
    if fb.n_right == 0:
        out['break_rate'] = None
    return out


def rescore(arm):
    run = ROOT / 'results' / f't0b_{arm}_refine_s64'
    cache = ROOT / 'cache' / f'gsm8k_dev_t0b_{arm}' / 'drafts.jsonl'
    manifest = json.loads((run / 'manifest.json').read_text())
    assert manifest['config']['data']['split'] == 'dev' and not manifest['config']['final']
    assert digest(cache)[:12] == manifest['drafts_sha256']
    drafts = {r['id']: r for r in read_rows(cache)}
    edits = {r['id']: r for r in read_rows(run / 'per_problem.jsonl')}
    texts = {(r['id'], r['kind']): r for r in read_rows(run / 'review_input.jsonl')}
    assert len(drafts) == len(edits) == 50 and drafts.keys() == edits.keys()
    scores, before, after, ref_before, ref_after = [], [], [], [], []
    for pid, draft in drafts.items():
        edit = edits[pid]
        assert len(edit['seed_edits']) == 1
        gold = answers.normalize_number(draft['gold'])
        released_gold = draft['answer'].split('#### ')[1].replace(',', '')
        for kind, text, old_answer, old_method in [
            ('draft', draft['draft'], edit['draft_extracted_answer'], edit['draft_extract_method']),
            ('edit', edit['seed_edits'][0]['edited'], edit['seed_edits'][0]['extracted_answer'],
             edit['seed_edits'][0]['extract_method']),
        ]:
            assert texts[pid, kind]['text'] == text
            value, method = answers.extract_with_method(text)
            # Isolate the final-sentence hypothesis from all other v2 changes.
            conclusion = answers._conclusion
            try:
                answers._conclusion = lambda _: None
                without, without_method = answers.extract_with_method(text)
            finally:
                answers._conclusion = conclusion
            ref = released_answer(text)
            kept, marker = answers.trim_at_stop(text)
            score = dict(scorer_version=VERSION, id=pid, kind=kind,
                         extracted_answer=str(value) if value is not None else None, extract_method=method,
                         original_answer=old_answer, original_method=old_method,
                         reading_changed=value != answers.normalize_number(old_answer),
                         conclusion_changed_reading=value != without,
                         without_conclusion_answer=str(without) if without is not None else None,
                         without_conclusion_method=without_method,
                         stop_marker=marker, kept_characters=len(kept), text_sha256=hashlib.sha256(text.encode()).hexdigest(),
                         sensitivity_version=RELEASED_VERSION, sensitivity_answer=ref,
                         correct=int(value is not None and value == gold),
                         sensitivity_correct=int(released_correct(ref, released_gold)))
            scores.append(score)
            (before if kind == 'draft' else after).append(score['correct'])
            (ref_before if kind == 'draft' else ref_after).append(score['sensitivity_correct'])
    primary = rates(before, after)
    for kind in ('draft', 'edit'):
        counts = Counter(r['extract_method'] for r in scores if r['kind'] == kind)
        primary[kind + '_extract_method'] = {m: counts[m] for m in (
            'boxed', 'hash', 'phrase', 'answer_token', 'conclusion', 'last_number', 'ambiguous', 'none')}
    result = dict(scorer_version=VERSION, split='dev', final=False, arm=arm,
                  original_metrics=json.loads((run / 'metrics.json').read_text()), primary=primary,
                  sensitivity=dict(version=RELEASED_VERSION, **rates(ref_before, ref_after)),
                  changed_draft_readings=sum(r['reading_changed'] for r in scores if r['kind'] == 'draft'),
                  conclusion_changed_draft_readings=sum(r['conclusion_changed_reading'] for r in scores if r['kind'] == 'draft'),
                  source_sha256={str(p.relative_to(ROOT)): digest(p) for p in (
                      cache, run / 'per_problem.jsonl', run / 'metrics.json', run / 'review_input.jsonl')})
    (run / f'scores.{VERSION}.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in scores))
    (run / f'metrics.{VERSION}.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(result))
    return result


if __name__ == '__main__':
    for arm in ('current', 'boxed'):
        rescore(arm)
