"""Validate T7 launch inputs and collect an already-submitted oracle job."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import fcntl
import json
import os
import subprocess
from pathlib import Path

from t7_alignment import ROOT, digest
from t7_cost import estimate
from t7_oracle_preflight import prepare

from guide import compute_log
from guide.answers import SCORER_VERSION
from guide.config import load_config
from guide.pipeline import cache_dir, ids_sha256
from guide.t7_oracle import budget_gate, records_sha256, summarize_oracle

CONFIG = ROOT / "configs/t7_oracle_dev.yaml"
BASELINE = ROOT / "results/decomp_specref_dev"
GPU = "L40S"
STARTUP_SECONDS = 120
SCALEDOWN_SECONDS = 2
SOURCE_FILES = ("answers.py", "pipeline.py", "refine.py")


def write_json(path, payload):
    with path.open("x") as f:
        f.write(json.dumps(payload, indent=2, allow_nan=False) + "\n")


def read_json(path):
    return json.loads(path.read_text())


def verify_code(paths):
    for path in paths:
        git_path = path.relative_to(ROOT)
        if subprocess.check_output(["git", "show", f"HEAD:{git_path}"], cwd=ROOT) != path.read_bytes():
            raise ValueError(f"Commit {git_path} before launching")


def launch_inputs(packet, drafts, labels, alignment_review, plan_path, cost_path, budget_approval):
    plan, cost = read_json(plan_path), read_json(cost_path)
    approval = read_json(budget_approval)
    if plan != prepare(packet, drafts, labels, alignment_review):
        raise ValueError("The supplied plan differs from fresh replay of the frozen reviewed inputs")
    if cost != estimate(plan):
        raise ValueError("The supplied cost differs from the current plan estimate")
    plan_hash, cost_hash = digest(plan_path), digest(cost_path)
    spent = compute_log.spent_this_month("modal")
    ceiling = float(os.environ.get("GUIDE_MONTHLY_BUDGET_USD", "30"))
    reserve = budget_gate(approval, plan_hash, cost_hash, cost["budget_check_usd"], spent, ceiling)
    seconds = cost["budget_check_seconds"]
    rate = compute_log.price_per_hour("modal", GPU)
    if (type(seconds) is not int or seconds <= STARTUP_SECONDS + SCALEDOWN_SECONDS or rate <= 0
            or seconds * rate / 3600 > reserve + 1e-8):
        raise ValueError("The approved reserve must cover the worker timeout at the current logged GPU rate")
    cfg = load_config(CONFIG)
    reference = read_json(BASELINE / "manifest.json")["config"]
    runtime = read_json(BASELINE / "runtime.json")
    if (cfg["data"] != reference["data"] or cfg["refine"] != reference["refine"]
            or cfg["tune_on"] != "dev" or cfg["final"] or cfg["mask"]["specref_expand"]
            or cfg["mask"]["choose_from"] != "all" or plan["scorer"] != SCORER_VERSION
            or plan["steps"] != cfg["refine"]["steps"] or plan["llada_revision"] != runtime["llada_revision"]):
        raise ValueError("Oracle settings differ from the frozen dev drafts, refiner or scorer")
    source_hashes = {name: runtime["source_sha256"][f"/root/guide_src/guide/{name}"] for name in SOURCE_FILES}
    for name, sha in source_hashes.items():
        if digest(ROOT / "src/guide" / name) != sha:
            raise ValueError(f"{name} differs from the frozen reference implementation")
    verify_code([ROOT / "modal_app.py", ROOT / "src/guide/t7_oracle.py", CONFIG,
                 *(ROOT / "scripts" / name for name in ("t7_alignment.py", "t7_cost.py", "t7_oracle_launch.py",
                                                        "t7_oracle_preflight.py"))])
    run_name = f"rq9_oracle_{plan_hash[:16]}"
    cfg["run_name"] = run_name
    cfg.pop("_config_path")
    remote_cache = cache_dir({**cfg, "paths": {**cfg["paths"], "cache": "/vol/cache"}})
    launch = {**plan["source_sha256"], "plan_sha256": plan_hash, "cost_sha256": cost_hash, "run_name": run_name,
              "scorer": plan["scorer"], "llada_revision": plan["llada_revision"], "config": cfg,
              "reference_runtime": {key: runtime[key] for key in ("gpu", "torch", "transformers")},
              "git_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "source_sha256": source_hashes, "records_sha256": records_sha256(plan["records"]),
              "budget_check_seconds": seconds, "reserve_usd": reserve,
              "estimated_usd": cost["estimated_usd"], "monthly_logged_usd": spent, "monthly_budget_usd": ceiling,
              "approval_sha256": digest(budget_approval), "remote_cache": str(remote_cache / "drafts.jsonl"),
              "date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    return launch, plan["records"]


def launch_job(spawn, packet, drafts, labels, alignment_review, plan, cost, budget_approval):
    launch, records = launch_inputs(*(Path(p) for p in (packet, drafts, labels, alignment_review, plan,
                                                        cost, budget_approval)))
    out = ROOT / "results" / launch["run_name"]
    out.mkdir(exist_ok=False)
    write_json(out / "launch.json", launch)
    call = spawn(launch, records)
    with (out / "call_id.txt").open("x") as f:
        f.write(call.object_id + "\n")
    print(f"Submitted {call.object_id}. To reconnect, run python scripts/t7_oracle_launch.py --collect {out}.",
          flush=True)
    collect(out, call)


def save_result(out, launch, result):
    rows = result["rows"]
    records = [{"id": row["id"], "draft_sha256": row["draft_sha256"],
                "masks": {arm: value["masked_tokens"] for arm, value in row["arms"].items()}} for row in rows]
    if (result["run_name"] != launch["run_name"] or result["plan_sha256"] != launch["plan_sha256"]
            or result["llada_revision"] != launch["llada_revision"] or not 0 < result["seconds"] <= launch["budget_check_seconds"]
            or "L40S" not in result["gpu"] or not rows or records_sha256(records) != launch["records_sha256"]
            or any(row["before"] != 0 for row in rows)):
        raise ValueError("Oracle result does not match the recorded launch")
    # The normal result index sees this exploratory run only after the manifest is written.
    outputs = {
        "per_problem.jsonl": "".join(json.dumps(row, allow_nan=False) + "\n" for row in rows),
        "metrics.json": json.dumps({**summarize_oracle(rows), "n": len(rows),
                                    "a0": sum(row["before"] for row in rows) / len(rows),
                                    "seconds": result["seconds"], "seconds_per_problem": result["seconds"] / len(rows)},
                                   indent=2) + "\n",
        "runtime.json": json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=2) + "\n",
        "manifest.json": json.dumps({**launch, "scorer_version": launch["scorer"], "n": len(rows),
                                     "ids_sha256": ids_sha256([row["id"] for row in rows]),
                                     "drafts_sha256": launch["drafts"]}, indent=2) + "\n",
    }
    for name, value in outputs.items():
        path = out / name
        if path.exists():
            if path.read_text() != value:
                raise ValueError(f"Existing {name} differs from the recovered result")
        else:
            with path.open("x") as f:
                f.write(value)


def log_once(launch, seconds, note):
    log = compute_log.log_path()
    if log.exists():
        with log.open() as f:
            if any(row["run_name"] == launch["run_name"] for row in csv.DictReader(f)):
                return
    compute_log.append("modal", GPU, "t7_oracle", str(CONFIG.relative_to(ROOT)), seconds,
                       run_name=launch["run_name"], notes=note)


def collect(out, call=None):
    launch = read_json(out / "launch.json")
    if out.name != launch["run_name"]:
        raise ValueError("Use the recorded oracle output directory")
    from modal.exception import FunctionTimeoutError, InputCancellation

    if call is None:
        import modal
        call = modal.FunctionCall.from_id((out / "call_id.txt").read_text().strip())
    try:
        result = call.get()
    except (FunctionTimeoutError, InputCancellation) as exc:
        with (out / "launch.json").open() as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            log_once(launch, launch["budget_check_seconds"], f"Terminal {type(exc).__name__}; reserve bound; {call.object_id}")
        raise
    except Exception:
        # Keep the call receipt so a network interruption can be recovered without another launch.
        print(f"Could not collect {call.object_id}. Check the call in Modal before retrying collection.", flush=True)
        raise
    with (out / "launch.json").open() as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if result.get("error"):
            log_once(launch, result["seconds"], f"Worker failed: {result['error']}; {call.object_id}")
            raise RuntimeError(f"Oracle worker failed: {result['error']}")
        save_result(out, launch, result)
        log_once(launch, result["seconds"], f"Measured worker runtime; {call.object_id}")
    print(f"Saved T7 results to {out}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path, required=True, metavar="RUN_DIRECTORY")
    collect(parser.parse_args().collect)


if __name__ == "__main__":
    main()
