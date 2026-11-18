"""Rescore frozen T1 dev drafts on CPU and check scoring-only markers."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from guide import answers  # noqa: E402
from guide.data import problem_ids  # noqa: E402
from guide.evaluate import bootstrap_ci  # noqa: E402
from guide.pipeline import git_sha  # noqa: E402

V2 = ROOT / "results/t1_dev_draft_v2"
V3 = ROOT / "results/t1_dev_draft_v3"


def rows(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def write_jsonl(path, values):
    path.write_text("".join(json.dumps(value, allow_nan=False) + "\n" for value in values))


def scan_markers(drafts, references, edits):
    groups = {"drafts": drafts, "references": references, "edits": edits}
    return {
        marker: {
            name: {
                "n_scanned": len(items),
                "hits": [
                    {"id": item["id"], "line": item["text"].count("\n", 0, offset) + 1 + marker.startswith("\n"),
                     **({"source": item["source"], "seed": item["seed"]} if "source" in item else {})}
                    for item in items
                    if (offset := item["text"].find(marker)) >= 0
                ],
            }
            for name, items in groups.items()
        }
        for marker in answers.SCORING_STOP_STRINGS[len(answers.STOP_STRINGS):]
    }


def run(cache, reference_train, edit_paths):
    if answers.SCORER_VERSION != "gsm8k-v3":
        raise ValueError("Run the v3 rescore from a checkout with the v3 scorer")
    v2_manifest = json.loads((V2 / "manifest.json").read_text())
    v2_metrics = json.loads((V2 / "metrics.json").read_text())
    cache_hash = sha256(cache)
    if cache_hash != v2_manifest["source_cache_sha256"]:
        raise ValueError("Frozen cache SHA-256 differs from the v2 manifest")
    drafts = rows(cache)
    expected = problem_ids("dev")
    if len(drafts) != len(expected) or {row["id"] for row in drafts} != set(expected):
        raise ValueError("Cache must contain each committed dev ID exactly once")

    # The upstream train file is indexed by the original GSM8K row number.
    # Only the 500 committed dev references are retained or scanned.
    refs = {}
    selected = {int(pid.rsplit("-", 1)[1]): pid for pid in expected}
    with reference_train.open() as stream:
        for i, line in enumerate(stream):
            if i in selected:
                refs[selected[i]] = json.loads(line)
    if refs.keys() != set(expected):
        raise ValueError("Missing dev references")

    edits = []
    edit_hashes = {}
    for path in edit_paths:
        source = path.parent.name
        if source in edit_hashes:
            raise ValueError(f"Duplicate edit source {source}")
        edit_hashes[source] = sha256(path)
        for item in rows(path):
            if item["id"] not in refs:
                raise ValueError(f"Unexpected non-dev record in {source}")
            # T0 smoke rows predate per-seed records.
            seed_edits = item["seed_edits"] if "seed_edits" in item else [{"seed": None, "edited": item["edited"]}]
            edits.extend(dict(id=item["id"], seed=seed["seed"], source=source, text=seed["edited"])
                         for seed in seed_edits)

    readings = []
    changes = []
    for row in drafts:
        pid = row["id"]
        reference = refs[pid]
        gold = answers.gold_answer(reference["answer"])
        if reference["question"] != row["question"] or gold != answers.normalize_number(row["gold"]):
            raise ValueError(f"Dev reference and frozen draft source disagree for {pid}")
        value, method = answers.extract_with_method(row["draft"])
        raw = str(value) if value is not None else None
        correct = int(value is not None and value == gold)
        _, marker = answers.trim_for_scoring(row["draft"])
        reading = dict(id=pid, scorer_version=answers.SCORER_VERSION, extracted_answer=raw,
                       extract_method=method, correct=correct, score_trim_marker=marker,
                       text_sha256=hashlib.sha256(row["draft"].encode()).hexdigest())
        readings.append(reading)
        answer_changed = raw != row["extracted_answer"]
        method_changed = method != row["extract_method"]
        if answer_changed or method_changed:
            changes.append(dict(id=pid, v2_answer=row["extracted_answer"], v3_answer=raw,
                                v2_method=row["extract_method"], v3_method=method,
                                answer_changed=answer_changed, method_changed=method_changed,
                                v2_correct=row["draft_correct"], v3_correct=correct, score_trim_marker=marker))

    marker_scan = scan_markers(
        [dict(id=row["id"], text=row["draft"]) for row in drafts],
        [dict(id=pid, text=ref["answer"]) for pid, ref in refs.items()],
        edits,
    )
    correctness = np.array([r["correct"] for r in readings], dtype=float)
    metrics = {
        **v2_metrics,
        "scorer_version": answers.SCORER_VERSION,
        "a0": float(correctness.mean()),
        "a0_ci95": bootstrap_ci(correctness),
        "extract_method": dict(Counter(row["extract_method"] for row in readings)),
        "v2_a0": v2_metrics["a0"],
        "answer_changes": sum(row["answer_changed"] for row in changes),
        "method_changes": sum(row["method_changed"] for row in changes),
        "correctness_gains": sum(row["v3_correct"] > row["v2_correct"] for row in changes),
        "correctness_losses": sum(row["v3_correct"] < row["v2_correct"] for row in changes),
        "interpretation": "CPU rescoring of frozen dev drafts. Time and stop counts are from the original generation. "
                          "A, F, and B are undefined at the draft stage.",
    }
    config = {**v2_manifest["config"], "run_name": V3.name, "final": False}
    manifest = {
        "config": config,
        "stage": "draft",
        "date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "generation_date": v2_manifest["date"],
        "git_sha": git_sha(),
        "generation_git_sha": v2_manifest["git_sha"],
        "n": len(drafts),
        "seeds": 0,
        "scorer_version": answers.SCORER_VERSION,
        "scorer_source_sha256": sha256(ROOT / "src/guide/answers.py"),
        "ids_sha256": v2_manifest["ids_sha256"],
        "drafts": v2_manifest["drafts"],
        "drafts_sha256": v2_manifest["drafts_sha256"],
        "source_cache_sha256": cache_hash,
        "source_metrics_sha256": sha256(V2 / "metrics.json"),
        "source_manifest_sha256": sha256(V2 / "manifest.json"),
        "reference_train_sha256": sha256(reference_train),
        "edit_source_sha256": edit_hashes,
        "edit_count_by_source": dict(Counter(row["source"] for row in edits)),
        "generation_markers": list(answers.STOP_STRINGS),
        "scoring_markers": list(answers.SCORING_STOP_STRINGS),
    }
    V3.mkdir(exist_ok=True)
    write_jsonl(V3 / "draft_readings.jsonl", readings)
    write_jsonl(V3 / "extraction_changes.jsonl", changes)
    write_json(V3 / "marker_scan.json", marker_scan)
    write_json(V3 / "metrics.json", metrics)
    write_json(V3 / "manifest.json", manifest)
    print(json.dumps(metrics))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True, help="frozen T1 v2 drafts.jsonl")
    parser.add_argument("--reference-train", type=Path, required=True, help="upstream GSM8K train.jsonl")
    parser.add_argument("--edits", type=Path, required=True, nargs="+", help="saved dev per_problem.jsonl files")
    args = parser.parse_args()
    run(args.cache, args.reference_train, args.edits)
