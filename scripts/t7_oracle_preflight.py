"""Prepare reviewed oracle and exact-count entropy masks without running inference."""
from __future__ import annotations

import argparse
import csv
import json
from datetime import date
from pathlib import Path

import numpy as np
from t7_alignment import ROOT, digest, pilot_map

from guide.align import transfer_scores
from guide.finding import validate_line_decision
from guide.mask import fixed_count
from guide.refine import MODEL_ID, tokenize_draft


def keyed(rows):
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows):
        raise ValueError("Duplicate problem IDs")
    return by_id


def rows(path):
    return keyed([json.loads(line) for line in path.read_text().splitlines()])


def arm_masks(label, alignment, scores):
    """Return existing T7 contrasts, including exact controls for either count."""
    lines = {line["line_id"]: line["tokens_half_open"] for line in alignment["lines"]}

    def tokens(line_id):
        span = lines[line_id]
        if not span or not 0 <= span[0] < span[1] <= len(scores):
            raise ValueError(f"No verified nonempty token span for {line_id}")
        return set(range(*span))

    def entropy(count):
        return np.flatnonzero(fixed_count(scores, count, "topk", None)).tolist()

    first = tokens(label["first_wrong_line_id"])
    masks = {"first_error": sorted(first), "first_error_entropy": entropy(len(first))}
    if label["dependencies_reviewed"] is True:
        expanded = first.union(*(tokens(line) for line in label["dependent_line_ids"]))
        masks.update(first_error_and_dependencies=sorted(expanded), expanded_entropy=entropy(len(expanded)))
    return masks


def alignment_review_ids(records):
    """Take five boundary cases and five ordinary cases in stable ID order."""
    ordered = sorted(records, key=lambda row: row["id"])
    boundary = [row["id"] for row in ordered if any(line["boundary_crossing_tokens"] for line in row["lines"])]
    ordinary = [row["id"] for row in ordered if row["id"] not in boundary]
    if len(boundary) < 5 or len(ordinary) < 5:
        raise ValueError("Frozen map lacks enough cases for the ten-case review")
    return boundary[:5] + ordinary[:5]


def validate_alignment_review(review, records, alignment_sha256):
    if (not review.get("reviewer", "").strip() or not review.get("reviewed_at", "").strip()
            or review.get("alignment_sha256") != alignment_sha256
            or len(review.get("approved_problem_ids", [])) != 10):
        raise ValueError("Supply the named manual alignment check on the frozen token map")
    date.fromisoformat(review["reviewed_at"])
    if set(review["approved_problem_ids"]) != set(alignment_review_ids(records)):
        raise ValueError("Supply the named manual alignment check for all ten packet IDs")


def prepare(packet_path, drafts_path, label_path, review_path):
    packet, labels = rows(packet_path), rows(label_path)
    if not labels or labels.keys() - packet.keys():
        raise ValueError("Adjudicated rows must belong to the frozen pilot packet")
    for ident, label in labels.items():
        if label["verification"] != "human_adjudicated" or not label.get("adjudicator", "").strip():
            raise ValueError("Oracle eligibility requires named human adjudication")
        validate_line_decision(packet[ident], label)
        if label["status"] == "localized" and not isinstance(label.get("dependencies_reviewed"), bool):
            raise ValueError("Missing explicit dependency review status")
        if label["dependent_line_ids"] and label["dependencies_reviewed"] is not True:
            raise ValueError("Dependent lines require a confirmed dependency judgment")

    frozen_path = ROOT / "results/rq9_oracle_prep/pilot_alignment.json"
    aligned = json.loads(frozen_path.read_text())
    records = keyed(aligned["records"])
    review = json.loads(review_path.read_text())
    validate_alignment_review(review, aligned["records"], digest(frozen_path))
    if aligned != pilot_map(packet_path, drafts_path):
        raise ValueError("Frozen alignment differs from token replay")

    from transformers import AutoTokenizer

    with (ROOT / "results/decomp_specref_dev/outcomes.csv").open() as f:
        before = {r["id"]: float(r["before"]) for r in csv.DictReader(f)}
    drafts = {ident: row for ident, row in rows(drafts_path).items() if ident in labels}
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=aligned["tokenizer_revision"],
                                             local_files_only=True, trust_remote_code=True)
    selected = []
    excluded = {}
    for ident, label in sorted(labels.items()):
        if label["status"] != "localized" or before[ident] != 0:
            excluded[ident] = label["status"] if label["status"] != "localized" else "initially_correct"
            continue
        draft = drafts[ident]
        _, ids, spans = tokenize_draft(tokenizer, draft["question"], draft["draft"])
        if len(ids) != records[ident]["tokens"]:
            raise ValueError("Token replay length differs")
        scores = transfer_scores(draft["token_spans"], draft["entropy_norm"], spans)
        selected.append({"id": ident, "draft_sha256": label["draft_sha256"],
                         "masks": arm_masks(label, records[ident], scores)})
    if not selected:
        raise ValueError("No initially wrong drafts with a verified localized error")
    return {"source_sha256": {k: digest(p) for k, p in {
        "packet": packet_path, "drafts": drafts_path, "adjudications": label_path,
        "manual_alignment_review": review_path, "alignment": frozen_path,
    }.items()}, "candidate_records": len(packet), "adjudicated_records": len(labels),
        "llada_revision": aligned["tokenizer_revision"], "scorer": "gsm8k-v3", "steps": 64,
        "eligible": len(selected),
        "eligible_with_reviewed_dependencies": sum("expanded_entropy" in row["masks"] for row in selected),
        "excluded_adjudications": excluded,
        "missing_adjudication_ids": sorted(packet.keys() - labels.keys()),
        "records": selected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("packet", "drafts", "labels", "alignment-review", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    plan = prepare(args.packet, args.drafts, args.labels, args.alignment_review)
    with args.out.open("x") as out:
        json.dump(plan, out, indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
