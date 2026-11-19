"""Audit frozen GSM8K dev drafts and generate blind first-error review packets."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide import answers, checker  # noqa: E402
from guide.data import problem_ids  # noqa: E402
from guide.finding import audit_draft, blind_draft, judge_request, verify_reading  # noqa: E402
from guide.pipeline import ids_sha256  # noqa: E402
from guide.router_data import hidden_for_features, line_features  # noqa: E402

T1 = ROOT / "results/t1_dev_draft_v3"
PILOT_MANIFEST = ROOT / "results/decomp_specref_dev/manifest.json"
SEED = 10423
RESPONSE_COLUMNS = [
    "id", "draft_sha256", "status", "first_wrong_line_id", "error_type",
    "dependent_line_ids", "other_error_line_ids", "rationale",
]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def write_rows(path, rows):
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")


def indexed(rows, expected, source):
    mapping = {row["id"]: row for row in rows}
    if len(mapping) != len(rows) or mapping.keys() != expected:
        raise ValueError(f"{source} must contain exactly the frozen dev IDs with no duplicates")
    return mapping


def tally(rows):
    flags = [len(row["flagged_line_ids"]) for row in rows]
    line_counts = Counter()
    equation_counts = Counter()
    for row in rows:
        line_counts.update(row["line_status_counts"])
        equation_counts.update(row["equation_counts"])
    return {
        "n": len(rows),
        "drafts_with_flag": sum(bool(n) for n in flags),
        "flag_rate": sum(bool(n) for n in flags) / len(rows) if rows else None,
        "drafts_with_multiple_flagged_lines": sum(n > 1 for n in flags),
        "drafts_with_dependent_lines": sum(bool(row["dependent_line_ids"]) for row in rows),
        "drafts_with_recomputed_equation": sum(
            row["equation_counts"]["ok"] + row["equation_counts"]["wrong"] > 0 for row in rows
        ),
        "drafts_without_extracted_answer": sum(row["extracted_answer"] is None for row in rows),
        "drafts_with_scoring_stop": sum(row["score_trim_marker"] is not None for row in rows),
        "draft_flags_changed_by_scoring_stop": sum(
            bool(row["flagged_line_ids"]) != bool(row["scoring_prefix_flagged_line_ids"]) for row in rows
        ),
        "line_status_counts": dict(line_counts),
        "equation_counts": dict(equation_counts),
        "extraction_method_counts": dict(Counter(row["extract_method"] for row in rows)),
    }


def review_selection(audits, pilot_ids):
    rng = random.Random(SEED)

    def group(ids, correct, flagged=None):
        return sorted(pid for pid in ids if audits[pid]["draft_correct"] == correct
                      and (flagged is None or bool(audits[pid]["flagged_line_ids"]) == flagged))

    outside = audits.keys() - pilot_ids
    pilot_wrong = group(pilot_ids, False)
    remaining_misses = group(outside, False, False)
    # Stage two yields exactly 100 scorer-wrong candidates. A separate supplement
    # brings the number of unflagged scorer-wrong candidates to 100 as well.
    expansion_wrong = rng.sample(remaining_misses, 100 - len(pilot_wrong))
    seen_misses = len(group(pilot_ids, False, False)) + len(expansion_wrong)
    supplement_wrong = rng.sample(sorted(set(remaining_misses) - set(expansion_wrong)), 100 - seen_misses)

    pilot = pilot_wrong + rng.sample(group(pilot_ids, True), 16)
    expansion = expansion_wrong + rng.sample(group(outside, True), 16)
    supplement = supplement_wrong + rng.sample(sorted(set(group(outside, True)) - set(expansion)), 4)
    second = rng.sample(pilot, 15) + rng.sample(expansion, 15)
    checker_qa = rng.sample(group(audits, False, True), 10) + rng.sample(group(audits, True, True), 10)
    packets = {
        "pilot": pilot, "expansion": expansion, "miss_supplement": supplement,
        "second_reader": second, "checker_qa": checker_qa,
    }
    for ids in packets.values():
        rng.shuffle(ids)
    return packets


def write_packet(output, name, records):
    write_rows(output / f"{name}.jsonl", records)
    sections = ["# GSM8K draft review", "", "Use the instructions in the review guide. Record one independent decision per draft.", ""]
    for row in records:
        sections.extend([f"## {row['id']}", "", row["question"], "", "~~~text"])
        sections.extend(f"{line['line_id']}  {line['text']}" for line in row["lines"])
        sections.extend(["~~~", ""])
    (output / f"{name}.md").write_text("\n".join(sections), encoding="utf-8")
    with (output / f"{name}_responses.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=RESPONSE_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows({key: row[key] for key in ("id", "draft_sha256")} for row in records)


def run(cache, audit_output, packet_output, hidden=None):
    manifest_path = T1 / "manifest.json"
    readings_path = T1 / "draft_readings.jsonl"
    manifest = json.loads(manifest_path.read_text())
    pilot_manifest = json.loads(PILOT_MANIFEST.read_text())
    cache_hash = sha256(cache)
    scorer_hash = sha256(Path(answers.__file__))
    if manifest["scorer_version"] != answers.SCORER_VERSION or manifest["scorer_source_sha256"] != scorer_hash:
        raise ValueError("The scorer source differs from the frozen T1 v3 manifest")
    if cache_hash != manifest["source_cache_sha256"] or cache_hash[:12] != pilot_manifest["drafts_sha256"]:
        raise ValueError("The draft cache differs from the frozen T1 cache or the shared pilot manifest")
    expected = set(problem_ids("dev"))
    pilot_ids = set(problem_ids("dev", limit=100, subset_seed=0))
    if ids_sha256(list(expected)) != manifest["ids_sha256"] or ids_sha256(list(pilot_ids)) != pilot_manifest["ids_sha256"]:
        raise ValueError("The dev or pilot IDs differ from the committed manifests")

    drafts = indexed(read_rows(cache), expected, "Cache")
    readings = indexed(read_rows(readings_path), expected, "T1 v3 readings")
    audits, blind = {}, {}
    feature_lines = feature_drafts_with_missing_lines = 0
    hidden_summary = check_hidden_states(hidden, drafts) if hidden else {}
    for pid, row in drafts.items():
        audit = audit_draft(row)
        verify_reading(audit, readings[pid])
        audits[pid] = audit
        blind[pid] = blind_draft(row)
        feature_count = len(line_features(row))
        feature_lines += feature_count
        feature_drafts_with_missing_lines += feature_count != len(blind[pid]["lines"])

    sample = review_selection(audits, pilot_ids)
    audit_output.mkdir(parents=True, exist_ok=True)
    packet_output.mkdir(parents=True, exist_ok=True)
    primary = ("pilot", "expansion", "miss_supplement")
    for name in (*primary, "second_reader"):
        write_packet(packet_output, name, [blind[pid] for pid in sample[name]])

    # The audit has checker output and must be kept from first-error readers.
    write_rows(audit_output / "checker_review_input.jsonl", [
        {**blind[pid], "flagged_equations": audits[pid]["wrong_equations"]}
        for pid in sample["checker_qa"]
    ])

    judge_ids = [pid for name in primary for pid in sample[name]]
    random.Random(SEED + 1).shuffle(judge_ids)
    write_rows(packet_output / "judge_input.jsonl", [blind[pid] for pid in judge_ids])
    pilot_set = set(sample["pilot"])
    judge_pilot_ids = [pid for pid in judge_ids if pid in pilot_set]
    write_rows(packet_output / "judge_pilot_requests.jsonl", [
        {"id": pid, "draft_sha256": blind[pid]["draft_sha256"], "input": judge_request(blind[pid])}
        for pid in judge_pilot_ids
    ])
    # Freeze the human prediction-review sample before the first judge response.
    judge_review_ids = random.Random(SEED + 2).sample(judge_pilot_ids, 20)
    write_json(audit_output / "judge_pilot_review_assignment.json", {
        "seed": SEED + 2, "ids": judge_review_ids, "human_review_status": "pending",
    })
    write_rows(audit_output / "draft_checks.jsonl", audits.values())
    write_json(audit_output / "selection.json", {
        "seed": SEED, "judge_order_seed": SEED + 1,
        "packets": {name: [{key: audits[pid][key] for key in ("id", "draft_correct", "flagged_line_ids")}
                           for pid in ids] for name, ids in sample.items()},
    })

    groups = {"all_dev": list(audits.values()), "shared_pilot": [audits[pid] for pid in sorted(pilot_ids)]}
    summary = {
        "rq": "RQ6", "stage": "checker_audit", "score": "checker", "final": False, "split": "dev",
        "scorer_version": answers.SCORER_VERSION,
        "source_sha256": {
            "frozen_dev_cache": cache_hash,
            "t1_manifest": sha256(manifest_path),
            "t1_v3_readings": sha256(readings_path),
            "shared_pilot_manifest": sha256(PILOT_MANIFEST),
            "answers_source": scorer_hash,
            "checker_source": sha256(Path(checker.__file__)),
        },
        "ids_sha256": {"all_dev": manifest["ids_sha256"], "shared_pilot": pilot_manifest["ids_sha256"]},
        "groups": {
            name: {
                "scorer_wrong": tally([row for row in group if not row["draft_correct"]]),
                "scorer_correct": tally([row for row in group if row["draft_correct"]]),
            }
            for name, group in groups.items()
        },
        "packet_counts": {
            name: {
                "total": len(ids),
                "scorer_wrong": sum(not audits[pid]["draft_correct"] for pid in ids),
                "scorer_correct": sum(audits[pid]["draft_correct"] for pid in ids),
                "checker_missed_scorer_wrong": sum(
                    not audits[pid]["draft_correct"] and not audits[pid]["flagged_line_ids"] for pid in ids
                ),
            }
            for name, ids in sample.items()
        },
        "human_review_status": "pending",
        "judge_status": "input_prepared",
    }
    write_json(audit_output / "summary.json", summary)
    write_json(audit_output / "router_feature_check.json", {
        "stage": "feature_contract_check",
        "split": "dev",
        "used_for_fitting": False,
        "frozen_dev_cache_sha256": cache_hash,
        "n_drafts": len(drafts),
        "n_lines_with_token_features": feature_lines,
        "n_drafts_with_missing_line_features": feature_drafts_with_missing_lines,
        "hidden_states_checked": bool(hidden_summary),
        **hidden_summary,
    })


def check_hidden_states(path, drafts):
    merge_path = ROOT / "results/t1_dev_draft_v2/merge_manifest.json"
    merge = json.loads(merge_path.read_text())
    digest = sha256(path)
    if digest != merge["hidden_sha256"]:
        raise ValueError("The dev hidden-state archive differs from the committed T1 merge")
    with np.load(path, allow_pickle=False) as arrays:
        if len(arrays.files) != len(drafts) or set(arrays.files) != drafts.keys():
            raise ValueError("Hidden-state IDs differ from the frozen dev cache")
        count = 0
        shapes = set()
        for pid, row in drafts.items():
            aligned = hidden_for_features(row, line_features(row), arrays[pid])
            count += aligned.shape[0]
            shapes.add((aligned.shape[1], str(aligned.dtype)))
    if len(shapes) != 1:
        raise ValueError("Different feature widths or dtypes in the frozen dev archive")
    width, dtype = shapes.pop()
    return {
        "frozen_dev_hidden_sha256": digest,
        "t1_merge_manifest_sha256": sha256(merge_path),
        "n_lines_with_hidden_states": count,
        "n_drafts_with_hidden_states": len(drafts),
        "hidden_width": width,
        "hidden_dtype": dtype,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True, help="frozen T1 dev drafts.jsonl")
    parser.add_argument("--audit-output", type=Path, default=ROOT / "results/rq6_checker_dev")
    parser.add_argument("--packet-output", type=Path, default=ROOT / "data/labels/rq6")
    parser.add_argument("--hidden", type=Path, help="optional verified T1 dev line_hidden.npz")
    args = parser.parse_args()
    run(args.cache, args.audit_output, args.packet_output, args.hidden)
