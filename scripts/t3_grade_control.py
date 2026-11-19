"""Verify and grade a frozen held-out SpecRef control under the code harness."""
from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path

import yaml
from t3_grade_validation import add_summary, digest, read_shards

from guide.code_data import CODE_REVISIONS, load_code_problems
from guide.code_execution import DEFAULT_TEST_TIMEOUT, SANDBOX_VERSION
from guide.code_pairs import evaluate_code_pairs
from guide.code_prompt import EXTRACTION_VERSION, code_prompt


def save(path, payload):
    content = json.dumps(payload, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    if path.exists():
        if path.read_text() != content:
            raise ValueError(f"Replay differs from {path}")
    else:
        with path.open("x") as out:
            out.write(content)


def verified_inputs(run_dir):
    import hashlib

    from transformers import AutoTokenizer

    freeze_path = Path("configs/t3_code_freeze.yaml")
    receipt_path = Path("results/t3_code_freeze/validation_masks.json")
    freeze = yaml.safe_load(freeze_path.read_text())
    launch = json.loads((run_dir / "launch.json").read_text())
    cfg = launch["config"]
    benchmark = launch["benchmark"]
    if (
        launch["split"] != "test" or launch["dataset_revision"] != CODE_REVISIONS[benchmark]
        or launch["freeze_config_sha256"] != digest(freeze_path)
        or launch["mask_receipt_sha256"] != digest(receipt_path)
        or cfg["draft"] != freeze["draft"] or cfg["refine"] != freeze["refine"]
        or cfg["mask"] != freeze["policies"]["specref"]["mask"]
        or cfg["assets"] != {"phi2": freeze["draft"]["revision"], "llada": freeze["refine"]["revision"]}
        or freeze["evaluation"]["base"] != SANDBOX_VERSION
        or freeze["evaluation"]["per_test_timeout_seconds"] != DEFAULT_TEST_TIMEOUT
        or freeze["evaluation"]["worker_python"] != platform.python_version()
        or freeze["draft"]["extraction"] != EXTRACTION_VERSION
    ):
        raise ValueError("Held-out inputs differ from the committed freeze")
    problems = sorted(load_code_problems(benchmark, "test", settings_frozen=True), key=lambda p: p.id)
    prompts = [{"id": p.id, "prompt": code_prompt(p)} for p in problems]
    if (launch["ids"] != [p.id for p in problems]
            or launch["prompts_sha256"] != hashlib.sha256(json.dumps(prompts).encode()).hexdigest()):
        raise ValueError("Held-out problem IDs or prompts differ from launch")
    llada = AutoTokenizer.from_pretrained(freeze["refine"]["model"], revision=cfg["assets"]["llada"],
                                           local_files_only=True, trust_remote_code=True)
    phi = AutoTokenizer.from_pretrained(freeze["draft"]["model"], revision=cfg["assets"]["phi2"],
                                         local_files_only=True)
    drafts, edits, evidence = read_shards(run_dir, cfg, problems, llada, phi)
    return launch, problems, drafts, edits, evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    run_dir = args.run_dir
    launch, problems, drafts, edits, evidence = verified_inputs(run_dir)
    result = evaluate_code_pairs(problems, {key: d["draft"] for key, d in drafts.items()},
                                 {key: e["edit"] for key, e in edits.items()})
    outcomes = add_summary(result, drafts, edits)
    canonical_path = run_dir / "canonical.json"
    canonical = json.loads(canonical_path.read_text())
    if [row["id"] for row in canonical["rows"]] != launch["ids"]:
        raise ValueError("Canonical check did not cover the frozen cohort")
    result.update(benchmark=launch["benchmark"], split="test", score_suite="base",
                  launch_sha256=digest(run_dir / "launch.json"), canonical_sha256=digest(canonical_path),
                  canonical_passed=canonical["correct"], shards=evidence, human_spot_check="pending")
    save(run_dir / "base_summary.json", result)
    save(run_dir / "base_outcomes.json", outcomes)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
