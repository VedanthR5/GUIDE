"""Nested T5 router train cohorts: the frozen 200-draft pilot, then a fixed order of the rest.

cohort(N) = the pilot IDs followed by the first N - 200 IDs of a seeded permutation of the
remaining train IDs, so every larger cohort contains every smaller one. Writes the extension
IDs (in drafting order) for the draft config and a receipt with their hashes.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide.data import problem_ids  # noqa: E402
from guide.pipeline import ids_sha256  # noqa: E402

PILOT = {"limit": 200, "subset_seed": 10423}
EXTENSION_SEED = 10423


def extension_order() -> list[str]:
    pilot = set(problem_ids("train", PILOT["limit"], PILOT["subset_seed"]))
    rest = sorted(set(problem_ids("train")) - pilot, key=lambda pid: int(pid.rsplit("-", 1)[1]))
    return [rest[i] for i in np.random.default_rng(EXTENSION_SEED).permutation(len(rest))]


def cohort(size: int) -> list[str]:
    pilot = problem_ids("train", PILOT["limit"], PILOT["subset_seed"])
    if size < len(pilot):
        raise ValueError("Nested cohorts start from the full 200-draft pilot")
    return pilot + extension_order()[: size - len(pilot)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    ids = cohort(args.size)
    extension = ids[PILOT["limit"]:]
    record = {"size": args.size, "pilot": PILOT, "extension_seed": EXTENSION_SEED,
              "ids_sha256": ids_sha256(ids), "extension_ids_sha256": ids_sha256(extension),
              "extension_ids": extension}
    with args.out.open("x") as stream:
        stream.write(json.dumps(record, indent=1) + "\n")
    print(json.dumps({k: v for k, v in record.items() if k != "extension_ids"}))


if __name__ == "__main__":
    main()
