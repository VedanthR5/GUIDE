"""Bind a proposed MBPP-only T3-D freeze to the measured validation run."""
from __future__ import annotations

import math
from pathlib import Path

import yaml
from t3_freeze_code import sha
from t3_grade_control import save
from t3c import fingerprint, read
from t3d_validation import staged_inputs


def main():
    path = Path("configs/t3d_mbpp_test.yaml")
    config = yaml.safe_load(path.read_text())
    manifest_path = Path(config["source_manifest"])
    validation_path = Path(config["source_validation"])
    directory = validation_path.parent
    staged = staged_inputs(Path("configs/t3d_validation.yaml"), validation_path)
    validation = staged["plan"]
    result = read(directory / "refinement.json")
    grading = read(directory / "grading.json")
    manifest = read(manifest_path)
    cohort = manifest["cohorts"]["mbpp"]
    if (config["data"] != {"dataset": "mbpp", "split": "test", "limit": len(cohort["ids"])}
            or config["targets"] != validation["config"]["targets"]
            or config["seed"] != validation["config"]["seed"]
            or result["staged_sha256"] != fingerprint(staged)
            or set(grading["comparisons"]) != set(config["targets"])):
        raise ValueError("T3-D freeze differs from the validation targets or frozen MBPP cohort")
    records = result["per_problem"]
    if len(records) != len(validation["per_problem"]):
        raise ValueError("T3-D validation results are incomplete")

    decode_seconds = sum(row["decode_seconds"] for row in records)
    heldout_seconds = decode_seconds / len(records) * len(cohort["ids"])
    # Half as much additional decode time plus five minutes for startup, rounded up to 15 minutes.
    reserved_seconds = 900 * math.ceil((1.5 * heldout_seconds + 300) / 900)
    paths = (path, manifest_path, validation_path, directory / "refinement.json", directory / "grading.json",
             Path("scripts/t3d_freeze.py"), Path("scripts/t3d_preflight.py"), Path("scripts/t3d_validation.py"),
             Path("src/guide/code_statement_mask.py"), Path(config["source_freeze"]))
    packet = {
        "config": config, "sources_sha256": {str(source): sha(source) for source in paths},
        "cohort": cohort, "settings": manifest["settings"], "validation_worker_seconds": result["worker_seconds"],
        "validation_decode_seconds": decode_seconds, "estimated_test_decode_seconds": heldout_seconds,
        "proposed_heldout_gpu_seconds": reserved_seconds,
        "prior_heldout_evidence": ["T3-B SpecRef control", "T3-C code masking comparison"],
    }
    out = Path("results/t3d_mbpp_test_freeze/manifest.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    save(out, packet)
    print(f"{out}: {heldout_seconds:.1f} estimated decode seconds, {reserved_seconds} seconds proposed allowance")


if __name__ == "__main__":
    main()
