"""Grade the sealed T3-D MBPP run and report matched-count comparisons."""
from __future__ import annotations

import argparse
import platform
from collections import Counter
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory

import numpy as np
from t3_grade_control import digest, save
from t3c import fingerprint, read
from t3d_heldout import BASELINE, FREEZE, materialize

from guide.code_data import load_code_problems
from guide.code_execution import DEFAULT_TEST_TIMEOUT, SANDBOX_VERSION, evaluate_code
from guide.code_prompt import extract_completion
from guide.evaluate import bootstrap_ci, fix_break, mcnemar_exact

DIRECTORY = Path("results/t3d_mbpp_test")
ARMS = ("specref_statement", "specref_entropy", "topk_statement", "topk_entropy")


def verified():
    staged = materialize()
    result = read(DIRECTORY / "refinement.json")
    if result["staged_sha256"] != fingerprint(staged):
        raise ValueError("Held-out grading input differs from the sealed masks")
    rows = staged["drafts"]
    for planned, row, item in zip(staged["per_problem"], rows, result["per_problem"], strict=True):
        if item["id"] != row["id"] or item["source_sha256"] != fingerprint([row, planned]):
            raise ValueError(f"Wrong held-out output for {row['id']}")
        for target, masks in planned["targets"].items():
            for method in ("statement", "entropy"):
                edit = item["arms"][f"{target}_{method}"]
                if (edit["hidden"] != len(masks[method])
                        or edit["passes"] != min(staged["refine"]["steps"], len(masks[method]))
                        or not isinstance(edit["edit"], str)):
                    raise ValueError(f"Incorrect mask trace for {row['id']}")
            if any(not masks[m] for m in ("statement", "entropy")) and any(
                item["arms"][f"{target}_{m}"]["edit"] != row["draft"] for m in ("statement", "entropy")
            ):
                raise ValueError(f"Zero-mask output changed on {row['id']}")
    problems = sorted(load_code_problems("mbpp", "test", settings_frozen=True), key=lambda p: p.id)
    if [p.id for p in problems] != [row["id"] for row in rows]:
        raise ValueError("MBPP grader IDs differ from the sealed masks")
    return problems, rows, result["per_problem"]


def syntax(problem, text):
    extracted = extract_completion(problem, text)
    compiled = False
    if extracted.source is not None:
        try:
            compile(extracted.source, "<submission>", "exec", dont_inherit=True)
        except (SyntaxError, ValueError):
            pass
        else:
            compiled = True
    return extracted, {"shape": extracted.shape, "parse_success": extracted.source is not None,
                       "compile_success": compiled, "extraction_failed": extracted.source is None}


def base():
    evaluation = read(FREEZE)["settings"]["evaluation"]
    if (evaluation["worker_python"], evaluation["base"], evaluation["per_test_timeout_seconds"]) != (
            platform.python_version(), SANDBOX_VERSION, DEFAULT_TEST_TIMEOUT):
        raise ValueError("Base runtime differs from the frozen grader")
    problems, rows, records = verified()
    archived = {r["id"]: r["draft"]["correct"] for r in read(BASELINE / "base_outcomes.json")}
    results = []
    for problem, row, item in zip(problems, rows, records, strict=True):
        cache = {}
        texts = {"draft": row["draft"], **{arm: item["arms"][arm]["edit"] for arm in ARMS}}
        for text in texts.values():
            if text not in cache:
                extracted, info = syntax(problem, text)
                outcome = None if extracted.source is None else evaluate_code(problem, extracted.source)
                cache[text] = {**info, "correct": bool(outcome and outcome.correct),
                               "status": outcome.status if outcome is not None else "extraction_failed"}
        if cache[row["draft"]]["correct"] != archived[problem.id]:
            raise ValueError(f"Draft verdict differs from the frozen MBPP control on {problem.id}")
        results.append({"id": problem.id, **{arm: cache[text] for arm, text in texts.items()}})
    save(DIRECTORY / "base_outcomes.json", results)


