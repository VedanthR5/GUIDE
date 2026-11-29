"""Stage, execute and grade the prepared T3-D validation masks."""
from __future__ import annotations

import argparse
import platform
from pathlib import Path

import numpy as np
import yaml
from t3c import fingerprint, read, write_atomic
from t3_grade_control import save

from guide.pipeline import problem_seed
from guide.refine import infill, tokenize_draft


def staged_inputs(config, plan_path):
    from t3d_preflight import build

    regenerated, drafts, freeze = build(config, include_drafts=True)
    plan = read(plan_path)
    # JSON round-trip converts in-memory unit tuples to the saved list representation.
    if fingerprint(regenerated) != fingerprint(plan):
        raise ValueError("T3-D validation plan differs from the archived-input replay")
    return {"plan": plan, "drafts": drafts, "refine": freeze["refine"]}


def refine_validation(staged, destination, tokenizer, model, persist):
    plan, refine = staged["plan"], staged["refine"]
    rows = staged["drafts"]
    if fingerprint(rows) != plan["drafts_sha256"]:
        raise ValueError("T3-D staged draft hash mismatch")
    directory = destination / fingerprint(staged)
    directory.mkdir(parents=True, exist_ok=True)
    records = []
    for index, (row, planned) in enumerate(zip(rows, plan["per_problem"], strict=True)):
        if row["id"] != planned["id"]:
            raise ValueError("T3-D staged IDs differ")
        path = directory / f"{index:03d}.json"
        if path.exists():
            record = read(path)
            if record["id"] != row["id"] or record["source_sha256"] != fingerprint([row, planned]):
                raise ValueError(f"Invalid T3-D checkpoint {path}")
        else:
            record = refine_one(row, planned, refine, plan["config"]["seed"], tokenizer, model)
            write_atomic(path, record)
            if (index + 1) % 8 == 0:
                persist()
        records.append(record)
    persist()
    return records


def refine_one(row, planned, refine, run_seed, tokenizer, model):
    import time

    _, tokens, _ = tokenize_draft(tokenizer, row["prompt"], row["draft"])
    if len(tokens) != planned["tokens"]:
        raise ValueError(f"T3-D tokenizer differs on {row['id']}")
    seed = problem_seed(run_seed, row["id"])
    cache, outputs = {}, {}
    for target, masks in planned["targets"].items():
        for policy in ("statement", "entropy"):
            positions = tuple(masks[policy])
            if len(positions) != masks["actual"] or positions != tuple(sorted(set(positions))) or any(
                i < 0 or i >= len(tokens) for i in positions
            ):
                raise ValueError(f"Invalid {target} {policy} mask for {row['id']}")
            if positions not in cache:
                started = time.monotonic()
                stats = {"check_visible": True, "changed_tokens": 0}
                edited = row["draft"]
                if positions:
                    hide = np.zeros(len(tokens), dtype=bool)
                    hide[list(positions)] = True
                    edited = infill(model, tokenizer, row["prompt"], edited, hide, refine["steps"],
                                    temperature=refine["temperature"], seed=seed, stats=stats)
                    if stats["visible_verified"] + len(positions) != len(tokens):
                        raise ValueError(f"Visible-token check failed for {row['id']}")
                cache[positions] = {"edit": edited, "passes": stats.get("passes", 0),
                                    "changed_tokens": stats["changed_tokens"],
                                    "seconds": time.monotonic() - started}
            outputs[f"{target}_{policy}"] = {**cache[positions], "hidden": len(positions)}
    return {"id": row["id"], "source_sha256": fingerprint([row, planned]), "arms": outputs,
            "distinct_nonempty_masks": sum(bool(key) for key in cache),
            "passes": sum(item["passes"] for item in cache.values()),
            "decode_seconds": sum(item["seconds"] for key, item in cache.items() if key)}


def grade(staged, result):
    from guide.code_data import load_code_problems
    from guide.code_execution import DEFAULT_TEST_TIMEOUT, SANDBOX_VERSION
    from guide.code_pairs import evaluate_code_pairs
    from guide.evaluate import bootstrap_ci, mcnemar_exact

    plan = staged["plan"]
    freeze = yaml.safe_load(Path(plan["config"]["source_freeze"]).read_text())
    evaluation = freeze["evaluation"]
    if (evaluation["worker_python"] != platform.python_version()
            or evaluation["base"] != SANDBOX_VERSION or evaluation["per_test_timeout_seconds"] != DEFAULT_TEST_TIMEOUT):
        raise ValueError("T3-D grading runtime differs from the frozen harness")
    if result["staged_sha256"] != fingerprint(staged):
        raise ValueError("T3-D validation results differ from the staged inputs")
    drafts, records = staged["drafts"], result["per_problem"]
    if len(records) != len(drafts) or any(
        record["id"] != draft["id"] or record["source_sha256"] != fingerprint([draft, planned])
        for record, draft, planned in zip(records, drafts, plan["per_problem"], strict=True)
    ):
        raise ValueError("T3-D validation result coverage differs from the plan")
    if (sum(row["distinct_nonempty_masks"] for row in records) != plan["distinct_nonempty_masks"]
            or sum(row["passes"] for row in records) != plan["planned_forward_passes"]):
        raise ValueError("T3-D execution mask or forward-pass total does not replay")
    problems = sorted(load_code_problems("mbpp", "validation"), key=lambda p: p.id)
    original = {row["id"]: row["draft"] for row in drafts}
    grades = {}
    for arm in records[0]["arms"]:
        edited = {row["id"]: row["arms"][arm]["edit"] for row in records}
        graded = evaluate_code_pairs(problems, original, edited)
        grades[arm] = graded

    comparisons = {}
    for target in plan["config"]["targets"]:
        stmt = grades[f"{target}_statement"]["per_problem"]
        entropy = grades[f"{target}_entropy"]["per_problem"]
        before = np.array([row["draft"]["correct"] for row in stmt], dtype=bool)
        if before.tolist() != [row["draft"]["correct"] for row in entropy]:
            raise ValueError("T3-D validation draft verdicts differ across arms")
        a, b = (np.array([row["edit"]["correct"] for row in arm], dtype=int) for arm in (stmt, entropy))
        differences = b[before] - a[before]
        comparisons[target] = {
            "statement_breaks": int((1 - a[before]).sum()), "entropy_breaks": int((1 - b[before]).sum()),
            "initially_passing": int(before.sum()), "break_rate_delta": float(differences.mean()) if len(differences) else None,
            "paired_ci95": bootstrap_ci(differences) if len(differences) else None,
            "mcnemar_on_initially_passing": mcnemar_exact(b[before], a[before]),
        }
    return {"final": False, "comparisons": comparisons, "grades": grades}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/t3d_validation.yaml"))
    parser.add_argument("--plan", type=Path, default=Path("results/t3d_validation/mask_plan.json"))
    args = parser.parse_args()
    staged = staged_inputs(args.config, args.plan)
    directory = args.plan.parent
    graded = grade(staged, read(directory / "refinement.json"))
    save(directory / "grading.json", graded)
    print(graded["comparisons"])


if __name__ == "__main__":
    main()
