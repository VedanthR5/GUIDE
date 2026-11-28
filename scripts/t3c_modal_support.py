"""Checkpoint a frozen T3-C Modal run."""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from t3c import fingerprint, make_mask, read, write_atomic

from guide.refine import infill


def work_items(manifest, cohorts, destination):
    plan = fingerprint(manifest)
    for benchmark, rows in cohorts.items():
        expected = manifest["cohorts"][benchmark]
        if fingerprint(rows) != expected["drafts_sha256"] or [row["id"] for row in rows] != expected["ids"]:
            raise ValueError(f"Staged drafts differ from the freeze for {benchmark}")
        for arm in manifest["arms"]:
            policy, seed = arm["policy"], arm["seed"]
            directory = destination / f"t3c_{benchmark}_{policy}_s{seed}"
            directory.mkdir(parents=True, exist_ok=True)
            binding = {"plan_sha256": plan, "benchmark": benchmark, "policy": policy,
                       "seed": seed, "platform": "modal", "gpu": "L40S"}
            launch = directory / "launch.json"
            if launch.exists():
                if read(launch) != binding:
                    raise ValueError(f"Incompatible launch: {launch}")
            else:
                write_atomic(launch, binding)
            for index, row in enumerate(rows):
                path = directory / f"shard_{index:04d}.json"
                draft_hash = fingerprint(row)
                if path.exists():
                    saved = read(path)
                    if (saved["binding"] != binding or saved["draft_sha256"] != draft_hash
                            or saved["edit"]["id"] != row["id"]):
                        raise ValueError(f"Incompatible checkpoint: {path}")
                else:
                    yield path, row, arm, binding, draft_hash


def complete_item(item, refiner, tokenizer, refine):
    path, row, arm, binding, draft_hash = item
    tick = time.monotonic()
    hide, strength, counts, seed = make_mask(tokenizer, row, arm)
    stats = {"check_visible": True, "changed_tokens": 0}
    edited = row["draft"]
    if hide.any():
        edited = infill(refiner, tokenizer, row["prompt"], edited, hide, refine["steps"], strength,
                        temperature=refine["temperature"], seed=seed, stats=stats)
        if stats["visible_verified"] + counts["hidden"] != counts["tokens"]:
            raise ValueError(f"Visible-token verification failed on {row['id']}")
    edit = {"id": row["id"], "edit": edited, "counts": counts,
            "forward_passes": stats.get("passes", 0), "changed_tokens": stats["changed_tokens"],
            "refine_seconds": time.monotonic() - tick,
            "mask_strength_sum": None if strength is None else float(strength.sum())}
    write_atomic(path, {"binding": binding, "draft_sha256": draft_hash, "edit": edit})


def collect(volume, source, target):
    names = [entry.path.lstrip("/") for entry in volume.iterdir(source, recursive=True)
             if entry.path.endswith(".json")]

    def copy_checkpoint(name):
        relative = Path(name).relative_to(source)
        data = b"".join(volume.read_file(name))
        path = target / relative
        if path.exists():
            if path.read_bytes() != data:
                raise ValueError(f"Collected output differs from {path}")
            return
        payload = json.loads(data)
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(path, payload)

    with ThreadPoolExecutor(max_workers=8) as workers:
        list(workers.map(copy_checkpoint, names))