def plus(arm, outer_memory_mib):
    from t3_grade_control_plus import score_chunked, summarize

    from guide.code_evalplus import load_evalplus_tasks, write_evalplus_bundle

    problems, rows, records = verified()
    tasks = load_evalplus_tasks("mbpp", settings_frozen=True)
    tasks = {p.id: tasks[p.id] for p in problems if p.id in tasks and p.entry_point == tasks[p.id]["entry_point"]}
    baseline = read(BASELINE / "plus_summary.json")
    with TemporaryDirectory(prefix="guide-t3d-plus-") as temporary:
        folder = Path(temporary)
        metadata = {}
        for name in ("draft", "edit"):
            texts = [row["draft"] for row in rows] if name == "draft" else [row["arms"][arm]["edit"] for row in records]
            solutions = {p.id: extract_completion(p, text).source for p, text in zip(problems, texts, strict=True)}
            metadata[name] = write_evalplus_bundle(folder / name, problems, tasks, solutions)
        case_hash = digest(folder / "draft/cases.jsonl")
        draft_hash = digest(folder / "draft/samples.jsonl")
        if (case_hash != baseline["plus_cases_sha256"] or draft_hash != baseline["samples_sha256"]["draft"]
                or metadata["draft"] != metadata["edit"] or digest(folder / "edit/cases.jsonl") != case_hash):
            raise ValueError("EvalPlus cases or draft samples differ from the frozen MBPP+ baseline")
        checkpoint = DIRECTORY / "plus_checkpoints" / arm
        grades = score_chunked("mbpp", folder, 24, outer_memory_mib, checkpoint, detach=True)
        results = summarize(grades, metadata["draft"])
        reference = {row["id"]: row["draft"] for row in baseline["per_problem"]}
        actual = {row["id"]: row["draft"] for row in results["per_problem"]}
        statuses = ("base_status", "plus_status")
        if actual.keys() != reference.keys() or any(
            (actual[key][status] == "pass") != (reference[key][status] == "pass")
            for key in actual for status in statuses
        ):
            raise ValueError("MBPP+ draft verdicts differ from the frozen baseline")
        results["draft_diagnostic_differences"] = [key for key in sorted(actual) if actual[key] != reference[key]]
        results["plus_cases_sha256"] = case_hash
        results["outer_memory_mib"] = outer_memory_mib
        results["evaluation_shard_size"] = 24
        results["samples_sha256"] = {"draft": draft_hash, "edit": digest(folder / "edit/samples.jsonl")}
        save(DIRECTORY / f"plus_{arm}.json", results)


def compare(before, statement, entropy):
    before, a, b = (np.asarray(values, dtype=int) for values in (before, statement, entropy))
    result = {}
    for name, p in (("statement", a), ("entropy", b)):
        metrics = fix_break(before, p)
        result[name] = {
            **{key: val if np.isfinite(val) else None for key, val in metrics.as_dict().items()},
            "fixes": int(((before == 0) & (p == 1)).sum()), "breaks": int(((before == 1) & (p == 0)).sum()),
        }
    differences = {"accuracy": a - b, "fix_rate": (a - b)[before == 0], "break_rate": (b - a)[before == 1]}
    result["paired_statement_minus_entropy"] = {
        key: {"delta": float(x.mean()), "ci95": bootstrap_ci(x)} if len(x) else None for key, x in differences.items()
    }
    result["mcnemar"] = {"accuracy": mcnemar_exact(b, a),
                         "breaks": mcnemar_exact(b[before == 1], a[before == 1]),
                         "fixes": mcnemar_exact(b[before == 0], a[before == 0])}
    return result


