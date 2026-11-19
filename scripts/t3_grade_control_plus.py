"""Grade frozen draft/edit pairs with pinned EvalPlus in an offline sandbox."""
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

import modal
import numpy as np
from t3_grade_control import digest, save, verified_inputs

from guide.code_evalplus import EVALPLUS_PACKAGE_VERSION, load_evalplus_tasks, write_evalplus_bundle
from guide.code_prompt import extract_completion
from guide.evaluate import bootstrap_ci, check_eq1, fix_break, mcnemar_exact


def run_in_sandbox(sandbox, *command, timeout=600):
    process = sandbox.exec(*command, timeout=timeout)
    stdout, stderr = process.stdout.read(), process.stderr.read()
    if process.wait() != 0:
        raise RuntimeError(f"EvalPlus command failed: {stdout[-1600:]} {stderr[-1600:]}")
    return stdout


def score(benchmark, bundles, folder):
    image = (
        modal.Image.debian_slim(python_version="3.11")
        .pip_install(f"evalplus=={EVALPLUS_PACKAGE_VERSION}", "datasets==3.1.0",
                     "transformers==4.46.3", "numpy==2.0.2")
        .add_local_dir(folder, "/inputs", copy=True)
    )
    app = modal.App(f"guide-t3-{benchmark}-plus")
    results = {}
    with app.run():
        sandbox = modal.Sandbox.create(
            app=app, image=image, runtime="gvisor", block_network=True,
            timeout=1320, cpu=(1, 2), memory=(1024, 4096), env={
                "HUMANEVAL_OVERRIDE_PATH": "/inputs/draft/cases.jsonl",
                "MBPP_OVERRIDE_PATH": "/inputs/draft/cases.jsonl",
                "HF_HUB_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1",
            },
        )
        try:
            for arm in bundles:
                path = f"/inputs/{arm}/samples"
                run_in_sandbox(sandbox, "python", "-m", "evalplus.evaluate", "--dataset", benchmark,
                               "--samples", f"{path}.jsonl", "--parallel", "1", "--test-details")
                result = json.loads(run_in_sandbox(sandbox, "cat", f"{path}_eval_results.json", timeout=20))
                results[arm] = result["eval"]
        finally:
            sandbox.terminate()
    return results


def summarize(results, arm_metadata):
    ids = sorted(results["draft"])
    if set(ids) != results["edit"].keys() or len(ids) != arm_metadata["overlap_count"]:
        raise ValueError("EvalPlus arms do not cover the same benchmark overlap")
    rows = []
    before, after = [], []
    for ident in ids:
        row = {"id": ident}
        for arm in ("draft", "edit"):
            (item,) = results[arm][ident]
            row[arm] = {k: item[k] for k in ("base_status", "plus_status", "base_fail_tests", "plus_fail_tests")}
        before.append(all(row["draft"][key] == "pass" for key in ("base_status", "plus_status")))
        after.append(all(row["edit"][key] == "pass" for key in ("base_status", "plus_status")))
        rows.append(row)
    a, b = np.array(before, dtype=int), np.array(after, dtype=int)
    metrics = fix_break(a, b)
    if not check_eq1(metrics):
        raise ValueError("EvalPlus paired outcomes violate Eq. 1")
    return {"metadata": arm_metadata, "score_suite": "plus", "runtime": "gvisor", "network_access": False,
            "metrics": {key: value if np.isfinite(value) else None for key, value in metrics.as_dict().items()},
            "paired_delta_ci95": bootstrap_ci(b - a), "mcnemar": mcnemar_exact(a, b), "per_problem": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    out = args.run_dir / "plus_summary.json"
    if out.exists():
        raise FileExistsError(f"Plus outcomes already exist at {out}")
    launch, problems, drafts, edits, _ = verified_inputs(args.run_dir)
    benchmark = launch["benchmark"]
    tasks = load_evalplus_tasks(benchmark, settings_frozen=True)
    mismatched = [{"id": p.id, "base_entry_point": p.entry_point, "plus_entry_point": tasks[p.id]["entry_point"]}
                  for p in problems if p.id in tasks and p.entry_point != tasks[p.id]["entry_point"]]
    incompatible = {row["id"] for row in mismatched}
    comparable_tasks = {ident: task for ident, task in tasks.items() if ident not in incompatible}
    with tempfile.TemporaryDirectory(prefix="guide-t3-plus-") as temp:
        folder = Path(temp)
        metadata = {}
        for arm, samples, key in (("draft", drafts, "draft"), ("edit", edits, "edit")):
            solutions = {p.id: extract_completion(p, samples[p.id][key]).source for p in problems}
            metadata[arm] = write_evalplus_bundle(folder / arm, problems, comparable_tasks, solutions)
            metadata[arm].update(release_count=len(tasks), entry_point_mismatches=mismatched,
                                 id_overlap_count=metadata[arm]["overlap_count"] + len(mismatched))
        if metadata["draft"] != metadata["edit"] or digest(folder / "draft/cases.jsonl") != digest(folder / "edit/cases.jsonl"):
            raise ValueError("EvalPlus test inputs differ across the two arms")
        results = score(benchmark, metadata, folder)
        result = summarize(results, metadata["draft"])
        result["plus_cases_sha256"] = digest(folder / "draft/cases.jsonl")
        result["samples_sha256"] = {arm: digest(folder / arm / "samples.jsonl") for arm in metadata}
    save(out, result)
    print(json.dumps({k: v for k, v in result.items() if k != "per_problem"}, indent=2))


if __name__ == "__main__":
    main()
