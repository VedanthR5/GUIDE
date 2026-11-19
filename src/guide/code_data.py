"""Pinned benchmark data for the code harness."""
from __future__ import annotations

import ast
from dataclasses import dataclass

from .data import HF_IDS

CODE_REVISIONS = {
    "mbpp": "4bb6404fdc6cacfda99d4ac4205087b89d32030c",
    "humaneval": "7dce6050a7d6d172f3cc5c32aa97f52fa1a2e544",
}
CODE_SPLIT_SIZES = {("mbpp", "validation"): 90, ("mbpp", "test"): 500, ("humaneval", "test"): 164}
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


@dataclass(frozen=True)
class CodeProblem:
    id: str
    dataset: str
    entry_point: str
    prefix: str
    canonical: str
    tests: tuple[str, ...]
    setup: str = ""
    challenge_tests: tuple[str, ...] = ()


def _normalize(source: str) -> str:
    return source.replace("\r\n", "\n").replace("\r", "\n")


def mbpp_problem(row: dict) -> CodeProblem:
    """Use the base assertion list to identify the function under test."""
    problem_id = f"Mbpp/{row['task_id']}"
    canonical = _normalize(row["code"])
    tests = tuple(_normalize(test) for test in row["test_list"])
    names = {node.id for node in ast.walk(ast.parse("\n".join(tests))) if isinstance(node, ast.Name)}
    functions = [node for node in ast.parse(canonical).body if isinstance(node, FUNCTIONS) and node.name in names]
    if len(functions) != 1:
        raise ValueError(f"{problem_id} needs one function referenced by its tests, found {[fn.name for fn in functions]}")
    function = functions[0]
    signature = f"def {function.name}({ast.unparse(function.args)}):"
    if isinstance(function, ast.AsyncFunctionDef):
        signature = f"async {signature}"
    description = "\n".join(f"# {line}" for line in row["text"].strip().splitlines())
    return CodeProblem(problem_id, "mbpp", function.name, f"{description}\n{signature}\n", canonical, tests,
                       _normalize(row["test_setup_code"]),
                       tuple(_normalize(test) for test in row["challenge_test_list"]))


def humaneval_problem(row: dict) -> CodeProblem:
    """Retain the upstream prefix and check(candidate) suite."""
    prefix = _normalize(row["prompt"])
    return CodeProblem(row["task_id"], "humaneval", row["entry_point"], prefix,
                       prefix + _normalize(row["canonical_solution"]), (_normalize(row["test"]),))


def load_code_problems(dataset: str, split: str, *, settings_frozen: bool = False) -> list[CodeProblem]:
    """Load exactly one official split. Held-out access requires the post-freeze workflow."""
    key = (dataset, split)
    if key not in CODE_SPLIT_SIZES:
        raise ValueError(f"Unsupported benchmark split: {dataset}/{split}")
    if split == "test" and not settings_frozen:
        raise ValueError("Record the code settings freeze before loading a held-out split")

    from datasets import load_dataset

    repository, config = HF_IDS[dataset]
    rows = load_dataset(repository, config, split=split, revision=CODE_REVISIONS[dataset], streaming=True)
    normalize = mbpp_problem if dataset == "mbpp" else humaneval_problem
    problems = [normalize(row) for row in rows]
    if len(problems) != CODE_SPLIT_SIZES[key] or len({problem.id for problem in problems}) != len(problems):
        raise ValueError(f"Unexpected count or duplicate problem IDs in {dataset}/{split}")
    return problems
