"""Measure fixed-mask geometry on the recorded MBPP-validation continuations, on CPU."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from transformers import AutoTokenizer

from guide.code_data import CODE_REVISIONS, load_code_problems
from guide.code_draft import retain_code_generation
from guide.code_prompt import code_prompt, trim_code_stop
from guide.mask import specref_expand
from guide.refine import MODEL_ID, tokenize_draft


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, required=True)
    parser.add_argument("--llada-revision", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    metadata = json.loads((args.pilot / "pilot_metadata.json").read_text())
    config = metadata["config"]
    if any(config["data"][key] != value for key, value in (("dataset", "mbpp"), ("split", "validation"))):
        raise ValueError("Probe requires the recorded MBPP validation pilot")
    phi = AutoTokenizer.from_pretrained(config["assets"]["model"], revision=config["assets"]["revision"],
                                       local_files_only=True)
    llada = AutoTokenizer.from_pretrained(MODEL_ID, revision=args.llada_revision, trust_remote_code=True,
                                         local_files_only=True)
    problems = {p.id: p for p in load_code_problems("mbpp", "validation")}
    source = args.pilot / "raw_completions.jsonl"
    records = []
    for row in map(json.loads, source.read_text().splitlines()):
        prompt = code_prompt(problems[row["id"]])
        raw, cap = row["completion"], config["draft"]["max_new_tokens"]
        ids = phi.encode(raw, add_special_tokens=False)
        # Saved pilot text has no EOS token. Replay the trimming and token alignment on
        # a re-encoding of those bytes without claiming to recover original model IDs.
        retained = retain_code_generation(phi, [*ids, phi.eos_token_id], cap, prompt)[1]
        if retained != trim_code_stop(raw)[0]:
            raise ValueError(f"Retained text differs on {row['id']}")
        _, _, spans = tokenize_draft(llada, prompt, retained)
        texts = [retained[a:b] for a, b in spans]
        empty = np.zeros(len(spans), dtype=bool)
        counts = {"n_tokens": len(spans),
                  "math_window": int(specref_expand(empty, texts, position_cutoff=None).sum()),
                  "tail": int(specref_expand(empty, texts, math=False).sum()),
                  "union": int(specref_expand(empty, texts).sum())}
        records.append({"id": row["id"], **counts})
    if len(records) != config["data"]["limit"] or len({r["id"] for r in records}) != len(records):
        raise ValueError("Unexpected validation pilot cohort")
    shares = {key: float(np.mean([r[key] / r["n_tokens"] if r["n_tokens"] else 0 for r in records]))
              for key in ("math_window", "tail", "union")}
    report = {"split": "mbpp-validation", "dataset_revision": CODE_REVISIONS["mbpp"],
              "llada_revision": args.llada_revision, "raw_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
              "mean_fixed_shares": shares, "records": records}
    with args.out.open("x") as out:
        json.dump(report, out, indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
