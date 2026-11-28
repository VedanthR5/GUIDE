"""Compare RQ6 error finders on the frozen adjudicated human reference.

Two steps, run in order:

  calibrate  Fix each scoring finder's cutoffs on dev calibration drafts outside every human packet,
             using only scorer-correct status and the finder's own scores. No human labels are read.
  evaluate   Score checker, entropy, judge and any router on the frozen reference, with the cutoffs
             from the committed calibration file. Writes public aggregates and private per-draft rows.

A scoring finder (entropy, router) flags lines whose score exceeds the cutoff. Its decision is the
first flagged line. Top-1 variants flag only the highest-scoring line and always fire.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from t5_evaluate import judge_for_packet, prediction_bytes
from t5_prepare import T1, read_rows, sha256

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide.finder_eval import human_reference  # noqa: E402
from guide.finder_metrics import calibrate_threshold, localization_metrics, paired_exact, threshold_flags  # noqa: E402
from guide.finding import ERROR_TYPES, audit_draft, blind_draft  # noqa: E402
from guide.pipeline import ids_sha256  # noqa: E402
from guide.router_data import line_features  # noqa: E402

PACKETS = ROOT / "data/labels/rq6"
HELD_OUT = ("pilot", "expansion", "miss_supplement", "second_reader")
CHECKER_REVIEW = ROOT / "results/rq6_checker_dev/checker_review_input.jsonl"
TARGET_RATES = (0.10, 0.25)


def frozen_drafts(path):
    if sha256(path) != json.loads((T1 / "manifest.json").read_text())["source_cache_sha256"]:
        raise ValueError("RQ6 comparisons require the frozen T1 dev drafts")
    return {row["id"]: row for row in read_rows(path)}


def calibration_ids(drafts):
    held = {row["id"] for name in HELD_OUT for row in read_rows(PACKETS / f"{name}.jsonl")}
    held |= {row["id"] for row in read_rows(CHECKER_REVIEW)}
    return sorted(set(drafts) - held)


def router_scores(paths, drafts):
    """name -> id -> [(line_id, probability)] from t5_router.py predict-dev outputs."""
    scores = {}
    for spec in paths or []:
        name, _, path = spec.partition("=")
        rows = {row["id"]: row for row in read_rows(Path(path))}
        if rows.keys() != drafts.keys():
            raise ValueError(f"Router predictions {name} must cover every frozen dev draft")
        scores[name] = {pid: [(p["line_id"], p["probability"]) for p in row["line_predictions"]]
                        for pid, row in rows.items()}
        scores[name]["_sha256"] = sha256(Path(path))
    return scores


def entropy_scores(row):
    return [(line["line_id"], line["entropy_max"]) for line in line_features(row)]


def calibrate(args):
    drafts = frozen_drafts(args.cache)
    ids = calibration_ids(drafts)
    correct = [pid for pid in ids if audit_draft(drafts[pid])["draft_correct"]]
    finders = {"entropy": {pid: entropy_scores(drafts[pid]) for pid in correct}}
    routers = router_scores(args.router, drafts)
    for name, by_id in routers.items():
        finders[name] = {pid: by_id[pid] for pid in correct}
    thresholds = {}
    for name, by_id in finders.items():
        maxima = [max((score for _, score in by_id[pid]), default=float("-inf")) for pid in correct]
        thresholds[name] = {f"{rate:.2f}": calibrate_threshold(maxima, rate) for rate in TARGET_RATES}
    return {
        "rq": "RQ6",
        "purpose": "Operating cutoffs fixed before reading any human evaluation label",
        "rule": ("Smallest observed cutoff at which at most the target share of scorer-correct calibration "
                 "drafts have any line scoring above it"),
        "target_rates": list(TARGET_RATES),
        "frozen_dev_cache_sha256": sha256(args.cache),
        "calibration_ids_sha256": ids_sha256(ids),
        "n_calibration_drafts": len(ids),
        "n_scorer_correct_calibration_drafts": len(correct),
        "excluded_packets": [*HELD_OUT, "rq6_checker_dev/checker_review_input"],
        "router_prediction_sha256": {name: by_id["_sha256"] for name, by_id in routers.items()},
        "thresholds": thresholds,
    }


def reference(args, packets):
    manifest = json.loads(args.reference_manifest.read_text())
    labels = {}
    for path in args.reference:
        if sha256(path) != manifest["sha256"][path.name]:
            raise ValueError(f"{path} differs from the frozen reference manifest")
        for row in read_rows(path):
            if row["id"] in labels:
                raise ValueError(f"Duplicate reference ID {row['id']}")
            labels[row["id"]] = row
    if labels.keys() - packets.keys():
        raise ValueError("Reference rows must belong to the human packets")
    # Readers judged the reasoning; the reconciliation records where a defensible draft was scored
    # wrong only because the scorer read a different number (extraction-only), or where the reader
    # and scorer agree but the benchmark answer differs.
    reconciliation = json.loads(args.reconciliation.read_text())
    if reconciliation["human_manifest_sha256"] != sha256(args.reference_manifest):
        raise ValueError("Extraction reconciliation was made for a different frozen reference")
    flags = {}
    for case in reconciliation["cases"]:
        label = labels[case["id"]]
        if label["status"] != case["human_reasoning_status"]:
            raise ValueError(f"Reconciliation disagrees with the reference for {case['id']}")
        if case["classification"] == "extraction_only":
            labels[case["id"]] = {**label, "status": "extraction_only"}
        flags[case["id"]] = case["classification"]
    return labels, manifest, flags


def evaluate(args):
    drafts = frozen_drafts(args.cache)
    calibration = json.loads(args.calibration.read_text())
    if calibration["frozen_dev_cache_sha256"] != sha256(args.cache):
        raise ValueError("Calibration used a different dev cache")
    packets, cohort = {}, {}
    for name in ("pilot", "expansion", "miss_supplement"):
        for row in read_rows(PACKETS / f"{name}.jsonl"):
            packets[row["id"]], cohort[row["id"]] = row, name
    labels, manifest, reconciled = reference(args, packets)
    routers = router_scores(args.router, drafts)
    for name, by_id in routers.items():
        if calibration["router_prediction_sha256"].get(name) != by_id["_sha256"]:
            raise ValueError(f"Router {name} was not calibrated on these exact predictions")

    prompt_sha = sha256(PACKETS / "judge_prompt.txt")
    receipt_digest = prediction_bytes(args.judge_dir, args.judge_receipt)
    cases = []
    for pid, label in sorted(labels.items()):
        row, packet = drafts[pid], packets[pid]
        if blind_draft(row) != packet:
            raise ValueError(f"Packet text or spans differ from the frozen draft for {pid}")
        gold = human_reference(packet, label, "human_adjudicated")
        gold["dependent_line_ids"] = label["dependent_line_ids"] if label.get("dependencies_reviewed") else None
        audit = audit_draft(row)
        if gold["status"] == "no_error" and not audit["draft_correct"] and pid not in reconciled:
            raise ValueError(f"Human-clean but scorer-wrong draft {pid} lacks an extraction reconciliation")
        checker = audit["scoring_prefix_flagged_line_ids"]
        predictions = {"checker": list(checker)}
        scored = {"entropy": entropy_scores(row), **{name: by_id[pid] for name, by_id in routers.items()}}
        for name, scores in scored.items():
            top = max(scores, key=lambda item: item[1], default=None)  # earliest line on ties
            predictions[f"{name}_top1"] = [top[0]] if top else []
            for rate, cutoff in calibration["thresholds"][name].items():
                predictions[f"{name}@{rate}"] = threshold_flags(scores, cutoff)
        judged = judge_for_packet(args.judge_dir, packet, prompt_sha)
        predictions["judge"] = None
        if judged:
            decision = judged[0]
            predictions["judge"] = [decision["line_id"]] if decision["status"] == "localized" else []
        cases.append({
            "id": pid, "cohort": cohort[pid], "gold": gold, "lines": [line["line_id"] for line in packet["lines"]],
            "scorer_correct": audit["draft_correct"], "checker_missed": not checker,
            "reconciliation": reconciled.get(pid), "predictions": predictions,
        })

    methods = sorted({name for case in cases for name in case["predictions"]})
    strata = {
        "all": cases,
        "pilot": [c for c in cases if c["cohort"] == "pilot"],
        "expansion": [c for c in cases if c["cohort"] == "expansion"],
        "scorer_wrong": [c for c in cases if not c["scorer_correct"]],
        "scorer_correct": [c for c in cases if c["scorer_correct"]],
        "checker_missed": [c for c in cases if c["checker_missed"]],
        **{f"error_type:{kind}": [c for c in cases if c["gold"]["error_type"] == kind] for kind in sorted(ERROR_TYPES)},
    }
    judge_cases = [c for c in cases if c["predictions"]["judge"] is not None]
    pairs = [(a, b) for a in methods for b in methods if a < b]

    # Robustness: the same finder outputs scored against the second reader's independent labels.
    second = None
    if args.second_reader:
        locked = manifest["locked_inputs"]["second_reader"]["sha256"]
        if sha256(args.second_reader) != locked:
            raise ValueError("Second-reader labels differ from the locked input in the reference manifest")
        by_id = {c["id"]: c for c in cases}
        alt = []
        for row in read_rows(args.second_reader):
            if row["id"] not in by_id:
                continue
            gold = human_reference(packets[row["id"]], row, "human_independent")
            alt.append({**by_id[row["id"]], "gold": gold})
        second = {
            "n": len(alt),
            "methods": {m: localization_metrics(alt, m) for m in methods},
            "reference_vs_second_reader_status": sum(
                by_id[c["id"]]["gold"]["status"] == c["gold"]["status"] for c in alt),
        }
    summary = {
        "rq": "RQ6",
        "stage": "finder_comparison",
        "split": "dev",
        "final": False,
        "reference": {
            "provenance": "human_adjudicated", "freeze_date": manifest["freeze_date"],
            "files_sha256": {path.name: sha256(path) for path in args.reference},
            "ids_sha256": ids_sha256(list(labels)),
            "counts_by_status": {s: sum(c["gold"]["status"] == s for c in cases)
                                 for s in ("localized", "no_error", "unlocalizable", "extraction_only")},
            "reconciliation_sha256": sha256(args.reconciliation),
            "clean_with_benchmark_disagreement": sum(
                c["reconciliation"] == "human_benchmark_disagreement" for c in cases),
        },
        "frozen_dev_cache_sha256": sha256(args.cache),
        "calibration_sha256": sha256(args.calibration),
        "judge": {"receipt_prediction_payload_sha256": receipt_digest, "n_predictions": len(judge_cases)},
        "router_prediction_sha256": {name: by_id["_sha256"] for name, by_id in routers.items()},
        "decision_rule": "first flagged line in draft order; top-1 flags only the highest-scoring line",
        "strata": {
            name: {"n": len(group), "methods": {m: localization_metrics(group, m) for m in methods}}
            for name, group in strata.items()
        },
        "second_reader_reference": second,
        "paired_exact_first_on_judge_drafts": [paired_exact(judge_cases, a, b) for a, b in pairs],
        "paired_exact_first_all": [paired_exact(cases, a, b) for a, b in pairs if "judge" not in (a, b)],
    }
    return summary, cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    cal = commands.add_parser("calibrate")
    cal.add_argument("--cache", type=Path, required=True, help="frozen T1 dev drafts.jsonl")
    cal.add_argument("--router", action="append", help="name=path to t5_router.py predict-dev output")
    cal.add_argument("--out", type=Path, required=True)
    ev = commands.add_parser("evaluate")
    ev.add_argument("--cache", type=Path, required=True)
    ev.add_argument("--calibration", type=Path, required=True)
    ev.add_argument("--reference", type=Path, nargs="+", required=True, help="frozen pilot.jsonl expansion.jsonl")
    ev.add_argument("--reference-manifest", type=Path, required=True)
    ev.add_argument("--reconciliation", type=Path, required=True, help="frozen extraction reconciliation JSON")
    ev.add_argument("--second-reader", type=Path, help="locked second-reader labels, for a robustness check")
    ev.add_argument("--judge-dir", type=Path, required=True, help="private per-ID judge records")
    ev.add_argument("--judge-receipt", type=Path, default=ROOT / "results/rq6_judge_pilot_dev/receipt.json")
    ev.add_argument("--router", action="append")
    ev.add_argument("--out", type=Path, required=True, help="public aggregate summary.json")
    ev.add_argument("--private-cases", type=Path, required=True, help="per-draft rows, kept out of git")
    args = parser.parse_args()
    if args.command == "calibrate":
        result = calibrate(args)
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write("\n")
        return
    summary, cases = evaluate(args)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(summary, stream, indent=2, allow_nan=False)
        stream.write("\n")
    with args.private_cases.open("x", encoding="utf-8") as stream:
        for case in cases:
            stream.write(json.dumps(case) + "\n")


if __name__ == "__main__":
    main()
