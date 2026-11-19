"""Record sandboxed canonical checks and optional MBPP validation completions."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import statistics
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from guide import code_data, code_execution, code_prompt
from guide.code_data import load_code_problems
from guide.code_execution import DEFAULT_TEST_TIMEOUT, SANDBOX_VERSION, evaluate_code
from guide.code_prompt import CODE_STOP_MARKERS, PROMPT_VERSION, extract_completion, trim_code_stop


def load_completions(path: Path, valid_ids: set[str]) -> dict[str, dict]:
    completions = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        problem_id, completion = row["id"], row["completion"]
        if problem_id not in valid_ids or problem_id in completions or not isinstance(completion, str):
            raise ValueError(f"Invalid or duplicate MBPP validation completion: {problem_id}")
        completions[problem_id] = row
    if not completions:
        raise ValueError("The completion file is empty")
    return completions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--completions", type=Path, help="MBPP validation JSONL with id and raw completion")
    parser.add_argument("--phi2-tokenizer-revision", help="Cached Phi-2 tokenizer revision to count retained tokens")
    args = parser.parse_args()
    tokenizer = None
    if args.phi2_tokenizer_revision:
        if not args.completions:
            parser.error("--phi2-tokenizer-revision requires --completions")
        from transformers import AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained("microsoft/phi-2", revision=args.phi2_tokenizer_revision,
                                                  local_files_only=True)

    problems = load_code_problems("mbpp", "validation")
    ids = {problem.id for problem in problems}
    completions = load_completions(args.completions, ids) if args.completions else {}
    rows = []
    retained_outputs = {}
    for problem in problems:
        canonical = evaluate_code(problem, problem.canonical)
        row = {"id": problem.id, "canonical": asdict(canonical)}
        if problem.id in completions:
            raw = completions[problem.id]
            completion = raw["completion"]
            extraction = extract_completion(problem, completion)
            retained, marker = trim_code_stop(completion)
            record = {"shape": extraction.shape, "stop_marker": marker,
                      "generated_tokens": raw.get("generated_tokens"), "generation_stop": raw.get("generation_stop")}
            if tokenizer:
                retained_outputs[problem.id] = retained
            row["completion"] = record
            if extraction.source is not None:
                row["completion"]["outcome"] = asdict(evaluate_code(problem, extraction.source))
        rows.append(row)

    if tokenizer:
        for row in rows:
            if row["id"] in retained_outputs:
                retained = retained_outputs[row["id"]]
                row["completion"]["retained_tokens"] = len(tokenizer.encode(retained, add_special_tokens=False))

    modules = [code_data, code_execution, code_prompt]
    paths = [Path(module.__file__) for module in modules]
    paths.append(Path(code_execution.__file__).with_name("_code_worker.py"))
    passed = sum(row["canonical"]["status"] == "pass" for row in rows)
    summary = {
        "benchmark": "mbpp",
        "config": "full",
        "split": "validation",
        "suite": "base",
        "final": False,
        "revision": code_data.CODE_REVISIONS["mbpp"],
        "sandbox": SANDBOX_VERSION,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "test_timeout_seconds": DEFAULT_TEST_TIMEOUT,
        "prompt": PROMPT_VERSION,
        "candidate_stop_markers": CODE_STOP_MARKERS,
        "code_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths},
        "checked": len(rows),
        "passed": passed,
        "canonical_status": dict(Counter(row["canonical"]["status"] for row in rows)),
        "canonical_test_status": dict(Counter(case["status"] for row in rows for case in row["canonical"]["tests"])),
        "completion_count": len(completions),
        "completion_shapes": dict(Counter(row["completion"]["shape"] for row in rows if "completion" in row)),
    }
    if args.completions:
        records = [row["completion"] for row in rows if "completion" in row]
        summary["extraction_version"] = code_prompt.EXTRACTION_VERSION
        summary["generation_stops"] = dict(Counter(record["generation_stop"] for record in records))
        summary["matched_stop_markers"] = dict(Counter(record["stop_marker"] or "none" for record in records))
        summary["completion_test_status"] = dict(Counter(record.get("outcome", {}).get("status", "not_extracted")
                                                         for record in records))
        if tokenizer:
            token_counts = [record["retained_tokens"] for record in records]
            summary["tokenizer_revision"] = args.phi2_tokenizer_revision
            summary["retained_tokens"] = {"min": min(token_counts), "median": statistics.median(token_counts),
                                          "max": max(token_counts)}
        summary["completions_sha256"] = hashlib.sha256(args.completions.read_bytes()).hexdigest()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "canonical_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    with (args.out / "validation_outcomes.jsonl").open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
