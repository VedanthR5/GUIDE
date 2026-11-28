"""Verify completed T3-C checkpoints for the frozen code graders."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from transformers import AutoTokenizer

from t3c import fingerprint, heldout, make_mask, preflight, read
from guide.code_data import load_code_problems
from guide.code_prompt import code_prompt


def verified_t3c_inputs(run_dir, manifest_path):
    manifest = read(manifest_path)
    launch = read(run_dir / "launch.json")
    if launch["plan_sha256"] != fingerprint(manifest) or manifest != preflight():
        raise ValueError("T3-C grading manifest differs from the frozen launch")
    benchmark = launch["benchmark"]
    settings = manifest["settings"]
    rows, cohort = heldout(benchmark, settings)
    if cohort != manifest["cohorts"][benchmark]:
        raise ValueError("The grading cohort differs from the approved drafts")
    arm, = [arm for arm in manifest["arms"]
            if (arm["policy"], arm["seed"]) == (launch["policy"], launch["seed"])]
    problems = sorted(load_code_problems(benchmark, "test", settings_frozen=True), key=lambda p: p.id)
    if ([p.id for p in problems] != cohort["ids"]
            or any(row["prompt"] != code_prompt(p) for row, p in zip(rows, problems, strict=True))):
        raise ValueError("Grading problems or prompts differ from frozen drafts")
    expected = [run_dir / f"shard_{i:04d}.json" for i in range(len(rows))]
    if set(run_dir.glob("shard_*.json")) != set(expected):
        raise ValueError("Grading requires exactly one completed checkpoint per draft")
    refine = settings["refine"]
    tokenizer = AutoTokenizer.from_pretrained(refine["model"], revision=refine["revision"],
                                              local_files_only=True, trust_remote_code=True)
    edits, evidence = {}, []
    for path, row in zip(expected, rows, strict=True):
        raw = path.read_bytes()
        saved = json.loads(raw)
        edit = saved["edit"]
        if (saved["binding"] != launch or saved["draft_sha256"] != fingerprint(row)
                or edit["id"] != row["id"] or not isinstance(edit["edit"], str)):
            raise ValueError(f"Invalid grading checkpoint: {path}")
        _, strength, counts, _ = make_mask(tokenizer, row, arm)
        expected_strength = None if strength is None else float(strength.sum())
        if (edit["counts"] != counts or edit["mask_strength_sum"] != expected_strength
                or edit["forward_passes"] != min(refine["steps"], counts["hidden"])
                or not 0 <= edit["changed_tokens"] <= counts["hidden"]):
            raise ValueError(f"Checkpoint mask does not replay: {path}")
        edits[edit["id"]] = edit
        evidence.append({"shard": path.name, "sha256": hashlib.sha256(raw).hexdigest()})
    return launch, problems, {row["id"]: row for row in rows}, edits, evidence


def baseline_directory(benchmark):
    return Path("results") / f"t3b_{benchmark}_specref_cut_test"
