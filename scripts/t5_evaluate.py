"""Evaluate frozen GSM8K RQ6 finders after independent human labels are locked.

For the pilot, pass --cohort pilot --human-labels pilot_locked.jsonl and the
sealed --judge-private-dir. Use --human-provenance human_independent only for
a single-reader preliminary evaluation. Omit --judge-private-dir for a
checker/entropy evaluation, or add --judge-receipt to bind the complete pilot
predictions to the committed execution receipt.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from t5_prepare import T1, read_rows, sha256
from t5_review import load_unique

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide.finder_eval import HUMAN_PROVENANCE, compare_finders, human_reference, judge_prediction  # noqa: E402
from guide.finding import audit_draft, blind_draft, verify_reading  # noqa: E402
from guide.pipeline import ids_sha256  # noqa: E402
from guide.router_data import line_features  # noqa: E402

PACKETS = ROOT / "data/labels/rq6"
PRIMARY = ("pilot", "expansion", "miss_supplement")


def prediction_bytes(directory, receipt_path):
    """Bind the exact prediction files to the frozen pilot's execution receipt."""
    receipt = json.loads(receipt_path.read_text())
    input_path = PACKETS / "judge_pilot_requests.jsonl"
    inputs = read_rows(input_path)
    sources = {
        "requests_sha256": input_path,
        "prompt_sha256": PACKETS / "judge_prompt.txt",
        "schema_sha256": PACKETS / "judge_output.schema.json",
    }
    if receipt["validated_predictions"] != len(inputs) or any(
        receipt[key] != sha256(path) for key, path in sources.items()
    ):
        raise ValueError("Judge receipt differs from the frozen pilot inputs")
    digest = hashlib.sha256()
    for row in inputs:
        digest.update((directory / (row["id"] + ".json")).read_bytes())
    if digest.hexdigest() != receipt["predictions_sha256_in_request_order"]:
        raise ValueError("Judge prediction bytes differ from the execution receipt")
    return digest.hexdigest()


def judge_for_packet(directory, packet, expected_prompt_sha):
    if directory is None:
        return None
    path = directory / (packet["id"] + ".json")
    if not path.exists():
        return None
    record = json.loads(path.read_text())
    if record.get("prompt_sha256") != expected_prompt_sha:
        raise ValueError(f"Judge used a different prompt for {packet['id']}")
    settings = {key: record.get(key) for key in ("model_requested", "reasoning_effort")}
    events = record.get("event_item_types")
    if not settings["model_requested"] or not isinstance(events, list) or set(events) - {"reasoning", "agent_message"}:
        raise ValueError(f"Missing model metadata or unexpected judge events for {packet['id']}")
    return judge_prediction(packet, record), settings, sha256(path)


