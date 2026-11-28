"""Merge the frozen 200-draft train pilot and a drafted extension into one nested router cohort.

Drafts are copied byte for byte (pilot first, then the extension in cohort order) and nothing is
redrafted. Writes the merged cache, its draft config and a generation receipt with the hashes that
scripts/t5_router.py checks before fitting.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from t5_train_cohort import cohort  # noqa: E402

from guide.pipeline import ids_sha256  # noqa: E402


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, required=True)
    parser.add_argument("--pilot", type=Path, required=True, help="frozen pilot cache directory")
    parser.add_argument("--extensions", type=Path, nargs="+", required=True, help="extension cache directories")
    parser.add_argument("--pilot-receipt", type=Path, default=ROOT / "results/rq6_router_train/generation_receipt.json")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()

    pilot_receipt = json.loads(args.pilot_receipt.read_text())
    if sha256(args.pilot / "drafts.jsonl") != pilot_receipt["drafts_sha256"]:
        raise ValueError("Pilot cache differs from its generation receipt")
    sources = [args.pilot, *args.extensions]
    settings = {(d / "draft_settings.json").read_text() for d in sources}
    if len(settings) != 1:
        raise ValueError("Draft settings differ between the pilot and an extension")
    lines, hidden = {}, {}
    for directory in sources:
        for line in (directory / "drafts.jsonl").read_text().splitlines(keepends=True):
            pid = json.loads(line)["id"]
            if pid in lines:
                raise ValueError(f"Duplicate draft {pid}")
            lines[pid] = line
        with np.load(directory / "line_hidden.npz", allow_pickle=False) as archive:
            hidden.update({pid: archive[pid] for pid in archive.files})
    ids = cohort(args.size)
    if set(lines) != set(ids) or set(hidden) != set(ids):
        raise ValueError("Merged drafts or hidden states differ from the nested cohort IDs")
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "draft_settings.json").write_text(settings.pop())
    with (args.out / "drafts.jsonl").open("x") as f:
        f.writelines(lines[pid] for pid in ids)
    np.savez_compressed(args.out / "line_hidden.npz", **{pid: hidden[pid] for pid in ids})
    tag = args.out.name.removeprefix("gsm8k_train_")
    with args.config.open("x") as f:
        f.write("stage: draft\nrun_name: t5_gsm8k_train_cohort{}\nrq: RQ6\nscore: router\ntarget_share: null\n"
                "final: false\n# Merged nested router cohort (scripts/t5_train_merge.py). Never drafted as one run:\n"
                "# the pilot and extension caches were drafted separately with identical settings.\n"
                "data:\n  split: train\n  cache_tag: {}\n  ids: [{}]\n"
                "draft: {{prompt: current, max_new_tokens: 384}}\n"
                "assets: {{model: microsoft/phi-2, revision: 810d367871c1d460086d9f82db8696f2e0a0fcd0}}\n"
                .format(args.size, tag, ", ".join(ids)))
    rows = [json.loads(lines[pid]) for pid in ids]
    receipt = {"rq": "RQ6", "split": "train", "n": len(ids), "ids_sha256": ids_sha256(ids),
               "nested_in": {"pilot_ids_sha256": pilot_receipt["ids_sha256"]},
               "sources": {str(d): sha256(d / "drafts.jsonl") for d in sources},
               "config_sha256": sha256(args.config), "model_revision": pilot_receipt["model_revision"],
               "settings": json.loads((args.out / "draft_settings.json").read_text()),
               "drafts_sha256": sha256(args.out / "drafts.jsonl"), "hidden_sha256": sha256(args.out / "line_hidden.npz"),
               "hidden_width": int(next(iter(hidden.values())).shape[1]),
               "lines": sum(len(r["line_spans"]) for r in rows),
               "draft_correct": sum(int(r.get("draft_correct", 0)) for r in rows)}
    with args.receipt.open("x") as f:
        f.write(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({k: v for k, v in receipt.items() if k != "settings"}, indent=2))


if __name__ == "__main__":
    main()
