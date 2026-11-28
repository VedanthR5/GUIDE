"""Prepare router training labels for the T5 GSM8K train draft pilot.

  receipt  Bind a downloaded train cache to the frozen Phi-2 revision, settings and cohort.
  audit    Count drafts, lines and label classes before any human review. Nothing is fitted.
  packet   Write the blank arithmetic-verification packet: every non-dependent checker flag.
  ingest   Turn one reviewer's completed sheet into human_verified positives for t5_router.py.

The packet shows only the question and numbered draft text, never the answer key or the score.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from t5_prepare import read_rows, sha256

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide import answers, checker  # noqa: E402
from guide.config import load_config  # noqa: E402
from guide.finding import blind_draft  # noqa: E402
from guide.pipeline import ids_sha256, run_ids  # noqa: E402
from guide.router_data import arithmetic_candidates, arithmetic_review_records, qualified_training_labels  # noqa: E402

T1_MERGE = ROOT / "results/t1_dev_draft_v2/merge_manifest.json"
T1_RUNTIME = ROOT / "results/t1_test_draft/manifest.json"
COLUMNS = ["id", "draft_sha256", "line_id", "verdict", "rationale"]


def load_cohort(config_path, cache_dir):
    config = load_config(config_path)
    if config["stage"] != "draft" or config["data"]["split"] != "train":
        raise ValueError("Select the train-only draft configuration")
    drafts = read_rows(cache_dir / "drafts.jsonl")
    ids = [row["id"] for row in drafts]
    if len(set(ids)) != len(ids) or set(ids) != set(run_ids(config)):
        raise ValueError("Train cache does not exactly match the configured cohort")
    return config, drafts


def receipt(args):
    config, drafts = load_cohort(args.config, args.cache_dir)
    settings = json.loads((args.cache_dir / "draft_settings.json").read_text())
    prepared = json.loads(args.prepared.read_text())
    revision = json.loads(T1_RUNTIME.read_text())["model_revision"]
    if settings != json.loads(T1_MERGE.read_text())["settings"]:
        raise ValueError("Train draft settings differ from the frozen T1 settings")
    if not prepared["revision"] == config["assets"]["revision"] == revision:
        raise ValueError("Prepared Phi-2 snapshot differs from the frozen T1 revision")
    import numpy as np

    with np.load(args.cache_dir / "line_hidden.npz", allow_pickle=False) as hidden:
        if set(hidden.files) != {row["id"] for row in drafts}:
            raise ValueError("Hidden-state archive and drafts cover different IDs")
        shapes = {pid: hidden[pid].shape for pid in hidden.files}
    for row in drafts:
        if shapes[row["id"]] != (len(row["line_spans"]), 2560):
            raise ValueError(f"Hidden-state shape disagrees with line spans for {row['id']}")
    return {
        "rq": "RQ6",
        "split": "train",
        "config_sha256": sha256(args.config),
        "n": len(drafts),
        "ids_sha256": ids_sha256([row["id"] for row in drafts]),
        "model_revision": prepared["revision"],
        "settings": settings,
        "drafts_sha256": sha256(args.cache_dir / "drafts.jsonl"),
        "hidden_sha256": sha256(args.cache_dir / "line_hidden.npz"),
        "hidden_width": 2560,
        "lines": sum(len(row["line_spans"]) for row in drafts),
        "modal_app": args.app_id,
        "stop_reasons": dict(Counter(row["stop_reason"] for row in drafts)),
    }


def audit(args):
    _, drafts = load_cohort(args.config, args.cache_dir)
    totals = Counter()
    for row in drafts:
        text, _ = answers.trim_for_scoring(row["draft"])
        extracted, _ = answers.extract_with_method(row["draft"])
        correct = extracted is not None and extracted == answers.normalize_number(row["gold"])
        report = checker.check(text, row["question"])
        candidates = arithmetic_candidates(row)
        reviewable = [c for c in candidates if not c["dependent"]]
        # Upper bound on positives: every reviewable flag confirmed.
        labels = qualified_training_labels(row, {c["line_id"] for c in reviewable})
        kind = "correct" if correct else "wrong"
        totals[f"drafts_{kind}"] += 1
        totals[f"lines_{kind}"] += len(report.lines)
        totals[f"flag_candidates_{kind}"] += len(reviewable)
        totals[f"dependent_flags_{kind}"] += len(candidates) - len(reviewable)
        totals[f"drafts_with_candidate_{kind}"] += bool(reviewable)
        totals[f"negatives_full_{kind}"] += sum(1 for v in labels.values() if v == (0, 1.0))
        totals[f"negatives_half_{kind}"] += sum(1 for v in labels.values() if v == (0, 0.5))
        totals[f"unlabeled_lines_{kind}"] += len(report.lines) - len(labels)
        totals["scorer_wrong_without_flag"] += (not correct) and not candidates
    return {
        "rq": "RQ6",
        "purpose": "Training class coverage before human verification of checker flags",
        "drafts_sha256": sha256(args.cache_dir / "drafts.jsonl"),
        "n_drafts": len(drafts),
        "counts": dict(sorted(totals.items())),
        "note": ("flag_candidates are checker flags awaiting human verification. Positives can only come "
                 "from verified candidates, so they bound the arithmetic positives from above. "
                 "Wrong drafts without any flag have no arithmetic positive under the protocol."),
    }


def packet(args):
    _, drafts = load_cohort(args.config, args.cache_dir)
    blocks, rows = [], []
    for row in drafts:
        reviewable = [c for c in arithmetic_candidates(row) if not c["dependent"]]
        if not reviewable:
            continue
        shown = blind_draft(row)
        lines = "\n".join(f"- **{line['line_id']}** {line['text']}" for line in shown["lines"])
        checks = "\n".join(
            f"- **{c['line_id']}**: " + "; ".join(
                f"`{eq['text']}` states {eq['stated']}, recomputed {eq['computed']}" for eq in c["equations"])
            for c in reviewable)
        blocks.append(f"## {row['id']}\n\n**Question** {row['question']}\n\n{lines}\n\n**Checker flags**\n\n{checks}\n")
        rows += [{"id": row["id"], "draft_sha256": shown["draft_sha256"], "line_id": c["line_id"],
                  "verdict": "", "rationale": ""} for c in reviewable]
    header = (
        "# T5 router training: arithmetic flag verification\n\n"
        "Each flag below is a line where the arithmetic checker recomputed an equation and got a different "
        "number. Decide whether the line really contains an arithmetic mistake as written. Use "
        "`arithmetic_error` for a genuine wrong result, `not_an_error` for a parsing artifact, an allowed "
        "rounding, a list number or other formatting, and `unsure` when you cannot tell. Give a short "
        "rationale for every row. Judge only the arithmetic of the flagged line, not the rest of the "
        "reasoning. The packet omits the answer key and the draft's score on purpose.\n\n"
        f"{len(rows)} flags in {len(blocks)} drafts. Record verdicts in the matching CSV.\n\n"
    )
    args.out_md.write_text(header + "\n".join(blocks), encoding="utf-8")
    with args.out_csv.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return {"flags": len(rows), "drafts": len(blocks)}


def ingest(args):
    _, drafts = load_cohort(args.config, args.cache_dir)
    with args.responses.open(newline="", encoding="utf-8") as stream:
        reviews = list(csv.DictReader(stream))
    records = arithmetic_review_records(drafts, reviews, reviewer=args.reviewer)
    with args.out.open("x", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record) + "\n")
    verdicts = Counter(review["verdict"] for review in reviews)
    return {"responses_sha256": sha256(args.responses), "reviewer": args.reviewer, "verdicts": dict(verdicts),
            "accepted_positives": len(records), "out_sha256": sha256(args.out)}


def provisional(args):
    """Diagnostic only: every reviewable flag as an unreviewed positive, clearly marked as such."""
    _, drafts = load_cohort(args.config, args.cache_dir)
    rows = []
    for row in drafts:
        digest = hashlib.sha256(row["draft"].encode("utf-8")).hexdigest()
        for c in arithmetic_candidates(row):
            if c["dependent"]:
                continue
            rows.append({
                "id": row["id"], "draft_sha256": digest, "line_id": c["line_id"], "error_type": "arithmetic",
                "verification": "unreviewed_checker_flag", "reviewer": "none (not reviewed by a person)",
                "rationale": "; ".join(f"{eq['text']} recomputed {eq['computed']}" for eq in c["equations"]),
                "equations": c["equations"],
            })
    with args.out.open("x", encoding="utf-8") as stream:
        for record in rows:
            stream.write(json.dumps(record) + "\n")
    return {"unreviewed_positives": len(rows), "out_sha256": sha256(args.out)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/draft_gsm8k_train.yaml")
    parser.add_argument("--cache-dir", type=Path, required=True, help="downloaded train draft cache directory")
    commands = parser.add_subparsers(dest="command", required=True)
    rec = commands.add_parser("receipt")
    rec.add_argument("--prepared", type=Path, required=True, help="t1_assets/prepared.json from the Modal volume")
    rec.add_argument("--app-id", required=True)
    rec.add_argument("--out", type=Path, required=True)
    aud = commands.add_parser("audit")
    aud.add_argument("--out", type=Path, required=True)
    pac = commands.add_parser("packet")
    pac.add_argument("--out-md", type=Path, required=True)
    pac.add_argument("--out-csv", type=Path, required=True)
    ing = commands.add_parser("ingest")
    ing.add_argument("--responses", type=Path, required=True)
    ing.add_argument("--reviewer", required=True)
    ing.add_argument("--out", type=Path, required=True)
    pro = commands.add_parser("provisional", help="diagnostic: unreviewed flags, never for the protocol router")
    pro.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    commands_by_name = {"receipt": receipt, "audit": audit, "packet": packet, "ingest": ingest,
                        "provisional": provisional}
    result = commands_by_name[args.command](args)
    if args.command in ("receipt", "audit"):
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