def run(args):
    manifest = json.loads((T1 / "manifest.json").read_text())
    cache_sha = sha256(args.cache)
    if cache_sha != manifest["source_cache_sha256"]:
        raise ValueError("RQ6 requires the frozen T1 dev cache")
    cohort_names = PRIMARY if args.cohort == "primary" else (args.cohort,)
    packets = load_unique([PACKETS / f"{name}.jsonl" for name in cohort_names])
    labels = load_unique(args.human_labels)
    if not labels or labels.keys() - packets.keys():
        raise ValueError("Human labels must be nonempty and belong to the selected packet")
    if not args.allow_incomplete and labels.keys() != packets.keys():
        raise ValueError("Lock all human labels for the selected packet before evaluation")

    drafts = {row["id"]: row for row in read_rows(args.cache) if row["id"] in labels}
    readings = {row["id"]: row for row in read_rows(T1 / "draft_readings.jsonl") if row["id"] in labels}
    if drafts.keys() != labels.keys() or readings.keys() != labels.keys():
        raise ValueError("Human labels must join to the frozen drafts and v3 readings")
    prompt_sha = sha256(PACKETS / "judge_prompt.txt")
    receipt_sha = prediction_bytes(args.judge_private_dir, args.judge_receipt) if args.judge_receipt else None
    methods = ["checker", "entropy_top1"]
    if args.entropy_threshold is not None:
        methods.append("entropy_threshold")
    if args.judge_private_dir is not None:
        methods.append("judge")

    cases = []
    judge_settings, judge_hashes = None, {}
    for pid, label in labels.items():
        row, packet = drafts[pid], packets[pid]
        if blind_draft(row) != packet:
            raise ValueError(f"Packet text or spans differ from the frozen draft for {pid}")
        gold = human_reference(packet, label, args.human_provenance)
        audit = audit_draft(row)
        verify_reading(audit, readings[pid])
        if gold["status"] == "extraction_only" and audit["draft_correct"]:
            raise ValueError(f"Extraction-only adjudication requires a wrong endpoint score for {pid}")

        # Use the exact same displayed prefix and line IDs for all finders.
        checker_lines = audit["scoring_prefix_flagged_line_ids"]
        peak = max(line_features(row), key=lambda line: line["entropy_max"], default=None)
        case = {
            "id": pid, "gold": gold, "checker_lines": checker_lines, "scorer_correct": audit["draft_correct"],
            "predictions": {
                "checker": {"line_id": next(iter(checker_lines), None)},
                "entropy_top1": {"line_id": peak["line_id"] if peak else None},
            },
        }
        if args.entropy_threshold is not None:
            case["predictions"]["entropy_threshold"] = {
                "line_id": peak["line_id"] if peak and peak["entropy_max"] > args.entropy_threshold else None,
            }
        if args.judge_private_dir is not None:
            result = judge_for_packet(args.judge_private_dir, packet, prompt_sha)
            if result:
                decision, settings, record_sha = result
                if judge_settings is not None and settings != judge_settings:
                    raise ValueError("Judge predictions mix model or reasoning settings")
                judge_settings = settings
                judge_hashes[pid] = record_sha
            else:
                decision = None
            case["predictions"]["judge"] = decision
        cases.append(case)

    report = compare_finders(cases, tuple(methods))
    if args.judge_private_dir is not None and report["n_common"] == 0:
        raise ValueError("No reviewed draft has a valid judge prediction")
    if not args.allow_incomplete and report["n_common"] != len(packets):
        raise ValueError("Some reviewed drafts lack predictions; supply all rows or use --allow-incomplete")
    metadata = {
        "rq": "RQ6",
        "cohort": args.cohort,
        "human_provenance": args.human_provenance,
        "status": "complete" if report["n_common"] == len(packets) else "partial",
        "n_planned": len(packets),
        "cohort_ids_sha256": ids_sha256(list(packets)),
        "common_ids_sha256": ids_sha256([case["id"] for case in cases if all(
            case["predictions"][method] is not None for method in methods
        )]),
        "frozen_dev_cache_sha256": cache_sha,
        "human_label_files_sha256": [sha256(path) for path in args.human_labels],
        "checker_pick": "first flagged line within the displayed scoring prefix",
        "entropy_pick": "largest per-line maximum token entropy, earliest line on ties",
        "entropy_threshold": args.entropy_threshold,
        "entropy_threshold_provenance": args.calibration_note,
        "judge": {
            "settings": judge_settings, "prompt_sha256": prompt_sha,
            "receipt_prediction_payload_sha256": receipt_sha, "record_sha256_by_id": judge_hashes,
        } if args.judge_private_dir else None,
        "interpretation": (
            "Exact first-line recall uses localized human errors. False alarms use human no_error cases. "
            "Extraction-only, scorer-correct flags and human-unlocalizable cases are counted separately. "
            "Entropy top-1 always proposes a line when features exist; it is a ranking baseline. "
            "The expansion and supplement oversample checker misses, so pooled rates are sample-conditional."
        ),
    }
    if args.human_agreement is not None:
        agreement = json.loads(args.human_agreement.read_text())
        metadata["independent_human_agreement"] = {
            "summary_sha256": sha256(args.human_agreement),
            **{key: value for key, value in agreement.items() if key.startswith("n_")},
        }
    return {**metadata, **report}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True, help="frozen T1 dev drafts.jsonl")
    parser.add_argument("--cohort", choices=(*PRIMARY, "primary"), default="pilot")
    parser.add_argument("--human-labels", type=Path, nargs="+", required=True)
    parser.add_argument("--human-provenance", choices=tuple(HUMAN_PROVENANCE), default="human_adjudicated")
    parser.add_argument("--human-agreement", type=Path, help="optional result from t5_review.py agreement")
    parser.add_argument("--judge-private-dir", type=Path)
    parser.add_argument("--judge-receipt", type=Path, help="optional completed blind pilot execution receipt")
    parser.add_argument("--entropy-threshold", type=float, help="externally frozen threshold between 0 and 1")
    parser.add_argument("--calibration-note", help="source for the independently selected entropy threshold")
    parser.add_argument("--allow-incomplete", action="store_true", help="mark an incomplete comparison as partial")
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args()
    if options.judge_receipt and (not options.judge_private_dir or options.cohort != "pilot"):
        parser.error("--judge-receipt requires --judge-private-dir and --cohort pilot")
    if options.entropy_threshold is not None and (
        not 0 <= options.entropy_threshold <= 1 or not options.calibration_note
    ):
        parser.error("--entropy-threshold requires a value in [0, 1] and --calibration-note")
    answer = run(options)
    with options.out.open("x", encoding="utf-8") as stream:
        json.dump(answer, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
