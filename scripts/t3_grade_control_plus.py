"""Grade frozen draft/edit pairs with pinned EvalPlus in an offline sandbox."""
from __future__ import annotations

import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import suppress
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


def score_chunked(benchmark, folder, size, outer_memory, checkpoint, *, detach=False):
    """Split only the evaluator work. Keep every frozen case and candidate byte."""
    chunks = folder / "chunks"
    chunks.mkdir()
    cases = (folder / "draft/cases.jsonl").read_text().splitlines(keepends=True)
    samples = {
        arm: {json.loads(line)["task_id"]: line
              for line in (folder / arm / "samples.jsonl").read_text().splitlines(keepends=True)}
        for arm in ("draft", "edit")
    }
    count = (len(cases) + size - 1) // size
    for index in range(count):
        rows = cases[index * size:(index + 1) * size]
        batch = chunks / str(index)
        batch.mkdir()
        (batch / "cases.jsonl").write_text("".join(rows))
        ids = [json.loads(line)["task_id"] for line in rows]
        for arm in samples:
            (batch / f"{arm}.jsonl").write_text("".join(samples[arm][ident] for ident in ids))

    image = (
        modal.Image.debian_slim(python_version="3.11")
        .pip_install(f"evalplus=={EVALPLUS_PACKAGE_VERSION}", "datasets==3.1.0",
                     "transformers==4.46.3", "numpy==2.0.2")
        .add_local_dir(chunks, "/inputs", copy=True)
    )
    app = modal.App(f"guide-t3-{benchmark}-plus-shards")

    checkpoint.mkdir(parents=True, exist_ok=True)

    def batch_score(index):
        prefix = f"/inputs/{index}"
        paths = chunks / str(index)
        inputs = {p.name: digest(p) for p in paths.iterdir()}
        previous = checkpoint / f"batch_{index}.json"
        if previous.exists():
            existing = json.loads(previous.read_text())
            if existing["inputs"] != inputs:
                raise ValueError(f"Existing batch {index} has different frozen inputs")
            return existing["scores"]
        sandbox = modal.Sandbox.create(
            app=app, image=image, runtime="gvisor", block_network=True,
            timeout=1320, cpu=(1, 2), memory=(1024, outer_memory), env={
                "HUMANEVAL_OVERRIDE_PATH": f"{prefix}/cases.jsonl",
                "MBPP_OVERRIDE_PATH": f"{prefix}/cases.jsonl",
                "HF_HUB_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1",
                "EVALPLUS_MAX_MEMORY_BYTES": str(4 * 1024**3),
            },
        )
        try:
            out = {}
            for arm in samples:
                name = f"{prefix}/{arm}"
                run_in_sandbox(sandbox, "python", "-m", "evalplus.evaluate", "--dataset", benchmark,
                               "--samples", f"{name}.jsonl", "--parallel", "1", "--test-details")
                raw = run_in_sandbox(sandbox, "cat", f"{name}_eval_results.json", timeout=20)
                out[arm] = json.loads(raw)["eval"]
            save(previous, {"inputs": inputs, "scores": out})
            print(f"EvalPlus batch {index + 1}/{count} completed.", flush=True)
            return out
        finally:
            with suppress(modal.exception.NotFoundError):
                sandbox.terminate()

    results = {arm: {} for arm in samples}
    failures = []
    with app.run(detach=detach), ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(batch_score, index): index for index in range(count)}
        for future in as_completed(futures):
            try:
                out = future.result()
            except Exception as exc:
                failures.append(f"batch {futures[future]}: {exc!r}")
                print(failures[-1], flush=True)
                continue
            for arm, rows in out.items():
                if results[arm].keys() & rows.keys():
                    raise ValueError("Duplicate EvalPlus task across buckets")
                results[arm].update(rows)
    if failures:
        raise RuntimeError("EvalPlus incomplete: " + "; ".join(failures))
    for arm in samples:
        if results[arm].keys() != samples[arm].keys():
            raise ValueError(f"EvalPlus batch output omitted {arm} tasks")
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
            # Keep statuses and failing-test counts. The failing inputs themselves are reproducible from the
            # pinned EvalPlus release (plus_cases_sha256) and made one HumanEval+ file 1.7M lines long.
            row[arm] = {k: item[k] for k in ("base_status", "plus_status")}
            row[arm].update({f"{k}_count": len(item[k] or []) for k in ("base_fail_tests", "plus_fail_tests")})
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
    parser.add_argument("--t3c-manifest", type=Path)
    parser.add_argument("--shard-size", type=int, help="Split evaluator execution into independent task batches")
    parser.add_argument("--outer-memory-mib", type=int, default=4096,
                        help="Outer sandbox memory envelope for chunked runs, with the evaluator cap fixed at 4 GiB")
    parser.add_argument("--checkpoint", type=Path, help="Write and reuse validated completed EvalPlus batches")
    args = parser.parse_args()
    if args.shard_size is not None and args.shard_size <= 0:
        parser.error("--shard-size must be positive")
    if args.shard_size and (args.checkpoint is None or args.outer_memory_mib < 4096):
        parser.error("A chunked run requires a checkpoint directory and at least 4096 MiB outer memory")
    out = args.run_dir / "plus_summary.json"
    if out.exists():
        raise FileExistsError(f"Plus outcomes already exist at {out}")
    baseline = None
    if args.t3c_manifest:
        from t3c_grade_inputs import baseline_directory, verified_t3c_inputs

        launch, problems, drafts, edits, _ = verified_t3c_inputs(args.run_dir, args.t3c_manifest)
        baseline = json.loads((baseline_directory(launch["benchmark"]) / "plus_summary.json").read_text())
    else:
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
        if baseline is not None and (
            digest(folder / "draft/cases.jsonl") != baseline["plus_cases_sha256"]
            or digest(folder / "draft/samples.jsonl") != baseline["samples_sha256"]["draft"]
        ):
            raise ValueError("EvalPlus cases or draft samples differ from the frozen SpecRef baseline")
        if args.shard_size:
            results = score_chunked(benchmark, folder, args.shard_size, args.outer_memory_mib, args.checkpoint)
        else:
            results = score(benchmark, metadata, folder)
        result = summarize(results, metadata["draft"])
        if baseline is not None:
            reference = {row["id"]: row["draft"] for row in baseline["per_problem"]}
            actual = {row["id"]: row["draft"] for row in result["per_problem"]}
            statuses = ("base_status", "plus_status")
            if actual.keys() != reference.keys() or any(
                (actual[key][status] == "pass") != (reference[key][status] == "pass")
                for key in actual for status in statuses
            ):
                raise ValueError("EvalPlus draft pass outcomes differ from the frozen SpecRef baseline")
            result["draft_diagnostic_differences"] = [
                {"id": key, "baseline": reference[key], "replay": actual[key]}
                for key in sorted(actual) if actual[key] != reference[key]
            ]
        result["evaluation_shard_size"] = args.shard_size
        result["outer_memory_mib"] = args.outer_memory_mib
        result["plus_cases_sha256"] = digest(folder / "draft/cases.jsonl")
        result["samples_sha256"] = {arm: digest(folder / arm / "samples.jsonl") for arm in metadata}
    save(out, result)
    print(json.dumps({k: v for k, v in result.items() if k != "per_problem"}, indent=2))


if __name__ == "__main__":
    main()
