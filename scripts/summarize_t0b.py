"""Generate paired-pilot audit tables from cached drafts and refinement artifacts."""

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
STOP = ("eos", "stop_string", "max_tokens")
METHODS = ("boxed", "hash", "phrase", "last_number", "none")


def counts(rows, key, levels):
    observed = Counter(r[key] for r in rows)
    if observed.keys() - set(levels):
        raise ValueError(f"Unknown {key}: {observed.keys() - set(levels)}")
    return {level: observed[level] for level in levels}


def summarize(prompt):
    run = ROOT / "results" / f"t0b_{prompt}_refine_s64"
    cache = ROOT / "cache" / f"gsm8k_dev_t0b_{prompt}"
    path = cache / "drafts.jsonl"
    manifest = json.loads((run / "manifest.json").read_text())
    cfg = manifest["config"]
    if (cfg["data"]["split"], cfg["final"], cfg["draft"]["prompt"], cfg["refine"]["steps"]) != ("dev", False, prompt, 64):
        raise ValueError("Unexpected pilot settings")
    if hashlib.sha256(path.read_bytes()).hexdigest()[:12] != manifest["drafts_sha256"]:
        raise ValueError("Cache differs from the pilot manifest")
    drafts = [json.loads(line) for line in path.read_text().splitlines()]
    edits = [json.loads(line) for line in (run / "per_problem.jsonl").read_text().splitlines()]
    draft_ids = [r["id"] for r in drafts]
    if len(set(draft_ids)) != len(drafts) or set(draft_ids) != {r["id"] for r in edits} or len(drafts) != len(edits):
        raise ValueError("Missing or repeated pilot problem")
    import numpy as np

    keys = ["id", "stop_reason", "extract_method", "extracted_answer", "draft_seconds"]
    with np.load(cache / "line_hidden.npz") as hidden, (run / "draft_audit.csv").open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=[*keys, "kept_tokens", "lines"], lineterminator="\n")
        writer.writeheader()
        for r in drafts:
            tokens, lines = len(r["token_ids"]), len(r["line_spans"])
            if any(len(r[k]) != tokens for k in ("entropy_norm", "top2_gap", "logprob", "token_spans")):
                raise ValueError(f"Token count differs: {r['id']}")
            if hidden[r["id"]].shape[0] != lines or any(not 0 <= a <= b <= len(r["draft"]) for a, b in r["token_spans"]):
                raise ValueError(f"Saved feature alignment differs: {r['id']}")
            writer.writerow({**{k: r[k] for k in keys}, "kept_tokens": tokens, "lines": lines})
    stops = counts(drafts, "stop_reason", STOP)
    metrics = json.loads((run / "metrics.json").read_text())
    summary = {
        "split": "dev", "final": False, "prompt": prompt, "ids_sha256": manifest["ids_sha256"],
        "n": len(drafts), "stop_reason": stops, "truncation_rate": stops["max_tokens"] / len(drafts),
        "draft_extract_method": counts(drafts, "extract_method", METHODS),
        "edit_extract_method": counts(edits, "extract_method", METHODS),
        "draft_seconds_per_problem": mean(r["draft_seconds"] for r in drafts),
        "refine_seconds_per_problem": metrics["seconds_per_problem"],
        **{key: metrics[key] for key in ("a0", "a", "fix_rate", "break_rate", "n_wrong", "n_right", "masked_share")},
    }
    (run / "pilot_summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    return summary, set(draft_ids)


if __name__ == "__main__":
    current, boxed = [summarize(prompt) for prompt in ("current", "boxed")]
    if current[1] != boxed[1]:
        raise ValueError("Prompt arms used different problems")
    for row, _ in (current, boxed):
        print(json.dumps(row))
