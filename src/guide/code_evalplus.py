"""Load versioned EvalPlus cases and export the same base drafts for stricter scoring."""
from __future__ import annotations

import gzip
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.request import urlopen

from .code_data import CodeProblem

EVALPLUS_PACKAGE_VERSION = "0.3.1"
EVALPLUS_RELEASES = {
    "humaneval": ("HumanEvalPlus", "v0.1.10", 164, "HUMANEVAL_OVERRIDE_PATH"),
    "mbpp": ("MbppPlus", "v0.2.0", 378, "MBPP_OVERRIDE_PATH"),
}


def load_evalplus_tasks(benchmark: str, *, settings_frozen: bool = False) -> dict[str, dict]:
    """Load raw base/plus inputs. EvalPlus itself applies its dataset-specific oracles."""
    if not settings_frozen:
        raise ValueError("Record the code settings freeze before loading EvalPlus cases")
    dataset, version, size, _ = EVALPLUS_RELEASES[benchmark]
    url = f"https://github.com/evalplus/{dataset.lower()}_release/releases/download/{version}/{dataset}.jsonl.gz"
    with urlopen(url, timeout=30) as response, gzip.GzipFile(fileobj=response) as archive:
        rows = [json.loads(line) for line in archive if line.strip()]
    tasks = {row["task_id"]: row for row in rows}
    if len(rows) != size or len(tasks) != size:
        raise ValueError(f"Unexpected task count or duplicate ID in {dataset} {version}")
    for task_id, task in tasks.items():
        if not {"entry_point", "base_input", "plus_input", "atol", "prompt", "contract",
                "canonical_solution"}.issubset(task):
            raise ValueError(f"Incomplete EvalPlus task: {task_id}")
    return tasks


def evalplus_samples(
    base_problems: Sequence[CodeProblem],
    tasks: Mapping[str, dict],
    solutions: Mapping[str, str | None],
) -> list[dict[str, str]]:
    """Use the base/plus ID intersection and keep parse failures in that denominator."""
    samples = []
    for problem in base_problems:
        if problem.id not in tasks:
            continue
        if tasks[problem.id]["entry_point"] != problem.entry_point:
            raise ValueError(f"EvalPlus entry point differs for {problem.id}")
        if problem.id not in solutions:
            raise ValueError(f"EvalPlus sample is missing for {problem.id}")
        source = solutions[problem.id]
        if source is None:
            source = (f"def {problem.entry_point}(*args, **kwargs):\n"
                      "    raise RuntimeError('GUIDE extraction failed')\n")
        samples.append({"task_id": problem.id, "solution": source})
    return samples


def write_evalplus_bundle(
    out: Path,
    base_problems: Sequence[CodeProblem],
    tasks: Mapping[str, dict],
    solutions: Mapping[str, str | None],
) -> dict:
    """Write aligned sample and task files for an offline, isolated EvalPlus installation."""
    if len({problem.dataset for problem in base_problems}) != 1:
        raise ValueError("Provide one base benchmark at a time")
    samples = evalplus_samples(base_problems, tasks, solutions)
    if not samples:
        raise ValueError("No overlapping task IDs for EvalPlus")
    benchmark = base_problems[0].dataset
    dataset, version, _, override = EVALPLUS_RELEASES[benchmark]
    metadata = {
        "suite": dataset,
        "release": version,
        "evaluator": EVALPLUS_PACKAGE_VERSION,
        "base_split_count": len(base_problems),
        "release_count": len(tasks),
        "overlap_count": len(samples),
        "dataset_override_env": override,
    }
    out.mkdir(parents=True)
    (out / "samples.jsonl").write_text("".join(json.dumps(sample) + "\n" for sample in samples), encoding="utf-8")
    (out / "cases.jsonl").write_text("".join(json.dumps(tasks[sample["task_id"]]) + "\n" for sample in samples),
                                    encoding="utf-8")
    (out / "suite.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata
