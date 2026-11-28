"""T5 finder-guided refinement on the shared dev 100: build the plan, then collect and summarize the Modal run.

    plan     judge (or router) line plus tail, line plus traced dependents, entropy at each exact count,
             and a finder-free suffix whose share equals the mean finder-tail share. Writes plan and cost.
    collect  fetch a submitted call, check it against launch.json, write metrics, runtime and manifest

Launch with `modal run modal_app.py::t5_refine --plan <plan.json> --approval <approval.json>`.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import os
import shlex
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from guide import compute_log  # noqa: E402
from guide.config import load_config  # noqa: E402
from guide.finder_masks import trace_dependents  # noqa: E402
from guide.finding import blind_draft, line_id  # noqa: E402
from guide.pipeline import cache_dir, ids_sha256, run_ids  # noqa: E402
from guide.t5_refine import checked, finder_arms, fixed_suffix, summarize  # noqa: E402

CONFIG = ROOT / "configs/t5_refine_dev.yaml"
BASELINE = ROOT / "results/decomp_specref_dev"
FROZEN_ALIGNMENT = ROOT / "results/rq9_oracle_prep/pilot_alignment.json"
SOURCE_FILES = ("answers.py", "pipeline.py", "refine.py")
SECONDS_PER_PASS = 276.2 / 4914  # T7's logged run on the same refiner, including load
STARTUP_SECONDS, SCALEDOWN_SECONDS = 120, 2


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, payload) -> None:
    with path.open("x") as f:
        f.write(json.dumps(payload, indent=2, allow_nan=False) + "\n")


def records_sha256(records) -> str:
    return hashlib.sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def cost_for(passes, safety):
    seconds = math.ceil(passes * SECONDS_PER_PASS * safety) + STARTUP_SECONDS + SCALEDOWN_SECONDS
    rate = compute_log.price_per_hour("modal", "L40S")
    full_rate = rate / 3600 + 2 * 0.0000131 + 8 * 0.00000222
    return {"forward_passes": passes, "seconds_per_pass": SECONDS_PER_PASS, "safety_factor": safety,
            "budget_check_seconds": seconds, "estimated_usd": round(passes * SECONDS_PER_PASS * rate / 3600, 4),
            "budget_check_usd": round(seconds * full_rate, 4)}


def finder_lines(name: str, directory: Path, drafts: dict, ids: list[str], extra: Path | None,
                 router: Path | None = None, cutoff: float | None = None) -> dict:
    """First flagged line per draft (None when the finder abstains), bound to the exact draft text."""
    first = {}
    if name == "router":
        rows = {r["id"]: r for r in map(json.loads, router.read_text().splitlines())}
        for pid in ids:
            if rows[pid]["draft_sha256"] != hashlib.sha256(drafts[pid]["draft"].encode()).hexdigest():
                raise ValueError(f"Router prediction does not match the frozen draft for {pid}")
            flagged = [p["line_id"] for p in rows[pid]["line_predictions"] if p["probability"] > cutoff]
            first[pid] = flagged[0] if flagged else None
        return first
    for pid in ids:
        text_sha = hashlib.sha256(drafts[pid]["draft"].encode()).hexdigest()
        if name == "judge":
            path = directory / f"{pid}.json"
            if not path.exists() and extra is not None:
                path = extra / f"{pid}.json"
            record = json.loads(path.read_text())
            if record["draft_sha256"] != text_sha:
                raise ValueError(f"Judge record does not match the frozen draft for {pid}")
            prediction = record["prediction"]
            first[pid] = prediction["first_wrong_line_id"] if prediction["status"] == "localized" else None
        else:
            raise ValueError(f"Unknown finder {name}")
    return first


def plan(args):
    from t7_alignment import pilot_map
    from transformers import AutoTokenizer

    from guide.align import transfer_scores
    from guide.refine import MODEL_ID, tokenize_draft

    cfg = load_config(CONFIG)
    ids = run_ids(cfg)
    drafts = {row["id"]: row for row in map(json.loads, args.drafts.read_text().splitlines()) if row["id"] in ids}
    packet = args.work / "shared100_packet.jsonl"
    with packet.open("x") as f:
        f.writelines(json.dumps(blind_draft(drafts[pid]), ensure_ascii=False) + "\n" for pid in ids)
    alignment = pilot_map(packet, args.drafts)
    frozen = {r["id"]: r for r in json.loads(FROZEN_ALIGNMENT.read_text())["records"]}
    records_by_id = {r["id"]: r for r in alignment["records"]}
    if any(records_by_id[pid] != record for pid, record in frozen.items()):
        raise ValueError("Shared-100 alignment differs from T7's frozen pilot alignment")
    first = finder_lines(args.finder, args.judge_dir, drafts, ids, args.judge_extra_dir,
                         args.router_predictions, args.cutoff)
    tok = AutoTokenizer.from_pretrained(MODEL_ID, revision=alignment["tokenizer_revision"],
                                        local_files_only=True, trust_remote_code=True)
    records = []
    for pid in ids:
        draft = drafts[pid]
        _, token_ids, spans = tokenize_draft(tok, draft["question"], draft["draft"])
        ranges = {line["line_id"]: line["tokens_half_open"] for line in records_by_id[pid]["lines"]}
        scores = transfer_scores(draft["token_spans"], draft["entropy_norm"], spans)
        start = first[pid]
        trace = ([line_id(i) for i in trace_dependents(draft["draft"], draft["question"], int(start[1:]) - 1)
                  if line_id(i) in ranges and ranges[line_id(i)]] if start else [])
        records.append({"id": pid, "draft_sha256": hashlib.sha256(draft["draft"].encode()).hexdigest(),
                        "draft_tokens": len(token_ids),
                        "arms": finder_arms(args.finder, start, trace, ranges, scores)})
    tail = f"{args.finder}_tail"
    # Empty drafts have no tokens to hide. They stay in the cohort with every arm empty (kept as written).
    nonempty = [r for r in records if r["draft_tokens"]]
    fraction = sum(len(r["arms"][tail]) / r["draft_tokens"] for r in nonempty) / len(nonempty)
    for record in records:
        if args.suffix:
            record["arms"]["fixed_suffix"] = fixed_suffix(record["draft_tokens"], fraction)
        checked(record["arms"], record["draft_tokens"])
    masks = [m for r in records for m in {tuple(v) for v in r["arms"].values() if v}]
    passes = sum(min(len(m), 64) for m in masks)
    plan_record = {
        "rq": "RQ6", "finder": args.finder, "config": str(CONFIG.relative_to(ROOT)),
        "router": {"predictions": str(args.router_predictions), "predictions_sha256": digest(args.router_predictions),
                   "cutoff": args.cutoff, "choice": args.router_choice} if args.finder == "router" else None,
        "source_sha256": {"drafts": digest(args.drafts), "alignment_frozen_pilot": digest(FROZEN_ALIGNMENT)},
        "llada_revision": alignment["tokenizer_revision"], "scorer": "gsm8k-v3", "steps": 64,
        "suffix_fraction": fraction if args.suffix else None,
        "suffix_rule": "last ceil(f * n) tokens of every draft, f = mean finder-tail masked share over the nonempty drafts "
                       "(budget only, no outcome)" if args.suffix else None,
        "abstentions": sum(first[pid] is None for pid in ids),
        "pairs": [[f"{args.finder}_tail", f"{args.finder}_tail_entropy"],
                  [f"{args.finder}_trace", f"{args.finder}_trace_entropy"],
                  [f"{args.finder}_tail", f"{args.finder}_trace"],
                  *([[f"{args.finder}_tail", "fixed_suffix"]] if args.suffix else []),
                  [f"{args.finder}_tail", "specref"], [f"{args.finder}_tail", "no_edit"]],
        "primary": [f"{args.finder}_tail", f"{args.finder}_tail_entropy"],
        "records": records}
    cost = {"distinct_masks": len(masks), **cost_for(passes, args.safety)}
    write_json(args.out, plan_record)
    write_json(args.out.with_name(args.out.stem + "_cost.json"), cost)
    print(json.dumps({k: v for k, v in plan_record.items() if k != "records"} | cost, indent=2))


def test_attempt_name(plan_hash, attempt):
    base = f"rq6_refine_test_judge_{plan_hash[:12]}"
    return base if attempt == 1 else f"{base}_attempt{attempt}"


def failed_attempts(plan_hash, attempt):
    failed = []
    for index in range(1, attempt):
        path = ROOT / "results" / test_attempt_name(plan_hash, index)
        prior_launch = json.loads((path / "launch.json").read_bytes())
        failure_path = path / "failure.json"
        if prior_launch["plan_sha256"] != plan_hash or not failure_path.is_file() or (path / "metrics.json").exists():
            raise ValueError("Retry requires a documented terminal failure for the same plan")
        receipt = json.loads(failure_path.read_bytes())
        if receipt["completed_evaluation"] or receipt["recoverable_output"]:
            raise ValueError("Collect the previous attempt before starting a retry")
        with compute_log.log_path().open() as stream:
            if not any(row["run_name"] == path.name for row in csv.DictReader(stream)):
                raise ValueError("Log the previous attempt's measured compute before retrying")
        failed.append({"run_name": path.name, "failure_sha256": digest(failure_path),
                       "compute_usd_estimate": receipt["compute_usd_estimate"]})
    return failed


def launch_inputs(plan_path: Path, approval_path: Path, drafts_path: Path | None = None, attempt: int = 1):
    plan_path, approval_path = plan_path.resolve(), approval_path.resolve()
    from t5_test_confirmation import CONFIG as TEST_CONFIG
    from t5_test_confirmation import validate_plan

    record = json.loads(plan_path.read_text())
    cost_path = plan_path.with_name(plan_path.stem + "_cost.json")
    cost = json.loads(cost_path.read_text())
    approval = json.loads(approval_path.read_text())
    plan_hash = digest(plan_path)
    config_name = record.get("config")
    is_test = config_name == str(TEST_CONFIG.relative_to(ROOT))
    if attempt < 1 or (not is_test and attempt != 1):
        raise ValueError("Only test plans support a numbered retry")
    config = TEST_CONFIG if is_test else CONFIG
    if config_name != str(config.relative_to(ROOT)):
        raise ValueError("Unknown refinement config")
    tracked = [ROOT / "modal_app.py", ROOT / "src/guide/t5_refine.py", config, ROOT / "scripts/t5_refine.py"]
    if is_test:
        tracked.extend(ROOT / "scripts" / name for name in ("t5_test_confirmation.py", "t5_api_judge.py",
                                                           "t5_blind_judge.py", "t5_judge_requests.py"))
        validate_plan(plan_path, record, cost, approval, drafts_path)
        if approval.get("attempt", 1) != attempt:
            raise ValueError("The budget approval must bind the numbered attempt")
        failed = failed_attempts(plan_hash, attempt)
    else:
        tracked.extend((plan_path, cost_path))
        if not approval.get("approver", "").strip() or approval.get("plan_sha256") != plan_hash:
            raise ValueError("The approval must name the approver and bind this exact plan")
    for path in tracked:
        if subprocess.check_output(["git", "show", f"HEAD:{path.relative_to(ROOT)}"], cwd=ROOT) != path.read_bytes():
            raise ValueError(f"Commit {path.relative_to(ROOT)} before launching")
    spent = compute_log.spent_this_month("modal")
    ceiling = float(os.environ.get("GUIDE_MONTHLY_BUDGET_USD", "30"))
    if not all(math.isfinite(value) and value >= 0 for value in (spent, ceiling, cost["budget_check_usd"])):
        raise ValueError("Monthly spend, ceiling and reserve must be finite and nonnegative")
    if is_test and attempt > 1 and approval.get("monthly_ceiling_usd") != ceiling:
        raise ValueError("The launch ceiling must match the approved retry ceiling")
    if cost["budget_check_usd"] > approval["max_usd"] or spent + cost["budget_check_usd"] > ceiling:
        raise ValueError(f"Reserve ${cost['budget_check_usd']:.2f} exceeds the approval or the "
                         f"remaining budget (${spent:.2f} of ${ceiling:.2f} spent)")
    runtime = json.loads((BASELINE / "runtime.json").read_text())
    source = {name: runtime["source_sha256"][f"/root/guide_src/guide/{name}"] for name in SOURCE_FILES}
    for name, sha in source.items():
        if digest(ROOT / "src/guide" / name) != sha:
            raise ValueError(f"{name} differs from the frozen T2 refiner")
    if record["llada_revision"] != runtime["llada_revision"]:
        raise ValueError("Plan LLaDA revision differs from the frozen T2 runtime")
    cfg = load_config(config)
    if is_test:
        run_name = test_attempt_name(plan_hash, attempt)
    else:
        run_name = f"rq6_refine_{record['finder']}_{plan_hash[:12]}"
    cfg["run_name"] = run_name
    cfg.pop("_config_path", None)
    remote = cache_dir({**cfg, "paths": {**cfg["paths"], "cache": "/vol/cache"}}) / "drafts.jsonl"
    launch = {"run_name": run_name, "plan_sha256": plan_hash, "cost_sha256": digest(cost_path),
              "approval_sha256": digest(approval_path), "drafts": record["source_sha256"]["drafts"],
              "config_path": config_name,
        "llada_revision": record["llada_revision"], "scorer": record["scorer"], "config": cfg,
        "reference_runtime": {key: runtime[key] for key in ("gpu", "torch", "transformers")},
        "source_sha256": source, "records_sha256": records_sha256(record["records"]),
        "budget_check_seconds": cost["budget_check_seconds"], "reserve_usd": cost["budget_check_usd"],
        "monthly_logged_usd": spent, "monthly_budget_usd": ceiling, "remote_cache": str(remote),
        "git_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    if is_test:
        launch.update(attempt=attempt, failed_attempts=failed)
    return launch, record


def launch_job(spawn, plan_path: str, approval_path: str, drafts_path: str = "", attempt: int = 1):
    launch, record = launch_inputs(Path(plan_path), Path(approval_path), Path(drafts_path) if drafts_path else None, attempt)
    out = ROOT / "results" / launch["run_name"]
    out.mkdir(exist_ok=False)
    write_json(out / "launch.json", launch)
    call = spawn(launch, record["records"])
    (out / "call_id.txt").write_text(call.object_id + "\n")
    recovery = shlex.join(["python", "scripts/t5_refine.py", "collect", "--run", str(out), "--plan", str(plan_path)])
    print(f"Submitted {call.object_id}. Reconnect with {recovery}", flush=True)
    collect_run(out, Path(plan_path), call)


def log_once(launch, seconds, note):
    with compute_log.log_path().open() as f:
        if any(row["run_name"] == launch["run_name"] for row in csv.DictReader(f)):
            return
    compute_log.append(launch.get("platform", "modal"), launch.get("gpu_model", "L40S"), "t5_refine",
                       launch.get("config_path", str(CONFIG.relative_to(ROOT))), seconds,
                       run_name=launch["run_name"], notes=note)


def references(ids):
    with (BASELINE / "outcomes.csv").open() as f:
        rows = {r["id"]: r for r in csv.DictReader(f)}
    return {"specref": {pid: int(rows[pid]["after"]) for pid in ids},
            "no_edit": {pid: int(rows[pid]["before"]) for pid in ids}}, {
        pid: float(rows[pid]["masked_share"]) for pid in ids}


def wait_for_result(call, poll_timeout=TimeoutError, terminal=(), seconds=120):
    deadline = time.monotonic() + seconds
    while True:
        try:
            return call.get(timeout=max(0, min(55, deadline - time.monotonic())))
        except terminal:
            raise
        except poll_timeout:
            statuses = {node.status.name for node in call.get_call_graph()}
            finished = statuses & {"SUCCESS", "FAILURE", "INIT_FAILURE", "TERMINATED", "TIMEOUT"}
            if finished or time.monotonic() >= deadline:
                raise RuntimeError(f"Modal call {call.object_id} ended or timed out without returning a result "
                                   f"({sorted(statuses)}). Check the volume result and provider task.") from None


def collect_run(out: Path, plan_path: Path, call=None, worker_result=None):
    import fcntl

    import modal
    from modal.exception import FunctionTimeoutError, InputCancellation, OutputExpiredError
    from modal.exception import TimeoutError as ModalPollTimeout

    launch_path = out / "launch.json"
    launch = json.loads(launch_path.read_text())
    record = json.loads(plan_path.read_text())
    if digest(plan_path) != launch["plan_sha256"] or out.name != launch["run_name"]:
        raise ValueError("Plan or output directory differs from the recorded launch")
    call_path = out / "call_id.txt"
    call_id = call.object_id if call else call_path.read_text().strip() if call_path.is_file() else None
    if worker_result is not None:
        result = json.loads(worker_result.read_bytes())
        if not result.get("call_id") or (call_id is not None and result["call_id"] != call_id):
            raise ValueError("Saved worker result does not match the recorded call")
        call_id = result["call_id"]
    else:
        if call_id is None:
            raise ValueError("The local call receipt is missing. Fetch the full worker result from the volume.")
        call = call or modal.FunctionCall.from_id(call_id)
        age = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(launch["date"])).total_seconds()
        try:
            result = wait_for_result(call, (ModalPollTimeout, TimeoutError),
                                     (OutputExpiredError, FunctionTimeoutError, InputCancellation),
                                     seconds=max(0, launch["budget_check_seconds"] + 180 - age))
        except OutputExpiredError:
            raise RuntimeError("The Modal call output expired. Fetch the saved worker result from the volume.") from None
        except (FunctionTimeoutError, InputCancellation):
            raise RuntimeError("Modal ended the call. Check the volume for a full result and confirm billed duration "
                               "before recording a failure.") from None
    with launch_path.open() as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        save_run(out, launch, record, result, call_id)
        if not call_path.exists():
            with call_path.open("x") as stream:
                stream.write(call_id + "\n")


def save_run(out, launch, record, result, call_id):
    if result.get("error"):
        log_once(launch, result["seconds"], f"Worker failed: {result['error']}; {call_id}")
        raise RuntimeError(result["error"])
    rows = result.pop("rows")
    from t5_test_confirmation import MODAL_USD_PER_SECOND, historical, indexed, summarize_test

    ids = [row["id"] for row in record["records"]]
    indexed(rows, ids)
    if (result["plan_sha256"] != launch["plan_sha256"] or result["run_name"] != launch["run_name"]
            or result.get("call_id", call_id) != call_id or result["llada_revision"] != launch["llada_revision"]
            or any(result[key] != expected for key, expected in launch["reference_runtime"].items())
            or not 0 < result["seconds"] <= launch["budget_check_seconds"]):
        raise ValueError("Result does not match the recorded launch")
    if launch.get("platform") == "delta":
        elapsed = result["allocated_seconds"]
        units = elapsed / 3600 * launch["charge_factor"]
        log_once(launch, elapsed, f"Slurm {call_id}, {launch['partition']}; {units:.4f} allocation SU")
    else:
        log_once(launch, result["seconds"], f"Measured worker runtime; {call_id}")
    pairs = [tuple(p) for p in record["pairs"]]
    if launch["config"]["data"]["split"] == "test":
        metrics = summarize_test(rows, record["records"], historical(ids), pairs)
        judge_receipt = record["judge_receipt"]
        metrics["judge"] = judge_receipt
        metrics["judge_policy_dispositions"] = dict(Counter(r["judge_disposition"] for r in record["records"]))
        failed_cost = sum(attempt["compute_usd_estimate"] for attempt in launch.get("failed_attempts", []))
        api_cost = judge_receipt["estimated_api_usd_from_reported_tokens"]
        cost = {"modal_failed_attempts_usd_estimate": failed_cost, "api_usd_from_reported_tokens": api_cost,
                "historical_baseline_costs_excluded": True}
        if launch.get("platform") == "delta":
            hours = result["allocated_seconds"] / 3600
            cost.update(delta_allocation_su=hours * launch["charge_factor"], delta_a100_hours=hours,
                        delta_reserved_su=launch["reserve_su"],
                        incremental_total_usd_estimate=api_cost + failed_cost)
        else:
            modal_cost = result["seconds"] * MODAL_USD_PER_SECOND
            cost.update(modal_usd_from_worker_seconds=modal_cost, modal_reserved_usd=launch["reserve_usd"],
                        incremental_total_usd_estimate=modal_cost + api_cost + failed_cost)
        metrics["cost"] = cost
    else:
        refs, specref_share = references(ids)
        metrics = summarize(rows, refs, pairs)
        metrics["arms"]["specref"]["masked_share_mean"] = sum(specref_share.values()) / len(specref_share)
    metrics.update(seconds=result["seconds"], seconds_per_problem=result["seconds"] / len(rows),
                   primary=record["primary"], suffix_fraction=record["suffix_fraction"], abstentions=record["abstentions"])
    outputs = {
        "per_problem.jsonl": "".join(json.dumps(r, allow_nan=False) + "\n" for r in rows),
        "metrics.json": json.dumps(metrics, indent=2, allow_nan=False) + "\n",
        "runtime.json": json.dumps(result, indent=2) + "\n",
        "manifest.json": json.dumps({**launch, "n": len(rows), "ids_sha256": ids_sha256([r["id"] for r in rows]),
                                     "drafts_sha256": launch["drafts"]}, indent=2) + "\n",
        "outcomes.csv": "id,before," + ",".join(rows[0]["arms"]) + "\n" + "".join(
            f"{r['id']},{r['before']}," + ",".join(str(a["correct"]) for a in r["arms"].values()) + "\n"
            for r in sorted(rows, key=lambda r: r["id"])),
    }
    for name, value in outputs.items():
        path = out / name
        if path.exists() and path.read_text() != value:
            raise ValueError(f"Existing {name} differs")
        if not path.exists():
            with path.open("x") as stream:
                stream.write(value)
    print(json.dumps({k: v for k, v in metrics.items() if k != "paired"}, indent=1)[:3000])


def record_failure(out, receipt_path):
    import fcntl

    from t5_test_confirmation import MODAL_USD_PER_SECOND

    launch_path = out / "launch.json"
    launch = json.loads(launch_path.read_bytes())
    receipt = json.loads(receipt_path.read_bytes())
    call_id = (out / "call_id.txt").read_text().strip()
    seconds = receipt["seconds"]
    if (receipt["call_id"] != call_id or receipt["completed_evaluation"] is not False
            or receipt["recoverable_output"] is not False or not receipt["reason"].strip()
            or not math.isfinite(seconds) or seconds < 0):
        raise ValueError("Provide a matching provider failure receipt with measured run time")
    receipt["compute_usd_estimate"] = seconds * MODAL_USD_PER_SECOND
    with launch_path.open() as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        destination = out / "failure.json"
        if (out / "metrics.json").exists():
            raise ValueError("This call already has a complete evaluation")
        if destination.exists():
            if json.loads(destination.read_bytes()) != receipt:
                raise ValueError("Existing failure receipt is different")
        else:
            write_json(destination, receipt)
        log_once(launch, seconds, f"Modal provider confirmed terminal failure; {call_id}")


def gate(args):
    """Offline 'whether to edit' test on the saved full-SpecRef edits: keep every draft the judge calls clean."""
    from guide.evaluate import bootstrap_ci, mcnemar_exact

    cfg = load_config(CONFIG)
    ids = run_ids(cfg)
    drafts = {row["id"]: row for row in map(json.loads, args.drafts.read_text().splitlines()) if row["id"] in ids}
    first = finder_lines("judge", args.judge_dir, drafts, ids, args.judge_extra_dir)
    refs, _ = references(ids)
    import numpy as np

    before = np.array([refs["no_edit"][pid] for pid in ids])
    always = np.array([refs["specref"][pid] for pid in ids])
    edit = np.array([first[pid] is not None for pid in ids])
    gated = np.where(edit, always, before)
    k = int(edit.sum())
    # A uniform random gate editing k of n drafts: expected correct = before + (k/n) * (specref - before).
    random_expected = float(before.sum() + k / len(ids) * (always.sum() - before.sum()))

    def tally(values):
        return {"correct": int(values.sum()), "fixes": int(((before == 0) & (values == 1)).sum()),
                "breaks": int(((before == 1) & (values == 0)).sum())}

    result = {"rq": "RQ6", "n": len(ids), "edited_by_judge_gate": k, "initially_wrong": int((before == 0).sum()),
              "no_edit": tally(before), "always_specref": tally(always), "judge_gated_specref": tally(gated),
              "random_gate_expected_correct": random_expected,
              "gated_vs_always": {"delta_accuracy": float((gated - always).mean()),
                                  "paired_ci95": bootstrap_ci(gated - always), "mcnemar": mcnemar_exact(gated, always)},
              "wrong_drafts_judge_kept": int(((before == 0) & ~edit).sum()),
              "right_drafts_judge_edited": int(((before == 1) & edit).sum()),
              "source": "results/decomp_specref_dev/outcomes.csv and frozen judge predictions; CPU only"}
    write_json(args.out, result)
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("plan")
    p.add_argument("--finder", choices=["judge", "router"], default="judge")
    p.add_argument("--router-predictions", type=Path, help="t5_router.py predict-dev output (router finder)")
    p.add_argument("--cutoff", type=float, help="frozen label-free cutoff for the router finder")
    p.add_argument("--router-choice", help="how the router variant was chosen, recorded in the plan")
    p.add_argument("--drafts", type=Path, required=True)
    p.add_argument("--judge-dir", type=Path, required=True)
    p.add_argument("--judge-extra-dir", type=Path)
    p.add_argument("--suffix", action="store_true")
    p.add_argument("--safety", type=float, default=1.5)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    c = commands.add_parser("collect")
    c.add_argument("--run", type=Path, required=True)
    c.add_argument("--plan", type=Path, required=True)
    c.add_argument("--worker-result", type=Path)
    g = commands.add_parser("gate")
    g.add_argument("--drafts", type=Path, required=True)
    g.add_argument("--judge-dir", type=Path, required=True)
    g.add_argument("--judge-extra-dir", type=Path)
    g.add_argument("--out", type=Path, required=True)
    f = commands.add_parser("record-failure")
    f.add_argument("--run", type=Path, required=True)
    f.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "plan":
        args.work.mkdir(parents=True, exist_ok=True)
        plan(args)
    elif args.command == "gate":
        gate(args)
    elif args.command == "record-failure":
        record_failure(args.run, args.receipt)
    else:
        collect_run(args.run, args.plan, worker_result=args.worker_result)


if __name__ == "__main__":
    main()