def report():
    plan = read(DIRECTORY / "mask_plan.json")
    geometry = {row["id"]: row for row in plan["per_problem"]}
    base_rows = read(DIRECTORY / "base_outcomes.json")
    base_by_id = {row["id"]: row for row in base_rows}
    refinement = read(DIRECTORY / "refinement.json")
    # Manuscript approval is recorded in the saved summary. Replay keeps it and recomputes everything else.
    saved = DIRECTORY / "paired_summary.json"
    approved = saved.exists() and read(saved).get("final") is True
    result = {"final": approved, "manifest_sha256": plan["manifest_sha256"],
              "routes": dict(Counter(row["route"] for row in geometry.values())),
              "new_nonempty_masks": sum(row["distinct_nonempty_masks"] for row in refinement["per_problem"]),
              "new_forward_passes": sum(row["passes"] for row in refinement["per_problem"]),
              "reused_masks": sum(len(row["reuse"]) for row in geometry.values()),
              "worker_seconds": refinement["worker_seconds"], "suites": {}}
    for suite in ("base", "plus"):
        if suite == "base":
            ids = [row["id"] for row in base_rows]
            before = [row["draft"]["correct"] for row in base_rows]
            outcomes = {arm: [row[arm]["correct"] for row in base_rows] for arm in ARMS}
        else:
            sources = {arm: read(DIRECTORY / f"plus_{arm}.json")["per_problem"] for arm in ARMS}
            ids = [row["id"] for row in sources[ARMS[0]]]

            def passed(record):
                return record["base_status"] == record["plus_status"] == "pass"

            before = [passed(row["draft"]) for row in sources[ARMS[0]]]
            if any([row["id"] for row in entries] != ids or
                   [passed(row["draft"]) for row in entries] != before for entries in sources.values()):
                raise ValueError("MBPP+ arms disagree on IDs or draft outcomes")
            outcomes = {arm: [passed(row["edit"]) for row in entries] for arm, entries in sources.items()}
        results = {}
        for target in ("specref", "topk"):
            a, b = outcomes[f"{target}_statement"], outcomes[f"{target}_entropy"]
            comparison = compare(before, a, b)
            masks = [geometry[ident]["targets"][target] for ident in ids]
            comparison["budget"] = {
                "target_share": fmean(mask["target"] / (geometry[key]["tokens"] or 1)
                                      for key, mask in zip(ids, masks, strict=True)),
                "actual_share": fmean(mask["actual"] / (geometry[key]["tokens"] or 1)
                                      for key, mask in zip(ids, masks, strict=True)),
                "empty_masks": sum(mask["actual"] == 0 for mask in masks),
                "mean_gap_tokens": fmean(mask["gap"] for mask in masks),
            }
            comparison["by_route"] = {}
            for route in result["routes"]:
                indexes = [i for i, key in enumerate(ids) if geometry[key]["route"] == route]
                if indexes:
                    comparison["by_route"][route] = compare(*([vector[i] for i in indexes] for vector in (before, a, b)))
            for method in ("statement", "entropy"):
                arm = f"{target}_{method}"
                statuses = (base_by_id[key][arm] for key in ids)
                joined = list(zip(before, outcomes[arm], statuses, strict=True))
                comparison[method]["syntax"] = {
                    "extraction_failed": sum(status["extraction_failed"] for _, _, status in joined),
                    "parse_success": sum(status["parse_success"] for _, _, status in joined),
                    "compile_success": sum(status["compile_success"] for _, _, status in joined),
                    "breaks_with_extraction_failure": sum(was and not now and t["extraction_failed"] for was, now, t in joined),
                    "breaks_with_extraction_syntax_error": sum(was and not now and t["shape"] == "syntax_error"
                                                               for was, now, t in joined),
                    "breaks_with_compile_failure": sum(was and not now and t["parse_success"] and not t["compile_success"]
                                                       for was, now, t in joined),
                    "breaks_with_valid_code": sum(was and not now and t["compile_success"] for was, now, t in joined),
                }
            results[target] = comparison
        result["suites"][suite] = results
    save(DIRECTORY / "paired_summary.json", result)
    lines = ["# T3-D matched-count code masking", "",
             "Each pair hides the same number of tokens on every draft, including zero-mask drafts.",
             "Budget is the mean share of draft tokens hidden. Differences are statement minus entropy.", "",
             "| Suite | Reference target | Budget | Statement fixes | Entropy fixes | Statement breaks | Entropy breaks |",
             "|---|---|---:|---:|---:|---:|---:|"]
    for suite, targets in result["suites"].items():
        label = "MBPP" if suite == "base" else "MBPP+"
        for target, comparison in targets.items():
            stmt, ent = comparison["statement"], comparison["entropy"]
            name = "Full SpecRef" if target == "specref" else "Selective TopK"
            lines.append(f"| {label} | {name} | {comparison['budget']['actual_share']:.2f} | "
                         f"{stmt['fixes']}/{stmt['n_wrong']} | {ent['fixes']}/{ent['n_wrong']} | "
                         f"{stmt['breaks']}/{stmt['n_right']} | {ent['breaks']}/{ent['n_right']} |")
    lines.extend(["", "The paired summary includes confidence intervals, exact tests and diagnostics by parse route.",
                  "Results are non-final pending human verification.", ""])
    content = "\n".join(lines)
    path = DIRECTORY / "report.md"
    if path.exists():
        if path.read_text() != content:
            raise ValueError(f"Replay differs from {path}")
    else:
        path.write_text(content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("base", "plus", "report"))
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--outer-memory-mib", type=int, default=8192,
                        help="Outer sandbox envelope. The per-solution cap stays at 4 GiB.")
    args = parser.parse_args()
    if args.stage == "base":
        base()
    elif args.stage == "plus":
        if args.arm is None:
            parser.error("plus requires --arm")
        if args.outer_memory_mib < 8192:
            parser.error("--outer-memory-mib must be at least 8192")
        plus(args.arm, args.outer_memory_mib)
    else:
        report()
