"""Replay the selected current-prompt re-review and carry unchanged human calls.

Reads the versioned blind input/output already saved beside the original pilot.
No new review calls, inference, or gold use. Run after rescore_t0b.py.
"""

import csv
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
from review_pilot import validate, write_disagreements  # noqa: E402

from guide.answers import SCORER_VERSION, normalize_number  # noqa: E402

run = ROOT / "results/t0b_current_refine_s64"


def load(p):
    return [json.loads(l) for l in p.read_text().splitlines()]


inputs = {(r["id"], r["kind"]): r for r in load(run / f"review_input.{SCORER_VERSION}.jsonl")}
reviews = {(r["id"], r["kind"]): r for r in load(run / f"review_output.{SCORER_VERSION}.jsonl")}
scores = {(r["id"], r["kind"]): r for r in load(run / f"scores.{SCORER_VERSION}.jsonl")}
assert inputs.keys() == reviews.keys()
audit = (
    (ROOT / "docs/reviews/pr9-human-audit.md").read_text().split("### Current prompt")[1].split("### Boxed prompt")[0]
)
calls = {}
for l in audit.splitlines():
    if re.match(r"\| \d+ \|", l):
        pid, kind, call, reason = [v.strip() for v in l.strip("|").split("|")]
        calls[f"gsm8k-dev-{pid}", kind] = call + "; " + reason + " (Vedanth Ramanathan, 2026-11-18)"
# Preserve original disagreement artifact alongside original metrics before updating current only.
original = run / "review_disagreements.original.csv"
if not original.exists():
    shutil.copyfile(run / "review_disagreements.csv", original)
old_keys = {(r["id"], r["kind"]) for r in csv.DictReader(original.open())}
rows = []
errors = {}
remaining = []
pending = []
for k, i in inputs.items():
    r = reviews[k]
    s = scores[k]
    assert set(r) == {"id", "kind", "status", "answer", "evidence"}
    value, error = validate(r, i["text"])
    errors[str(k)] = error
    assert not error, (k, error)
    disagree = value != normalize_number(s["extracted_answer"])
    if disagree:
        remaining.append(
            {
                "id": k[0],
                "kind": k[1],
                "parser": s["extracted_answer"],
                "review_status": r["status"],
                "review_answer": r["answer"],
            }
        )
    if s["reading_changed"] or disagree:
        human = calls[k] if k in old_keys and not s["reading_changed"] else ""
        if not human:
            pending.append({"id": k[0], "kind": k[1]})
        rows.append(
            dict(
                id=k[0],
                kind=k[1],
                issue="changed_reading" if s["reading_changed"] else "answer_disagreement",
                question=i["question"],
                text=i["text"],
                extractor_answer=s["extracted_answer"] or "",
                status=r["status"],
                answer=r["answer"] or "",
                evidence=r["evidence"],
                validation_error="",
                human_confirm=human,
            )
        )
write_disagreements(run / "review_disagreements.csv", rows)
pending = [{"id": r["id"], "kind": r["kind"]} for r in rows if not r["human_confirm"]]

summary = dict(
    scorer_version=SCORER_VERSION,
    reviewer="GPT-6.2 Sol (medium)",
    reviewer_input_fields=["id", "kind", "question", "text"],
    reviewed_outputs=len(inputs),
    invalid_evidence=0,
    remaining_disagreements=remaining,
    pending_human_confirmation=pending,
    human_calls_carried=sum(k in old_keys and not scores[k]["reading_changed"] for k in inputs),
    human_confirmations_present=sum(bool(r["human_confirm"]) for r in rows),
    input_sha256=hashlib.sha256((run / f"review_input.{SCORER_VERSION}.jsonl").read_bytes()).hexdigest(),
    note="Only selected current-arm outputs re-reviewed. Original blind records remain untouched. Human calls copied from pr9-human-audit.md only for unchanged original parser readings. No boxed adjudication.",
)
(run / f"review_summary.{SCORER_VERSION}.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary, indent=2))
