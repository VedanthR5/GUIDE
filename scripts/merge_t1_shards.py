"""Merge the preserved T1 checkpoint and four disjoint completed draft shards.

python scripts/merge_t1_shards.py --checkpoint PATH/TO/INTERRUPTED_CACHE
Download each completed shard into cache/ first. No inference or scoring changes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guide.config import load_config  # noqa: E402
from guide.draft import save_hidden  # noqa: E402
from guide.pipeline import _draft_settings, cache_dir, run_ids  # noqa: E402

RUN = ROOT / 'results/t1_dev_draft_v2'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def merge_parts(parts, expected_ids):
    merged, hidden = {}, {}
    for rows, vectors in parts:
        ids = [row['id'] for row in rows]
        if len(set(ids)) != len(ids) or set(ids) & merged.keys():
            raise ValueError('duplicate draft IDs in cache parts')
        if set(ids) != vectors.keys():
            raise ValueError('hidden-state IDs differ from draft IDs')
        merged.update((row['id'], row) for row in rows)
        hidden.update(vectors)
    if set(expected_ids) != merged.keys():
        raise ValueError('missing or unexpected draft IDs after merge')
    return [merged[pid] for pid in expected_ids], {pid: hidden[pid] for pid in expected_ids}


def read_part(path, settings, selected=None):
    if json.loads((path / 'draft_settings.json').read_text()) != settings:
        raise ValueError(f'draft settings differ in {path}')
    rows = [json.loads(line) for line in (path / 'drafts.jsonl').read_text().splitlines() if line.strip()]
    if selected is not None:
        rows = [row for row in rows if row['id'] in selected]
        if {row['id'] for row in rows} != set(selected):
            raise ValueError('preserved checkpoint IDs differ')
    with np.load(path / 'line_hidden.npz') as archive:
        hidden = {key: archive[key] for key in archive.files}
    return rows, hidden


def main(checkpoint):
    cfg = load_config(ROOT / 'configs/t1_dev_draft.yaml')
    settings = _draft_settings(cfg)
    plan = json.loads((RUN / 'shard_plan.json').read_text())
    protected = json.loads((RUN / 'interrupted_checkpoint.json').read_text())['complete_row_sha256']
    parts = [read_part(checkpoint, settings, set(plan['preserved_ids']))]
    sources = [dict(path=str(checkpoint), selected_rows=len(parts[0][0]), sha256=digest(checkpoint / 'drafts.jsonl'))]
    for path in plan['configs']:
        shard = load_config(ROOT / path)
        source = ROOT / cache_dir(shard)
        part = read_part(source, settings)
        if {row['id'] for row in part[0]} != set(run_ids(shard)):
            raise ValueError(f'incomplete shard {path}')
        parts.append(part)
        sources.append(dict(config=path, path=str(source.relative_to(ROOT)), selected_rows=len(part[0]),
                            sha256=digest(source / 'drafts.jsonl')))
    rows, hidden = merge_parts(parts, run_ids(cfg))
    for row in rows:
        if row['id'] in protected:
            if hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest() != protected[row['id']]:
                raise ValueError('preserved checkpoint row changed')
    out = ROOT / cache_dir(cfg)
    out.mkdir(parents=True, exist_ok=True)
    payload = ''.join(json.dumps(row) + '\n' for row in rows)
    target = out / 'drafts.jsonl'
    if target.exists() and target.read_text() != payload:
        old = [json.loads(line) for line in target.read_text().splitlines()]
        if not {row['id'] for row in old} <= set(plan['preserved_ids']):
            raise ValueError('refusing to overwrite a different completed canonical cache')
        for row in old:
            if hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest() != protected[row['id']]:
                raise ValueError('canonical checkpoint row changed')
    unchanged = target.exists() and target.read_text() == payload and (out / 'line_hidden.npz').exists()
    if unchanged:
        with np.load(out / 'line_hidden.npz') as existing:
            unchanged = set(existing.files) == hidden.keys() and all(np.array_equal(existing[k], v) for k, v in hidden.items())
    if not unchanged:
        save_hidden(out / 'line_hidden.npz', hidden)
        partial = out / 'drafts.partial.jsonl'
        partial.write_text(payload)
        partial.replace(target)
        (out / 'draft_settings.json').write_text(json.dumps(settings, indent=2) + '\n')
    manifest = dict(n=len(rows), preserved_rows=len(protected), sources=sources,
                    canonical_cache=str(out.relative_to(ROOT)), drafts_sha256=digest(target),
                    hidden_sha256=digest(out / 'line_hidden.npz'), settings=settings)
    (RUN / 'merge_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({k: v for k, v in manifest.items() if k not in ('sources', 'settings')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoint', type=Path, required=True)
    main(parser.parse_args().checkpoint)
