"""Stage, run and collect the sealed T5 GSM8K test masks on NCSA Delta."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import subprocess
import time
from pathlib import Path

from t5_refine import ROOT, failed_attempts, save_run
from t5_test_confirmation import CONFIG, DRAFT_SHA, ID_SHA, LLADA_REVISION, digest, indexed, read, replay_plan, sha

from guide.answers import SCORER_VERSION
from guide.config import load_config
from guide.pipeline import ids_sha256
from guide.refine import MODEL_ID
from guide.t5_refine import checkpoint_rows, refine_arms, write_atomic_json

PARTITIONS = {"gpuA100x4": 1.0, "gpuA100x4-preempt": 0.5, "gpuA100x4-interactive": 2.0}
WALL_SECONDS = 4 * 3600
RUNTIME = {"torch": "2.4.1+cu121", "transformers": "4.46.3", "accelerate": "1.1.1"}
FILES = ("src/guide/answers.py", "src/guide/pipeline.py", "src/guide/refine.py", "src/guide/t5_refine.py",
         "scripts/t5_delta.py", "scripts/t5_delta.slurm")


def stage(plan_path, drafts_path, out, partition):
    record = read(plan_path)
    passes = replay_plan(plan_path, record, drafts_path)
    known = read(ROOT / "results/rq6_test_preflight/execution.json")
    plan_hash = digest(plan_path)
    if (known["source_sha256"]["mask_plan"] != plan_hash or known["modal"]["forward_passes"] != passes
            or known["source_sha256"]["judge_seal"] != record["judge_seal_sha256"]):
        raise ValueError("Staged inputs differ from the sealed test execution receipt")
    source = {}
    for name in FILES:
        raw = (ROOT / name).read_bytes()
        if raw != subprocess.check_output(["git", "show", f"HEAD:{name}"], cwd=ROOT):
            raise ValueError(f"Commit {name} before staging the run")
        source[name] = sha(raw)
    original = read(ROOT / "results" / known["modal"]["run_name"] / "launch.json")
    for name, old_sha in original["source_sha256"].items():
        if source[f"src/guide/{name}"] != old_sha:
            raise ValueError(f"{name} differs from the frozen model and scorer implementation")
    name = f"rq6_refine_test_judge_{plan_hash[:12]}_delta"
    cfg = load_config(CONFIG)
    cfg.pop("_config_path", None)
    cfg["run_name"] = name
    launch = {"run_name": name, "platform": "delta", "gpu_model": "A100", "partition": partition,
              "budget_check_seconds": WALL_SECONDS, "reserve_su": WALL_SECONDS / 3600 * PARTITIONS[partition],
              "charge_factor": PARTITIONS[partition],
              "plan_sha256": plan_hash, "drafts": DRAFT_SHA, "ids_sha256": ID_SHA,
              "llada_revision": LLADA_REVISION, "scorer": SCORER_VERSION, "config": cfg,
              "config_path": str(CONFIG.relative_to(ROOT)), "source_sha256": source,
              "reference_runtime": RUNTIME, "failed_attempts": failed_attempts(plan_hash, 2),
              "git_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    (out / "launch.json").write_text(json.dumps(launch, indent=2) + "\n")
    (out / "masks.json").write_bytes(plan_path.read_bytes())
    (out / "drafts.jsonl").write_bytes(drafts_path.read_bytes())
    print(f"Staged {len(record['records'])} drafts and {passes:,} passes as {name}")


def worker(inputs, out):
    import accelerate
    import torch
    import transformers
    from huggingface_hub import snapshot_download

    started = time.monotonic()
    launch = read(inputs / "launch.json")
    raw_plan = (inputs / "masks.json").read_bytes()
    raw_drafts = (inputs / "drafts.jsonl").read_bytes()
    if sha(raw_plan) != launch["plan_sha256"] or sha(raw_drafts) != DRAFT_SHA or launch["drafts"] != DRAFT_SHA:
        raise ValueError("Delta inputs differ from the staged test plan or draft cache")
    if any(digest(ROOT / name) != expected for name, expected in launch["source_sha256"].items()):
        raise ValueError("Delta code differs from the staged source")
    partition = os.environ.get("SLURM_JOB_PARTITION")
    if (partition not in PARTITIONS or partition != launch["partition"] or not torch.cuda.is_available()
            or torch.cuda.device_count() != 1):
        raise ValueError("Use one GPU in the staged Delta A100 batch partition")
    gpu = torch.cuda.get_device_name()
    versions = {"torch": str(torch.__version__), "transformers": transformers.__version__,
                "accelerate": accelerate.__version__}
    if not gpu.startswith("NVIDIA A100") or versions != RUNTIME or not torch.cuda.is_bf16_supported():
        raise ValueError(f"Unexpected Delta runtime: {gpu}, {versions}")
    plan = json.loads(raw_plan)
    records = plan["records"]
    ids = [row["id"] for row in records]
    if len(ids) != 1319 or ids_sha256(ids) != ID_SHA or plan["scorer"] != SCORER_VERSION:
        raise ValueError("Delta cohort or scorer differs from the frozen test cohort")
    drafts = indexed(list(map(json.loads, raw_drafts.splitlines())), ids)
    out.mkdir(parents=True, exist_ok=True)
    complete = out / "result.json"
    if complete.exists():
        raise ValueError("This study already has a complete Delta worker result")
    snapshot = Path(snapshot_download(MODEL_ID, revision=LLADA_REVISION, local_files_only=True))
    if snapshot.name != LLADA_REVISION:
        raise ValueError("The cached LLaDA snapshot differs from the frozen revision")
    print(f"Loading LLaDA {snapshot.name} on {gpu}, {versions}", flush=True)
    tokenizer = transformers.AutoTokenizer.from_pretrained(snapshot, trust_remote_code=True, local_files_only=True)
    model = transformers.AutoModel.from_pretrained(snapshot, trust_remote_code=True, local_files_only=True,
                                                   torch_dtype=torch.bfloat16, device_map="auto")
    model.eval()

    def refine_batch(batch):
        return refine_arms(batch, drafts, model, tokenizer, launch["config"]["refine"])

    def progress():
        print("Committed one complete Delta batch", flush=True)

    checkpoint_key = sha(json.dumps({"plan": launch["plan_sha256"], "source": launch["source_sha256"],
                                     "gpu": gpu, "runtime": versions}, sort_keys=True).encode())
    rows, reused = checkpoint_rows(out / checkpoint_key, launch["plan_sha256"], records, refine_batch, progress)
    result = {"run_name": launch["run_name"], "plan_sha256": launch["plan_sha256"], "rows": rows,
              "llada_revision": LLADA_REVISION, "gpu": gpu, **versions,
              "seconds": time.monotonic() - started, "resumed_rows": reused,
              "call_id": os.environ["SLURM_JOB_ID"], "partition": partition,
              "launch_sha256": digest(inputs / "launch.json")}
    write_atomic_json(complete, result)
    print(f"Saved all {len(rows)} rows in {result['seconds']:.1f} worker seconds", flush=True)


def collect(inputs, worker_result, plan_path, job_id, allocated_seconds, wall_cap=WALL_SECONDS):
    """job_id may be a "+"-joined chain of resumed Slurm jobs; the last one wrote the result."""
    launch_path = inputs / "launch.json"
    launch = read(launch_path)
    result = read(worker_result)
    if (result["launch_sha256"] != digest(launch_path) or result["call_id"] != job_id.split("+")[-1]
            or digest(plan_path) != launch["plan_sha256"] or not result["gpu"].startswith("NVIDIA A100")
            or result["partition"] != launch["partition"]
            or not math.isfinite(allocated_seconds) or not 0 < allocated_seconds <= wall_cap
            or result["seconds"] > allocated_seconds + 1):
        raise ValueError("Delta result does not match its frozen stage, approved GPU time or Slurm job")
    launch["reference_runtime"]["gpu"] = result["gpu"]
    result["allocated_seconds"] = allocated_seconds
    result["call_id"] = job_id
    out = ROOT / "results" / launch["run_name"]
    out.mkdir(exist_ok=True)
    save_run(out, launch, read(plan_path), result, job_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    stage_args = commands.add_parser("stage")
    for name in ("plan", "drafts", "out"):
        stage_args.add_argument(f"--{name}", type=Path, required=True)
    stage_args.add_argument("--partition", choices=PARTITIONS, default="gpuA100x4")
    run_args = commands.add_parser("worker")
    collect_args = commands.add_parser("collect")
    for sub in (run_args, collect_args):
        sub.add_argument("--inputs", type=Path, required=True)
    run_args.add_argument("--out", type=Path, required=True)
    collect_args.add_argument("--worker-result", type=Path, required=True)
    collect_args.add_argument("--plan", type=Path, required=True)
    collect_args.add_argument("--job-id", required=True)
    collect_args.add_argument("--allocated-seconds", type=int, required=True)
    collect_args.add_argument("--wall-cap-seconds", type=int, default=WALL_SECONDS,
                              help="total allocation the team approved for this chain (default: the staged 4 hours)")
    args = parser.parse_args()
    if args.command == "stage":
        stage(args.plan, args.drafts, args.out, args.partition)
    elif args.command == "worker":
        worker(args.inputs, args.out)
    else:
        collect(args.inputs, args.worker_result, args.plan, args.job_id, args.allocated_seconds,
                args.wall_cap_seconds)


if __name__ == "__main__":
    main()
