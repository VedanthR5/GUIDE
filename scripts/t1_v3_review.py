"""Replay a development-only blind review against the saved v3 readings.

The reviewer receives only question and text, in the committed selection order.
Review records are returned in that same order. IDs are reattached locally.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from review_pilot import index, rows, write_disagreements
from t1_dev_audit import compare_readings, digest, write_json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from guide.answers import normalize_number  # noqa: E402


def compare(folder, selection, drafts_file, readings_file, *, kind, random_sample):
    from scipy.stats import binomtest

    selected = json.loads(selection.read_text())["ids"]
    drafts = index(rows(drafts_file), "id")
    data = index(rows(readings_file), "id")
    if len(set(selected)) != len(selected) or not all(pid.startswith("gsm8k-dev-") for pid in selected):
        raise ValueError("expected unique development IDs")
    inputs, reviews, predictions = [], [], {}
    for pid, item, reply in zip(selected, rows(folder / "input.jsonl"), rows(folder / "output.jsonl"), strict=True):
        draft, score = drafts[pid,], data[pid,]
        source = score["seed_edits"][0] if kind == "edit" else score
        text = source["edited"] if kind == "edit" else draft["draft"]
        if item != {"question": draft["question"], "text": text} or source["scorer_version"] != "gsm8k-v3":
            raise ValueError(f"blind input or scoring version differs for {pid}")
        inputs.append(dict(id=pid, kind=kind, **item))
        reviews.append(dict(id=pid, kind=kind, **reply))
        predictions[pid] = source["extracted_answer"], source["extract_method"]
    compared = compare_readings(inputs, reviews, predictions)
    disputes = [row for row in compared if row["issue"]]
    write_disagreements(folder / "disagreements.csv", disputes)

    # Join gold only after the reading comparisons and verbatim evidence checks.
    valid = [row for row in compared if not row["validation_error"]]
    flips = []
    for row in valid:
        pid = row["id"]
        gold = normalize_number(drafts[pid,]["gold"])
        if gold is None:
            raise ValueError(f"missing reference for {pid}")
        parser_correct = normalize_number(predictions[pid][0]) == gold
        reviewer_correct = row["status"] == "answer" and normalize_number(str(row["answer"])) == gold
        if parser_correct != reviewer_correct:
            flips.append(pid)
    n = len(valid)
    interval = binomtest(len(flips), n).proportion_ci(method="exact") if n else None
    summary = dict(reviewer="fresh GPT-6.2 Sol, medium", scorer_version="gsm8k-v3",
                   n=len(compared), valid=n, invalid=len(compared)-n,
                   agreements=len(compared)-len(disputes), disagreements=len(disputes),
                   statuses=dict(Counter(r["status"] for r in valid)),
                   issue_counts=dict(Counter(r["issue"] for r in disputes)),
                   correctness_label_flip_ids=flips, flips=len(flips), flip_rate=len(flips)/n if n else None,
                   exact_95_interval=list(interval) if interval and random_sample else None,
                   selection_sha256=digest(selection), review_input_sha256=digest(folder / "input.jsonl"),
                   review_output_sha256=digest(folder / "output.jsonl"), source_readings_sha256=digest(readings_file))
    if random_sample:
        summary.update(max_flips=3, passed=n == 50 and len(flips) <= 3)
    write_json(folder / "summary.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("folder", "selection", "drafts", "readings"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--kind", choices=["edit", "draft"], required=True)
    parser.add_argument("--random-sample", action="store_true")
    args = parser.parse_args()
    print(json.dumps(compare(args.folder, args.selection, args.drafts, args.readings, kind=args.kind,
                             random_sample=args.random_sample), indent=2))
