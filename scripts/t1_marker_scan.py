"""Gold-free scan of the 500 T1 dev drafts for new material that the six stop markers miss.

python scripts/t1_marker_scan.py  ->  results/t1_dev_draft_v2/marker_scan.json
Reads only draft text, stop reason, and the frozen scorer's stored reading. Changes nothing.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guide.answers import STOP_STRINGS  # noqa: E402
from guide.config import load_config  # noqa: E402
from guide.pipeline import cache_dir  # noqa: E402

# Line starts found by tallying every kept line, then reading each in context.
NEW_MATERIAL = {
    'real_world_use_cases': r"Now, let's move on to some real-world use cases",
    'logical_puzzles_tag': r'<\|begin_logical_puzzles\|>',
    'numbered_new_problem': r'Question \d+: .+\n\s*Answer:',
}
CHECKED_NOT_NEW = {
    'question_end_tag': r'<\|question_end\|>',
    'endofgeneration_tag': r'<\|endofgeneration\|>',
    'singular_textbook_heading': r'Complete detailed textbook-level solution:',
}


def scan(drafts, patterns):
    found = {}
    for name, pattern in patterns.items():
        regex = re.compile(r'(?m)^\s*' + pattern)
        hits = []
        for row in drafts:
            match = regex.search(row['draft'])
            if match:
                hits.append(dict(id=row['id'], stop_reason=row['stop_reason'],
                                 line=row['draft'][:match.start()].count('\n') + 1,
                                 lines=row['draft'].count('\n') + 1,
                                 scorer_reading=row['extracted_answer'], scorer_method=row['extract_method']))
        found[name] = dict(pattern=pattern, drafts=len(hits), hits=hits)
    return found


def main():
    cfg = load_config(ROOT / 'configs/t1_dev_draft.yaml')
    with (ROOT / cache_dir(cfg) / 'drafts.jsonl').open() as stream:
        drafts = [json.loads(line) for line in stream]
    out = dict(n=len(drafts), stop_markers=list(STOP_STRINGS),
               stop_reason=dict(Counter(row['stop_reason'] for row in drafts)),
               new_material_missed=scan(drafts, NEW_MATERIAL),
               checked_not_new_material=scan(drafts, CHECKED_NOT_NEW))
    path = ROOT / 'results/t1_dev_draft_v2/marker_scan.json'
    path.write_text(json.dumps(out, indent=2) + '\n')
    print(json.dumps({k: v['drafts'] for k, v in out['new_material_missed'].items()} | out['stop_reason']))


if __name__ == '__main__':
    main()
