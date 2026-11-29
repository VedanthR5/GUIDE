"""Run experiment stages on Modal GPUs.

    modal run modal_app.py --config configs/smoke_draft.yaml [--wandb]

Setup (once per person): `pip install modal && modal setup`, then create a
Hugging Face secret:  modal secret create huggingface HF_TOKEN=<token>
For runs with `--wandb` or `wandb: {enabled: true}`, also create (once):
  modal secret create wandb WANDB_API_KEY=<key> WANDB_ENTITY=<team>
The cache (drafts, features) and results live on the Modal volume "guide-data";
download results with:  modal volume get guide-data results/<run_name> results/
A monthly budget check runs before every launch (GUIDE_MONTHLY_BUDGET_USD).
GPU: L40S by default. Pick another for one launch with  GUIDE_MODAL_GPU=H100 modal run modal_app.py ...
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import modal

ROOT = Path(__file__).parent
GPU = (os.environ.get("GUIDE_MODAL_GPU") or "L40S").upper()

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("torch==2.4.1", "transformers==4.46.3", "accelerate==1.1.1", "bitsandbytes==0.44.1",
                 "datasets==3.1.0", "pyyaml", "numpy<2.1", "pandas", "wandb==0.31.0")
    .add_local_dir(ROOT / "src", "/root/guide_src")
    .add_local_dir(ROOT / "configs", "/root/configs")
    .add_local_dir(ROOT / "data", "/root/data")
)
volume = modal.Volume.from_name("guide-data", create_if_missing=True)
app = modal.App("guide", image=image)


@app.function(gpu=GPU, timeout=6 * 3600, volumes={"/vol": volume},
              secrets=[modal.Secret.from_name("huggingface")])
def run_stage(cfg: dict) -> str:
    import sys
    sys.path.insert(0, "/root/guide_src")
    from guide.pipeline import run_draft, run_refine

    cfg["paths"] = {"cache": "/vol/cache", "results": "/vol/results"}
    if cfg.get("_cached_assets"):
        import json
        prepared = json.loads(Path("/vol/t1_assets/prepared.json").read_text())
        if any(prepared[k] != cfg["_cached_assets"][k] for k in ("model", "revision")):
            raise ValueError("Prepared model assets differ from shard settings")
    if cfg.get("smoke_interrupt_after"):
        from guide.smoke import verify_resume
        out = verify_resume(cfg)
    else:
        out = {"draft": run_draft, "refine": run_refine}[cfg["stage"]](cfg)
    volume.commit()
    return str(out)


ASSET_ENV = {"HF_HOME": "/vol/t1_assets", "HF_HUB_DISABLE_XET": "1"}
CACHED_ASSET_ENV = {**ASSET_ENV, "HF_HUB_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1"}


@app.function(env=ASSET_ENV, cpu=4, timeout=3600, volumes={"/vol": volume},
              secrets=[modal.Secret.from_name("huggingface")])
def prepare_draft_assets(assets: dict) -> dict:
    """CPU-only asset preparation, completed before any sharded GPU launch."""
    import json

    from datasets import load_dataset
    from huggingface_hub import snapshot_download

    started = time.time()
    snapshot = Path(snapshot_download(assets["model"], revision="main",
                                     allow_patterns=["*.json", "*.txt", "*.safetensors"], max_workers=4))
    if snapshot.name != assets["revision"]:
        raise ValueError("Model main revision differs from the frozen T1 runtime")
    load_dataset("openai/gsm8k", "main", split="train")
    weights = {p.name: p.stat().st_size for p in snapshot.glob("*.safetensors")}
    if not weights or not all(weights.values()):
        raise ValueError("Incomplete model weights")
    result = {"model": assets["model"], "revision": snapshot.name, "weights_bytes": weights,
              "seconds": time.time() - started, "gpu": None, "cache": "/vol/t1_assets"}
    Path("/vol/t1_assets/prepared.json").write_text(json.dumps(result, indent=2))
    volume.commit()
    return result


@app.function(env=CACHED_ASSET_ENV, cpu=2, timeout=300, volumes={"/vol": volume})
def validate_draft_assets() -> str:
    """Check offline model/dataset reads on CPU before allocating GPUs."""
    import json
    import sys
    sys.path.insert(0, "/root/guide_src")
    from transformers import AutoConfig, AutoTokenizer

    from guide.data import load_gsm8k

    prepared = json.loads(Path("/vol/t1_assets/prepared.json").read_text())
    cfg = AutoConfig.from_pretrained(prepared["model"], local_files_only=True)
    AutoTokenizer.from_pretrained(prepared["model"], local_files_only=True)
    dev = load_gsm8k("dev")
    if cfg._commit_hash != prepared["revision"] or len(dev) != 500:
        raise ValueError("Offline assets differ from frozen T1 inputs")
    result = {"revision": cfg._commit_hash, "hidden_size": cfg.hidden_size,
              "dev_rows": len(dev), "offline": True, "gpu": None}
    out = Path("/vol/results/t1_dev_assets/offline_check.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2))
    volume.commit()
    print(json.dumps(result))
    return str(out)


@app.local_entrypoint()
def main(config: str, wandb: bool = False, prepare_cache: bool = False, cached_assets: bool = False,
         t3_prompt_pilot: bool = False):
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    from guide import compute_log
    from guide.config import load_config
    from guide.pipeline import git_sha

    if t3_prompt_pilot:
        return _run_t3_prompt_pilot_local(config)

    cfg = load_config(config)
    if cfg["stage"] in {"t7_oracle", "t5_refine"}:
        raise ValueError(f"Use the gated {cfg['stage']} entrypoint with reviewed inputs and budget approval")
    if prepare_cache:
        import json
        result = prepare_draft_assets.remote(cfg["assets"])
        out = ROOT / "results/t1_dev_assets"
        out.mkdir(parents=True, exist_ok=True)
        (out / "asset_cache.json").write_text(json.dumps(result, indent=2) + "\n")
        print("CPU asset cache prepared")
        return

    if compute_log.price_per_hour("modal", GPU) <= 0:
        raise ValueError(f"No Modal rate for {GPU!r} in configs/compute_prices.yaml. Add a verified rate before launch.")
    compute_log.check_budget("modal")
    if wandb:
        cfg["wandb"]["enabled"] = True
    cfg["_git_sha"] = git_sha()  # the container has no .git, so record the commit here
    fn = run_stage.with_options(env=CACHED_ASSET_ENV) if cached_assets else run_stage
    if cached_assets:
        cfg["_cached_assets"] = cfg["assets"]
    if (cfg.get("wandb") or {}).get("enabled"):
        # Only W&B runs need the "wandb" secret, so people who don't use W&B never have to create it.
        fn = fn.with_options(secrets=[modal.Secret.from_name("huggingface"), modal.Secret.from_name("wandb")])
    t0 = time.time()
    out = fn.remote(cfg)
    row = compute_log.append("modal", GPU, cfg["stage"], config, time.time() - t0, run_name=cfg["run_name"])
    print(f"done: {out}  ({row['gpu_hours']} GPU-h, ~${row['usd_estimate']})")


_T3_PILOT_STARTUP_SECONDS = 120
_T3_PILOT_EXECUTION_SECONDS = 480
_T3_PILOT_IDLE_SECONDS = 2


@app.function(gpu="L40S", cpu=2, memory=8192, timeout=_T3_PILOT_EXECUTION_SECONDS,
              startup_timeout=_T3_PILOT_STARTUP_SECONDS, retries=0, max_containers=1,
              scaledown_window=_T3_PILOT_IDLE_SECONDS, env=CACHED_ASSET_ENV, volumes={"/vol": volume})
def run_t3_prompt_pilot(prompts: list[dict[str, str]], revision: str, max_new_tokens: int) -> dict:
    """Generate text for the MBPP validation pilot using the frozen offline Phi-2 snapshot."""
    import json

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    started = time.monotonic()
    prepared = json.loads(Path("/vol/t1_assets/prepared.json").read_text())
    if prepared["revision"] != revision or prepared["model"] != "microsoft/phi-2":
        raise ValueError("Prepared Phi-2 assets differ from the pilot config")
    snapshot = Path("/vol/t1_assets/hub/models--microsoft--phi-2/snapshots") / revision
    if not snapshot.is_dir():
        raise FileNotFoundError("Frozen offline Phi-2 snapshot is missing")
    tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        snapshot, local_files_only=True, device_map="auto", torch_dtype=torch.float16,
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16),
    )
    model.eval()
    loaded = time.monotonic()
    rows = []
    for item in prompts:
        inputs = tokenizer(item["prompt"], return_tensors="pt").to(model.device)
        with torch.inference_mode():
            tokens = model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False,
                                    pad_token_id=tokenizer.eos_token_id)
        generated = tokens[0, inputs["input_ids"].shape[1]:].tolist()
        rows.append({"id": item["id"], "completion": tokenizer.decode(
            generated, skip_special_tokens=True, clean_up_tokenization_spaces=False),
            "generated_tokens": len(generated),
            "generation_stop": "eos" if tokenizer.eos_token_id in generated else "max_tokens",
        })
    return {"rows": rows, "model_load_seconds": loaded - started, "generation_seconds": time.monotonic() - loaded}


def _run_t3_prompt_pilot_local(config: str):
    import hashlib
    import json
    import random
    import sys

    sys.path.insert(0, str(ROOT / "src"))
    from guide import compute_log
    from guide.code_data import CODE_REVISIONS, load_code_problems
    from guide.code_prompt import PROMPT_VERSION, code_prompt
    from guide.config import load_config

    cfg = load_config(config)
    data, draft, assets = cfg["data"], cfg["draft"], cfg["assets"]
    run_name = cfg["run_name"]
    if ((data["dataset"], data["split"]) != ("mbpp", "validation") or cfg["final"]
            or cfg["tune_on"] != "validation" or run_name != "t3a_mbpp_prompt_pilot"
            or not 1 <= data["limit"] <= 24 or not 1 <= draft["max_new_tokens"] <= 384
            or draft["prompt"] != PROMPT_VERSION or not draft["quant_4bit"]
            or assets["model"] != "microsoft/phi-2"):
        raise ValueError("The bounded T3-A pilot accepts only its non-final MBPP validation config")

    out = ROOT / "results" / run_name
    destination = out / "raw_completions.jsonl"
    if destination.exists():
        raise FileExistsError(f"Pilot output already exists: {destination}")

    rate = compute_log.price_per_hour("modal", "L40S")
    budget = float(os.environ.get("GUIDE_MONTHLY_BUDGET_USD", "30"))
    if rate <= 0:
        raise ValueError("No verified L40S rate in the compute price table")
    # Provider timeouts cover startup and execution separately. Include scale-down,
    # plus a conservative allowance for CPU and memory at Modal's published prices.
    max_seconds = _T3_PILOT_STARTUP_SECONDS + _T3_PILOT_EXECUTION_SECONDS + _T3_PILOT_IDLE_SECONDS
    upper_cost = max_seconds * (rate / 3600 + 2 * 0.0000131 + 8 * 0.00000222)
    spent = compute_log.spent_this_month("modal")
    if spent + cfg["pilot"]["reserved_usd"] + upper_cost > budget:
        raise RuntimeError("The MBPP validation pilot would exceed the unreserved monthly budget")
    print(f"One L40S, {data['limit']} MBPP validation prompts, up to {max_seconds}s, "
          f"estimated resource ceiling ${upper_cost:.2f}; ${spent:.2f} logged, "
          f"${cfg['pilot']['reserved_usd']:.2f} reserved.", flush=True)

    problems = sorted(load_code_problems("mbpp", "validation"), key=lambda problem: problem.id)
    picked = random.Random(data["subset_seed"]).sample(problems, data["limit"])
    prompts = [{"id": problem.id, "prompt": code_prompt(problem)} for problem in picked]

    now = time.monotonic()
    notes = "MBPP validation only; raw Phi-2 completions; generation only, locally sandboxed grading."
    try:
        report = run_t3_prompt_pilot.remote(prompts, assets["revision"], draft["max_new_tokens"])
    finally:
        compute = compute_log.append("modal", "L40S", "draft", config, time.monotonic() - now,
                                     notes=notes, run_name=run_name)
    files = {**report, "config": cfg, "data_revision": CODE_REVISIONS["mbpp"],
             "prompts_sha256": hashlib.sha256(json.dumps(prompts).encode()).hexdigest(),
             "reserved_cost_ceiling_usd": upper_cost, "compute_log": compute}
    raw = "".join(json.dumps(row) + "\n" for row in files.pop("rows"))
    out.mkdir(parents=True, exist_ok=True)
    destination.write_text(raw, encoding="utf-8")
    (out / "pilot_metadata.json").write_text(json.dumps(files, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {destination} ({compute['gpu_hours']} GPU-h, ~${compute['usd_estimate']})", flush=True)


_T3_VALIDATION_SECONDS = 1080
_T3_VALIDATION_STARTUP_SECONDS = 120
_T3_VALIDATION_WORKERS = 3


@app.function(
    gpu="L40S", cpu=2, memory=8192, timeout=_T3_VALIDATION_SECONDS,
    startup_timeout=_T3_VALIDATION_STARTUP_SECONDS, retries=0,
    max_containers=_T3_VALIDATION_WORKERS, scaledown_window=2, volumes={"/vol": volume},
    secrets=[modal.Secret.from_name("huggingface")],
    env={"HF_HUB_DISABLE_XET": "1"},
)
def run_t3_validation_shard(cfg: dict, prompts: list[dict], index: int) -> dict:
    import gc
    import json
    import sys

    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModel, AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    sys.path.insert(0, "/root/guide_src")
    from guide.code_validation import draft_rows, refine_rows
    from guide.refine import MODEL_ID

    started = time.monotonic()
    destination = Path("/vol/results") / cfg["run_name"] / f"shard_{index}.json"
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite {destination}")
    phi_snapshot = Path("/vol/t1_assets/hub/models--microsoft--phi-2/snapshots") / cfg["assets"]["phi2"]
    phi_tokenizer = AutoTokenizer.from_pretrained(phi_snapshot, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        phi_snapshot, local_files_only=True, device_map="auto", torch_dtype=torch.float16,
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16),
    )
    model.eval()
    drafts = draft_rows(model, phi_tokenizer, prompts, cfg["draft"]["max_new_tokens"])
    del model
    gc.collect()
    torch.cuda.empty_cache()
    snapshot = Path(snapshot_download(MODEL_ID, revision=cfg["assets"]["llada"]))
    if snapshot.name != cfg["assets"]["llada"]:
        raise ValueError("LLaDA snapshot differs from the pinned revision")
    tokenizer = AutoTokenizer.from_pretrained(snapshot, trust_remote_code=True)
    refiner = AutoModel.from_pretrained(snapshot, trust_remote_code=True, torch_dtype=torch.bfloat16, device_map="auto")
    refiner.eval()
    edits = refine_rows(refiner, tokenizer, drafts, cfg["mask"], cfg["refine"]["steps"])
    report = {"run_name": cfg["run_name"], "shard": index, "seconds": time.monotonic() - started,
              "gpu": torch.cuda.get_device_name(), "phi2_revision": phi_snapshot.name, "llada_revision": snapshot.name,
              "source_sha": cfg["_git_sha"], "drafts": drafts, "edits": edits}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x") as f:
        json.dump(report, f)
    volume.commit()
    return {"seconds": report["seconds"], "volume_result": str(destination)}


@app.local_entrypoint()
def t3_code_validation(config: str):
    import hashlib
    import json
    import sys

    import yaml

    sys.path.insert(0, str(ROOT / "src"))
    from guide import compute_log
    from guide.code_data import CODE_REVISIONS, load_code_problems
    from guide.code_prompt import PROMPT_VERSION, code_prompt
    from guide.pipeline import git_sha

    config_path = Path(config)
    cfg = yaml.safe_load(config_path.read_text())
    run_name = cfg["run_name"]
    if (not run_name.startswith("t3b_mbpp_validation") or not run_name.replace("_", "").isalnum() or cfg["final"]
            or cfg["data"] != {"dataset": "mbpp", "split": "validation", "limit": 90}
            or cfg["tune_on"] != "validation" or cfg["draft"]["prompt"] != PROMPT_VERSION
            or cfg["draft"]["max_new_tokens"] != 384 or cfg["draft"]["quant_4bit"] is not True
            or cfg["refine"] != {"steps": 64, "seeds": [0], "temperature": 0.0}
            or cfg["mask"] != {"name": "topk", "k": 0.6, "specref_expand": True, "math_chars": "strict",
                              "window": 2, "position_cutoff": 150}
            or cfg["validation"]["shards"] != _T3_VALIDATION_WORKERS):
        raise ValueError("This entry point only runs the MBPP validation SpecRef control")
    cfg["_git_sha"] = git_sha()
    if len(cfg["_git_sha"]) != 7:
        raise ValueError("Commit the validation source before launch")
    rate = compute_log.price_per_hour("modal", "L40S")
    reserve = _T3_VALIDATION_WORKERS * (_T3_VALIDATION_SECONDS + _T3_VALIDATION_STARTUP_SECONDS + 2) * (
        rate / 3600 + 2 * 0.0000131 + 8 * 0.00000222)
    spent = compute_log.spent_this_month("modal")
    ceiling = float(os.environ.get("GUIDE_MONTHLY_BUDGET_USD", "30"))
    if rate <= 0 or spent + reserve > ceiling:
        raise RuntimeError("Validation shards exceed the unreserved monthly GPU budget")
    out = ROOT / "results" / run_name
    problems = sorted(load_code_problems("mbpp", "validation"), key=lambda problem: problem.id)
    prompts = [{"id": problem.id, "prompt": code_prompt(problem)} for problem in problems]
    if len(prompts) != cfg["data"]["limit"]:
        raise ValueError("Unexpected MBPP validation cohort")
    out.mkdir(parents=True, exist_ok=False)
    preflight = {"config": cfg, "mbpp_revision": CODE_REVISIONS["mbpp"], "monthly_logged_usd": spent,
                 "budget_usd": ceiling, "combined_reserve_usd": reserve, "ids": [p["id"] for p in prompts],
                 "config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
                 "prompts_sha256": hashlib.sha256(json.dumps(prompts).encode()).hexdigest()}
    with (out / "launch.json").open("x") as f:
        json.dump(preflight, f, indent=2)
        f.write("\n")
    print(f"MBPP validation only, {len(prompts)} drafts, USD {spent:.2f} logged, USD {reserve:.2f} reserved.", flush=True)
    calls = []
    starts = []
    with (out / "calls.jsonl").open("x") as f:
        for i in range(_T3_VALIDATION_WORKERS):
            starts.append(time.monotonic())
            call = run_t3_validation_shard.spawn(cfg, prompts[i::_T3_VALIDATION_WORKERS], i)
            calls.append(call)
            f.write(json.dumps({"shard": i, "function_call": call.object_id}) + "\n")
            f.flush()
    failures = []
    for i, (call, start) in enumerate(zip(calls, starts, strict=True)):
        try:
            receipt = call.get()
            notes = "MBPP validation Phi-2 plus SpecRef, measured worker runtime"
            seconds = receipt["seconds"]
            print(receipt["volume_result"], flush=True)
        except Exception as exc:
            notes = "Interrupted MBPP validation shard, upper estimate from elapsed client time"
            seconds = time.monotonic() - start
            failures.append(f"shard {i}: {exc}")
        compute_log.append("modal", "L40S", "draft_refine", config, seconds, notes=notes, run_name=f"{run_name}_{i}")
    if failures:
        raise RuntimeError("\n".join(failures))


@app.local_entrypoint()
def t3_heldout_control(benchmark: str):
    """Launch the frozen full SpecRef control on one held-out code benchmark."""
    import hashlib
    import json
    import platform
    import subprocess
    import sys
    from dataclasses import asdict

    import yaml

    sys.path.insert(0, str(ROOT / "src"))
    from guide import compute_log
    from guide.code_data import CODE_REVISIONS, CODE_SPLIT_SIZES, load_code_problems
    from guide.code_execution import SANDBOX_VERSION, evaluate_code
    from guide.code_prompt import EXTRACTION_VERSION, PROMPT_VERSION, code_prompt
    from guide.pipeline import git_sha

    freeze_path = Path("configs/t3_code_freeze.yaml")
    receipt_path = Path("results/t3_code_freeze/validation_masks.json")
    for path in (freeze_path, receipt_path, Path("docs/decisions.md")):
        if subprocess.check_output(["git", "show", f"HEAD:{path}"]) != path.read_bytes():
            raise ValueError(f"Commit the freeze input {path} before opening the held-out data")
    freeze_bytes = freeze_path.read_bytes()
    freeze = yaml.safe_load(freeze_bytes)
    receipt = json.loads(receipt_path.read_text())
    freeze_sha = hashlib.sha256(freeze_bytes).hexdigest()
    if (
        receipt["freeze_config_sha256"] != freeze_sha
        or receipt["split"] != "mbpp-validation"
        or "T3 code settings freeze before held-out evaluation" not in Path("docs/decisions.md").read_text()
        or freeze["tune_on"] != "mbpp-validation"
        or freeze["draft"]["prompt"] != PROMPT_VERSION
        or freeze["draft"]["extraction"] != EXTRACTION_VERSION
        or freeze["evaluation"]["base"] != SANDBOX_VERSION
        or freeze["evaluation"]["worker_python"] != platform.python_version()
    ):
        raise ValueError("The committed T3 settings must match the current runner and Python version")
    if benchmark not in {"humaneval", "mbpp"}:
        raise ValueError("Choose humaneval or mbpp")
    cohort = freeze["data"][benchmark]
    n = CODE_SPLIT_SIZES[benchmark, "test"]
    if cohort != {"split": "test", "revision": CODE_REVISIONS[benchmark], "n": n}:
        raise ValueError("Benchmark revision or cohort changed after freeze")
    policy = receipt["policies"]["specref"]
    if policy["mask"] != freeze["policies"]["specref"]["mask"] or policy["seeds"] != [0]:
        raise ValueError("This launcher accepts only the frozen SpecRef control")

    workers = 5 if benchmark == "humaneval" else 12
    rate = compute_log.price_per_hour("modal", "L40S")
    nominal_seconds = _T3_VALIDATION_SECONDS + _T3_VALIDATION_STARTUP_SECONDS + 2
    reserve = workers * nominal_seconds * (rate / 3600 + 2 * 0.0000131 + 8 * 0.00000222)
    spent = compute_log.spent_this_month("modal")
    ceiling = float(os.environ.get("GUIDE_MONTHLY_BUDGET_USD", "30"))
    if rate <= 0 or spent + reserve > ceiling:
        raise RuntimeError(f"The {benchmark} shards exceed the unreserved monthly GPU budget")
    run_name = f"t3b_{benchmark}_specref_test"
    out = ROOT / "results" / run_name
    if out.exists():
        raise FileExistsError(f"Run destination already exists: {out}")
    launcher_sha = git_sha()
    if len(launcher_sha) != 7:
        raise ValueError("Commit the launcher before opening the held-out data")

    problems = sorted(load_code_problems(benchmark, "test", settings_frozen=True), key=lambda p: p.id)
    canonical = []
    for p in problems:
        outcome = evaluate_code(p, p.canonical, timeout_seconds=freeze["evaluation"]["per_test_timeout_seconds"])
        canonical.append({"id": p.id, "correct": outcome.correct, **asdict(outcome)})
    out.mkdir(parents=True, exist_ok=False)
    with (out / "canonical.json").open("x") as f:
        json.dump({"n": n, "correct": sum(row["correct"] for row in canonical), "rows": canonical}, f, indent=2)
        f.write("\n")
    prompts = [{"id": p.id, "prompt": code_prompt(p)} for p in problems]
    cfg = {"assets": {"phi2": freeze["draft"]["revision"], "llada": freeze["refine"]["revision"]},
           "draft": freeze["draft"], "refine": freeze["refine"], "mask": policy["mask"],
           "run_name": run_name, "_git_sha": launcher_sha, "validation": {"shards": workers}}
    launch = {"config": cfg, "benchmark": benchmark, "split": "test", "dataset_revision": cohort["revision"],
              "freeze_config_sha256": freeze_sha,
              "mask_receipt_sha256": hashlib.sha256(receipt_path.read_bytes()).hexdigest(),
              "ids": [p["id"] for p in prompts], "monthly_logged_usd": spent, "combined_reserve_usd": reserve,
              "prompts_sha256": hashlib.sha256(json.dumps(prompts).encode()).hexdigest()}
    with (out / "launch.json").open("x") as f:
        json.dump(launch, f, indent=2)
        f.write("\n")

    print(f"{benchmark}, {n} test drafts. Canonical passed {sum(r['correct'] for r in canonical)}/{n}. "
          f"USD {spent:.2f} logged and USD {reserve:.2f} reserved.", flush=True)
    fn = run_t3_validation_shard.with_options(max_containers=workers)
    calls = []
    with (out / "calls.jsonl").open("x") as f:
        for i in range(workers):
            start = time.monotonic()
            call = fn.spawn(cfg, prompts[i::workers], i)
            calls.append((i, call, start))
            f.write(json.dumps({"shard": i, "function_call": call.object_id}) + "\n")
            f.flush()
    failures = []
    for i, call, start in calls:
        try:
            result = call.get()
            seconds = result["seconds"]
            notes = "Frozen paired code test control, measured worker runtime"
            print(result["volume_result"], flush=True)
        except Exception as exc:
            seconds = min(nominal_seconds, time.monotonic() - start)
            notes = "Interrupted code control shard, bounded client elapsed estimate"
            failures.append(f"shard {i}: {exc}")
        compute_log.append("modal", "L40S", "draft_refine", str(freeze_path), seconds, notes=notes,
                           run_name=f"{run_name}_{i}")
    if failures:
        raise RuntimeError("\n".join(failures))


@app.function(
    gpu="L40S", cpu=2, memory=8192, timeout=_T3_VALIDATION_SECONDS,
    startup_timeout=_T3_VALIDATION_STARTUP_SECONDS, retries=0,
    max_containers=2, scaledown_window=2, volumes={"/vol": volume},
    secrets=[modal.Secret.from_name("huggingface")],
    env={"HF_HUB_DISABLE_XET": "1"},
)
def run_t3_refine_shard(cfg: dict, drafts: list[dict], index: int) -> dict:
    """Refine already cut cached drafts with LLaDA. Phi-2 is not loaded."""
    import json
    import sys

    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModel, AutoTokenizer

    sys.path.insert(0, "/root/guide_src")
    from guide.code_validation import refine_rows
    from guide.refine import MODEL_ID

    started = time.monotonic()
    destination = Path("/vol/results") / cfg["run_name"] / f"shard_{index}.json"
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite {destination}")
    snapshot = Path(snapshot_download(MODEL_ID, revision=cfg["assets"]["llada"]))
    if snapshot.name != cfg["assets"]["llada"]:
        raise ValueError("LLaDA snapshot differs from the pinned revision")
    tokenizer = AutoTokenizer.from_pretrained(snapshot, trust_remote_code=True)
    refiner = AutoModel.from_pretrained(snapshot, trust_remote_code=True, torch_dtype=torch.bfloat16, device_map="auto")
    refiner.eval()
    edits = refine_rows(refiner, tokenizer, drafts, cfg["mask"], cfg["refine"]["steps"])
    report = {"run_name": cfg["run_name"], "shard": index, "seconds": time.monotonic() - started,
              "gpu": torch.cuda.get_device_name(), "phi2_revision": cfg["assets"]["phi2"],
              "llada_revision": snapshot.name, "source_sha": cfg["_git_sha"], "drafts": drafts, "edits": edits}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x") as f:
        json.dump(report, f)
    volume.commit()
    return report


@app.local_entrypoint()
def t3_heldout_cut_control(benchmark: str):
    """Rerun only SpecRef refinement on the cached held-out code drafts, cut by the v3 code stop."""
    import hashlib
    import json
    import shutil
    import subprocess
    import sys

    import yaml
    from transformers import AutoTokenizer

    sys.path.insert(0, str(ROOT / "src"))
    from guide import compute_log
    from guide.code_data import CODE_REVISIONS, CODE_SPLIT_SIZES, load_code_problems
    from guide.code_draft import cut_cached_draft
    from guide.code_prompt import EXTRACTION_VERSION, code_prompt
    from guide.pipeline import git_sha

    def sha(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    freeze_path = Path("configs/t3_code_freeze.yaml")
    receipt_path = Path("results/t3_code_freeze/validation_masks.json")
    for path in (freeze_path, receipt_path, Path("docs/decisions.md"), Path("src/guide/code_prompt.py")):
        if subprocess.check_output(["git", "show", f"HEAD:{path}"]) != path.read_bytes():
            raise ValueError(f"Commit {path} before launching")
    freeze = yaml.safe_load(freeze_path.read_text())
    if (freeze["draft"]["extraction"] != EXTRACTION_VERSION or benchmark not in {"humaneval", "mbpp"}
            or "extraction v3" not in Path("docs/decisions.md").read_text()):
        raise ValueError("The committed freeze must name extraction v3 and its decision entry")
    n = CODE_SPLIT_SIZES[benchmark, "test"]
    if freeze["data"][benchmark] != {"split": "test", "revision": CODE_REVISIONS[benchmark], "n": n}:
        raise ValueError("Benchmark revision or cohort changed after freeze")

    source = ROOT / "results" / f"t3b_{benchmark}_specref_test"
    old = json.loads((source / "base_summary.json").read_text())
    drafts = {}
    for evidence in old["shards"]:
        path = source / f"shard_{evidence['shard']}.json"
        if sha(path) != evidence["sha256"]:
            raise ValueError(f"{path} differs from its graded v2 receipt")
        raw = json.loads(path.read_text())
        if raw["phi2_revision"] != freeze["draft"]["revision"]:
            raise ValueError("Cached drafts use a different Phi-2 revision")
        drafts.update({row["id"]: row for row in raw["drafts"]})
    problems = sorted(load_code_problems(benchmark, "test", settings_frozen=True), key=lambda p: p.id)
    if sorted(drafts) != [p.id for p in problems] or any(drafts[p.id]["prompt"] != code_prompt(p) for p in problems):
        raise ValueError("Cached drafts do not cover the frozen cohort and prompts")
    phi = AutoTokenizer.from_pretrained(freeze["draft"]["model"], revision=freeze["draft"]["revision"],
                                        local_files_only=True)
    rows = [cut_cached_draft(drafts[p.id], phi) for p in problems]

    workers = 2
    rate = compute_log.price_per_hour("modal", "L40S")
    nominal_seconds = _T3_VALIDATION_SECONDS + _T3_VALIDATION_STARTUP_SECONDS + 2
    reserve = workers * nominal_seconds * (rate / 3600 + 2 * 0.0000131 + 8 * 0.00000222)
    spent = compute_log.spent_this_month("modal")
    ceiling = float(os.environ.get("GUIDE_MONTHLY_BUDGET_USD", "30"))
    if rate <= 0 or spent + reserve > ceiling:
        raise RuntimeError(f"The {benchmark} refinement shards exceed the unreserved monthly GPU budget")
    run_name = f"t3b_{benchmark}_specref_cut_test"
    out = ROOT / "results" / run_name
    launcher_sha = git_sha()
    if len(launcher_sha) != 7:
        raise ValueError("Commit the launcher before launching")
    out.mkdir(parents=True, exist_ok=False)
    for name in ("canonical.json", "spot_check_selection.json"):
        shutil.copyfile(source / name, out / name)
    prompts = [{"id": p.id, "prompt": code_prompt(p)} for p in problems]
    cfg = {"assets": {"phi2": freeze["draft"]["revision"], "llada": freeze["refine"]["revision"]},
           "draft": freeze["draft"], "refine": freeze["refine"], "mask": freeze["policies"]["specref"]["mask"],
           "run_name": run_name, "_git_sha": launcher_sha, "validation": {"shards": workers}}
    launch = {"config": cfg, "benchmark": benchmark, "split": "test", "dataset_revision": CODE_REVISIONS[benchmark],
              "freeze_config_sha256": sha(freeze_path), "mask_receipt_sha256": sha(receipt_path),
              "ids": [p.id for p in problems], "monthly_logged_usd": spent, "combined_reserve_usd": reserve,
              "prompts_sha256": hashlib.sha256(json.dumps(prompts).encode()).hexdigest(),
              "source_run": source.name, "source_shards_sha256": {e["shard"]: e["sha256"] for e in old["shards"]},
              "drafts_cut": sum(r["cut_from_tokens"] != len(r["token_ids"]) for r in rows),
              "draft_tokens": {"before": sum(r["cut_from_tokens"] for r in rows),
                               "after": sum(len(r["token_ids"]) for r in rows)}}
    with (out / "launch.json").open("x") as f:
        json.dump(launch, f, indent=2)
        f.write("\n")
    print(f"{benchmark}: {launch['drafts_cut']} of {n} cached drafts cut, tokens {launch['draft_tokens']}. "
          f"USD {spent:.2f} logged, USD {reserve:.2f} reserved.", flush=True)

    calls = []
    with (out / "calls.jsonl").open("x") as f:
        for i in range(workers):
            call = run_t3_refine_shard.spawn(cfg, rows[i::workers], i)
            calls.append((i, call, time.monotonic()))
            f.write(json.dumps({"shard": i, "function_call": call.object_id}) + "\n")
            f.flush()
    failures = []
    for i, call, start in calls:
        try:
            report = call.get()
            seconds = report["seconds"]
            notes = "Refine-only SpecRef on cut cached code drafts (extraction v3), measured worker runtime"
            with (out / f"shard_{i}.json").open("x") as f:
                json.dump(report, f)
        except Exception as exc:
            seconds = min(nominal_seconds, time.monotonic() - start)
            notes = "Interrupted refine-only code shard, bounded client elapsed estimate"
            failures.append(f"shard {i}: {exc}")
        compute_log.append("modal", "L40S", "refine", str(freeze_path), seconds, notes=notes, run_name=f"{run_name}_{i}")
    if failures:
        raise RuntimeError("\n".join(failures))


_T7_STARTUP_SECONDS = 120
_T7_SCALEDOWN_SECONDS = 2


@app.function(gpu="L40S", cpu=2, memory=8192, timeout=1800, startup_timeout=_T7_STARTUP_SECONDS,
              retries=0, max_containers=1, scaledown_window=_T7_SCALEDOWN_SECONDS, volumes={"/vol": volume},
              secrets=[modal.Secret.from_name("huggingface")], env={"HF_HUB_DISABLE_XET": "1"})
def run_t7_oracle(launch: dict, records: list[dict]) -> dict:
    """Refine reviewed masks on the pinned GSM8K development drafts."""
    import hashlib
    import json
    import sys

    import torch
    import transformers
    from huggingface_hub import snapshot_download

    sys.path.insert(0, "/root/guide_src")
    from guide.answers import SCORER_VERSION
    from guide.refine import MODEL_ID
    from guide.t7_oracle import records_sha256, refine_oracle

    started = time.monotonic()
    run_name = f"rq9_oracle_{launch['plan_sha256'][:16]}"
    if launch["run_name"] != run_name or not launch["plan_sha256"].isalnum():
        raise ValueError("Unexpected T7 run name")
    result = {"run_name": run_name, "plan_sha256": launch["plan_sha256"],
              "llada_revision": launch["llada_revision"], "gpu": torch.cuda.get_device_name(),
              "torch": str(torch.__version__), "transformers": transformers.__version__}
    out = Path("/vol/results") / run_name
    try:
        out.mkdir(parents=True, exist_ok=False)
        if records_sha256(records) != launch["records_sha256"] or SCORER_VERSION != launch["scorer"]:
            raise ValueError("Oracle input or scorer differs from the approved launch")
        if any(result[key] != value for key, value in launch["reference_runtime"].items()):
            raise ValueError("GPU or package version differs from the frozen T2 runtime")
        for name, sha in launch["source_sha256"].items():
            if hashlib.sha256((Path("/root/guide_src/guide") / name).read_bytes()).hexdigest() != sha:
                raise ValueError(f"{name} differs from the frozen reference implementation")
        cache = Path(launch["remote_cache"])
        raw = cache.read_bytes()
        if hashlib.sha256(raw).hexdigest() != launch["drafts"]:
            raise ValueError("Modal draft cache differs from the verified local cache")
        drafts = {row["id"]: row for row in map(json.loads, raw.splitlines())}
        snapshot = Path(snapshot_download(MODEL_ID, revision=launch["llada_revision"]))
        if snapshot.name != launch["llada_revision"]:
            raise ValueError("LLaDA snapshot differs from the approved launch")
        tokenizer = transformers.AutoTokenizer.from_pretrained(snapshot, trust_remote_code=True)
        model = transformers.AutoModel.from_pretrained(
            snapshot, trust_remote_code=True, torch_dtype=torch.bfloat16, device_map="auto",
        )
        model.eval()
        result["rows"] = list(refine_oracle(records, drafts, model, tokenizer, launch["config"]["refine"]))
        result["seconds"] = time.monotonic() - started
        with (out / "result.json").open("x") as f:
            json.dump(result, f, allow_nan=False)
        volume.commit()
    except Exception as exc:
        result.pop("rows", None)
        result.update(error=f"{type(exc).__name__}: {exc}", seconds=time.monotonic() - started)
    return result


@app.local_entrypoint()
def t7_oracle(packet: str, drafts: str, labels: str, alignment_review: str, plan: str, cost: str,
               budget_approval: str):
    """Launch the reviewed T7 oracle plan after confirming its reserve and approval."""
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    from t7_oracle_launch import launch_job

    def spawn(launch, records):
        timeout = launch["budget_check_seconds"] - _T7_STARTUP_SECONDS - _T7_SCALEDOWN_SECONDS
        return run_t7_oracle.with_options(timeout=timeout).spawn(launch, records)

    launch_job(spawn, packet, drafts, labels, alignment_review, plan, cost, budget_approval)


_T5_PB_STARTUP_SECONDS = 120
_T5_PB_EXECUTION_SECONDS = 1200
_T5_PB_IDLE_SECONDS = 2


@app.function(gpu="L40S", cpu=2, memory=8192, timeout=_T5_PB_EXECUTION_SECONDS,
              startup_timeout=_T5_PB_STARTUP_SECONDS, retries=0, max_containers=1,
              scaledown_window=_T5_PB_IDLE_SECONDS, env=CACHED_ASSET_ENV, volumes={"/vol": volume})
def run_t5_teacher_forced(rows: list[dict], revision: str) -> dict:
    """Frozen T1 Phi-2 feature pass (4-bit, offline snapshot) on given solution texts, no generation."""
    import json
    import sys

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    sys.path.insert(0, "/root/guide_src")
    from guide.processbench import teacher_forced_features

    started = time.monotonic()
    prepared = json.loads(Path("/vol/t1_assets/prepared.json").read_text())
    if prepared["revision"] != revision or prepared["model"] != "microsoft/phi-2":
        raise ValueError("Prepared Phi-2 assets differ from the frozen T1 revision")
    snapshot = Path("/vol/t1_assets/hub/models--microsoft--phi-2/snapshots") / revision
    tok = AutoTokenizer.from_pretrained(snapshot, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        snapshot, local_files_only=True, device_map="auto", torch_dtype=torch.float16,
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16),
    )
    model.eval()
    loaded = time.monotonic()
    out, hidden = [], {}
    for row in rows:
        features = teacher_forced_features(model, tok, row["question"], row["draft"])
        hidden[row["id"]] = features.pop("_line_hidden")
        out.append({**row, **features})
    return {"rows": out, "hidden": hidden, "gpu": torch.cuda.get_device_name(), "torch": str(torch.__version__),
            "model_load_seconds": loaded - started, "feature_seconds": time.monotonic() - loaded}


@app.local_entrypoint()
def t5_processbench_features(rows: str, out_dir: str):
    """Phi-2 teacher-forced features for the prepared ProcessBench GSM8K rows (T5, RQ6)."""
    import hashlib
    import json
    import sys

    import numpy as np

    sys.path.insert(0, str(ROOT / "src"))
    from guide import compute_log

    revision = "810d367871c1d460086d9f82db8696f2e0a0fcd0"
    out = Path(out_dir)
    if (out / "drafts.jsonl").exists():
        raise FileExistsError(f"Features already exist in {out}")
    raw = Path(rows).read_bytes()
    items = [json.loads(line) for line in raw.splitlines()]
    rate = compute_log.price_per_hour("modal", "L40S")
    max_seconds = _T5_PB_STARTUP_SECONDS + _T5_PB_EXECUTION_SECONDS + _T5_PB_IDLE_SECONDS
    upper_cost = max_seconds * (rate / 3600 + 2 * 0.0000131 + 8 * 0.00000222)
    budget = float(os.environ.get("GUIDE_MONTHLY_BUDGET_USD", "30"))
    spent = compute_log.spent_this_month("modal")
    if rate <= 0 or spent + upper_cost > budget:
        raise RuntimeError(f"ProcessBench features could cost ${upper_cost:.2f}; ${spent:.2f} of ${budget:.2f} spent")
    print(f"One L40S, {len(items)} solutions, at most {max_seconds}s (ceiling ${upper_cost:.2f}); ${spent:.2f} logged")
    now = time.monotonic()
    try:
        report = run_t5_teacher_forced.remote(items, revision)
    finally:
        compute = compute_log.append("modal", "L40S", "teacher_forced", "configs/draft_gsm8k_train.yaml",
                                     time.monotonic() - now, run_name="t5_processbench_gsm8k_features",
                                     notes="T5 ProcessBench GSM8K: Phi-2 teacher-forced features on 400 given solutions")
    out.mkdir(parents=True, exist_ok=True)
    with (out / "drafts.jsonl").open("x") as f:
        f.writelines(json.dumps(row) + "\n" for row in report.pop("rows"))
    np.savez_compressed(out / "line_hidden.npz", **report.pop("hidden"))
    receipt = {**report, "rows_sha256": hashlib.sha256(raw).hexdigest(), "phi2_revision": revision,
               "drafts_sha256": hashlib.sha256((out / "drafts.jsonl").read_bytes()).hexdigest(),
               "hidden_sha256": hashlib.sha256((out / "line_hidden.npz").read_bytes()).hexdigest(),
               "compute_log": compute}
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


@app.function(gpu="L40S", cpu=2, memory=8192, timeout=3600, startup_timeout=_T7_STARTUP_SECONDS,
              retries=0, max_containers=1, scaledown_window=_T7_SCALEDOWN_SECONDS, volumes={"/vol": volume},
              secrets=[modal.Secret.from_name("huggingface")], env={"HF_HUB_DISABLE_XET": "1"})
def run_t5_refine(launch: dict, records: list[dict]) -> dict:
    """Refine approved T5 masks on the frozen development or test cohort."""
    import hashlib
    import json
    import sys

    import torch
    import transformers
    from huggingface_hub import snapshot_download

    sys.path.insert(0, "/root/guide_src")
    from guide.answers import SCORER_VERSION
    from guide.refine import MODEL_ID
    from guide.t5_refine import checkpoint_rows, refine_arms, write_atomic_json

    started = time.monotonic()
    result = {"run_name": launch["run_name"], "plan_sha256": launch["plan_sha256"],
              "llada_revision": launch["llada_revision"], "gpu": torch.cuda.get_device_name(),
              "torch": str(torch.__version__), "transformers": transformers.__version__}
    try:
        digest = hashlib.sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        if digest != launch["records_sha256"] or SCORER_VERSION != launch["scorer"]:
            raise ValueError("Plan records or scorer differ from the launch")
        if any(result[key] != value for key, value in launch["reference_runtime"].items()):
            raise ValueError("GPU or package version differs from the frozen T2 runtime")
        for name, sha in launch["source_sha256"].items():
            if hashlib.sha256((Path("/root/guide_src/guide") / name).read_bytes()).hexdigest() != sha:
                raise ValueError(f"{name} differs from the frozen reference implementation")
        raw = Path(launch["remote_cache"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != launch["drafts"]:
            raise ValueError("Modal draft cache differs from the verified local cache")
        drafts = {row["id"]: row for row in map(json.loads, raw.splitlines())}
        snapshot = Path(snapshot_download(MODEL_ID, revision=launch["llada_revision"]))
        tokenizer = transformers.AutoTokenizer.from_pretrained(snapshot, trust_remote_code=True)
        model = transformers.AutoModel.from_pretrained(snapshot, trust_remote_code=True,
                                                       torch_dtype=torch.bfloat16, device_map="auto")
        model.eval()
        def refine_batch(batch):
            return refine_arms(batch, drafts, model, tokenizer, launch["config"]["refine"])

        test = launch["config"]["data"]["split"] == "test"
        if test:
            def persist():
                volume.commit()
                print("Committed a completed T5 batch", flush=True)

            checkpoint_dir = Path("/vol/results/t5_checkpoints") / launch["plan_sha256"]
            result["rows"], result["resumed_rows"] = checkpoint_rows(
                checkpoint_dir, launch["plan_sha256"], records, refine_batch, persist)
        else:
            result["rows"] = list(refine_batch(records))
        result["seconds"] = time.monotonic() - started
        if test:
            out = Path("/vol/results") / launch["run_name"]
            out.mkdir(parents=True, exist_ok=False)
            result["call_id"] = modal.current_function_call_id()
            write_atomic_json(out / "result.json", result)
            volume.commit()
    except Exception as exc:
        result.pop("rows", None)
        result.update(error=f"{type(exc).__name__}: {exc}", seconds=time.monotonic() - started)
    return result


@app.local_entrypoint()
def t5_refine(plan: str, approval: str, drafts: str = "", attempt: int = 1):
    """Launch a committed T5 refinement plan after its budget and approval checks."""
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    from t5_refine import launch_job

    def spawn(launch, records):
        timeout = launch["budget_check_seconds"] - _T7_STARTUP_SECONDS - _T7_SCALEDOWN_SECONDS
        return run_t5_refine.with_options(timeout=timeout).spawn(launch, records)

    launch_job(spawn, plan, approval, drafts, attempt)


_T3C_STARTUP_SECONDS = 180
_T3C_TASK_SECONDS = 7200 - _T3C_STARTUP_SECONDS
t3c_volume = modal.Volume.from_name("guide-t3c-data", create_if_missing=True)
t3c_image = image.add_local_dir(ROOT / "scripts", "/root/guide_scripts")
t3c_app = modal.App("guide-t3c", image=t3c_image)


@t3c_app.function(
    gpu="L40S", cpu=2, memory=8192, timeout=_T3C_TASK_SECONDS,
    startup_timeout=_T3C_STARTUP_SECONDS, retries=0, max_containers=1, scaledown_window=2,
    volumes={"/t3c": t3c_volume}, env={"HF_HOME": "/t3c/hf", "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1"},
)
def run_t3c_modal(plan_hash: str, work_seconds: int) -> dict:
    """Run staged T3-C inputs and persist completed checkpoints on the volume."""
    import sys

    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModel, AutoTokenizer

    sys.path[:0] = ["/root/guide_src", "/root/guide_scripts"]
    from t3c import fingerprint, read
    from t3c_modal_support import complete_item, work_items

    started = time.monotonic()
    if not 1 <= work_seconds <= _T3C_TASK_SECONDS:
        raise ValueError("Invalid T3-C task time allowance")
    source = read(Path("/t3c/plans") / f"{plan_hash}.json")
    manifest = source["manifest"]
    if fingerprint(manifest) != plan_hash or source["cohorts"].keys() != manifest["cohorts"].keys():
        raise ValueError("T3-C staged inputs differ from the requested plan")
    destination = Path("/t3c/runs") / plan_hash
    pending = list(work_items(manifest, source["cohorts"], destination))
    if not pending:
        return {"completed": True, "new_checkpoints": 0, "seconds": time.monotonic() - started}
    refine = manifest["settings"]["refine"]
    snapshot = Path(snapshot_download(refine["model"], revision=refine["revision"]))
    if snapshot.name != refine["revision"]:
        raise ValueError("LLaDA snapshot differs from the freeze")
    tokenizer = AutoTokenizer.from_pretrained(snapshot, trust_remote_code=True)
    model = AutoModel.from_pretrained(snapshot, trust_remote_code=True,
                                      torch_dtype=torch.bfloat16, device_map="auto").eval()
    finished = 0
    for item in pending:
        if time.monotonic() - started >= work_seconds - 20:
            break
        complete_item(item, model, tokenizer, refine)
        finished += 1
        if finished % 16 == 0:
            t3c_volume.commit()
    t3c_volume.commit()
    return {"completed": finished == len(pending), "new_checkpoints": finished,
            "seconds": time.monotonic() - started}


@t3c_app.local_entrypoint()
def t3c_modal(
    manifest: str = "results/t3_code_freeze/t3c_manifest.json",
    results: str = "results",
    launch: bool = False,
    collect_only: bool = False,
    workspace_remaining_usd: float = 0.0,
):
    """Preflight T3-C, or explicitly launch and collect its separate Modal run."""
    import csv
    import io
    import sys

    sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
    from t3c import encode, fingerprint, heldout, preflight, read
    from t3c_modal_support import collect

    from guide import compute_log

    path = Path(manifest)
    plan = read(path)
    if plan != preflight():
        raise ValueError("T3-C manifest differs from the replayed preflight")
    plan_hash = fingerprint(plan)
    destination = f"runs/{plan_hash}"
    if launch and collect_only:
        raise ValueError("Choose either launch or collect-only")
    if collect_only:
        collect(t3c_volume, destination, Path(results))
        return
    if not launch:
        print(f"Replayed T3-C manifest {plan_hash}. No GPU submitted.")
        return

    ledger = ROOT / "docs" / "compute_log_t3c_modal.csv"
    if compute_log.log_path().resolve() != ledger.resolve():
        raise ValueError("Set GUIDE_COMPUTE_LOG to the separate T3-C ledger before launch")
    with ledger.open() as source:
        spent_seconds = sum(float(row["seconds"]) for row in csv.DictReader(source)
                            if row["job"] == "t3c_refine" and row["platform"] == "modal")
    allowance = 7200 - int(spent_seconds) - _T3C_STARTUP_SECONDS
    if allowance <= 20:
        raise ValueError("The 2.00 GPU-hour T3-C allowance is exhausted")
    rate = compute_log.price_per_hour("modal", "L40S")
    ceiling = float(os.environ.get("GUIDE_MONTHLY_BUDGET_USD", "30"))
    reserve = (allowance + _T3C_STARTUP_SECONDS) * (rate / 3600 + 2 * 0.0000131 + 8 * 0.00000222)
    if rate <= 0 or not reserve <= min(ceiling - compute_log.spent_this_month(), workspace_remaining_usd):
        raise ValueError(f"T3-C requires a USD {reserve:.2f} reservation within the ledger and workspace balances")
    staged = {"manifest": plan, "cohorts": {name: heldout(name, plan["settings"])[0] for name in plan["cohorts"]}}
    with t3c_volume.batch_upload(force=True) as upload:
        upload.put_file(io.BytesIO(encode(staged).encode()), f"plans/{plan_hash}.json")
    call = run_t3c_modal.with_options(timeout=allowance).spawn(plan_hash, allowance)
    print(f"T3-C Modal call {call.object_id}", flush=True)
    seconds = allowance + _T3C_STARTUP_SECONDS
    try:
        report = call.get()
        seconds = min(seconds, report["seconds"] + _T3C_STARTUP_SECONDS)
    finally:
        compute_log.append("modal", "L40S", "t3c_refine", str(path), seconds,
                           notes=f"T3-C reservation accounting, including startup allowance. {call.object_id}",
                           run_name=f"t3c_{plan_hash[:12]}")
    collect(t3c_volume, destination, Path(results))
    print(report)


@t3c_app.function(
    gpu="L40S", cpu=2, memory=8192, timeout=540, startup_timeout=180,
    retries=0, max_containers=1, scaledown_window=2,
    volumes={"/t3c": t3c_volume}, env={"HF_HOME": "/t3c/hf", "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1"},
)
def run_t3d_validation(staged, staged_hash):
    """Execute only the committed T3-D MBPP validation plan on the shared model cache."""
    import sys

    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModel, AutoTokenizer

    sys.path[:0] = ["/root/guide_src", "/root/guide_scripts"]
    from t3c import fingerprint
    from t3d_validation import refine_validation

    started = time.monotonic()
    plan = staged["plan"]
    if (fingerprint(staged) != staged_hash or plan["config"]["data"]["split"] != "validation"
            or plan["config"]["data"]["dataset"] != "mbpp"):
        raise ValueError("Worker requires the sealed T3-D MBPP validation inputs")
    refine = staged["refine"]
    snapshot = Path(snapshot_download(refine["model"], revision=refine["revision"]))
    if snapshot.name != refine["revision"]:
        raise ValueError("LLaDA snapshot differs from the freeze")
    tokenizer = AutoTokenizer.from_pretrained(snapshot, trust_remote_code=True)
    model = AutoModel.from_pretrained(snapshot, trust_remote_code=True,
                                      torch_dtype=torch.bfloat16, device_map="auto").eval()
    records = refine_validation(staged, Path("/t3c/t3d_validation"), tokenizer, model, t3c_volume.commit)
    return {"staged_sha256": staged_hash, "per_problem": records,
            "worker_seconds": time.monotonic() - started, "gpu": torch.cuda.get_device_name(),
            "call_id": modal.current_function_call_id()}


@t3c_app.local_entrypoint()
def t3d_validation(
    config: str = "configs/t3d_validation.yaml",
    plan: str = "results/t3d_validation/mask_plan.json",
    launch: bool = False,
    call_id: str = "",
):
    """Replay the validation plan, submit explicitly, or recover a completed call."""
    import subprocess
    import sys

    sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
    from t3_grade_control import save
    from t3c import fingerprint
    from t3d_validation import staged_inputs

    from guide import compute_log

    config_path, plan_path = Path(config), Path(plan)
    staged = staged_inputs(config_path, plan_path)
    bound = fingerprint(staged)
    if launch and call_id:
        raise ValueError("Choose either launch or call recovery")
    if not launch and not call_id:
        print(f"Replayed T3-D validation inputs {bound}. No GPU submitted.")
        return
    result_path = plan_path.parent / "refinement.json"
    if call_id:
        result = modal.FunctionCall.from_id(call_id).get()
    else:
        if result_path.exists():
            raise FileExistsError(f"Validation already collected at {result_path}")
        for path in (config_path, plan_path, Path("modal_app.py"), Path("scripts/t3d_validation.py"),
                     Path("docs/decisions.md"), *map(Path, staged["plan"]["sources_sha256"])):
            committed = subprocess.check_output(["git", "show", f"HEAD:{path}"])
            if committed != path.read_bytes():
                raise ValueError(f"Commit {path} before submitting the T3-D validation plan")
        limits = staged["plan"]["config"]["modal"]
        ledger = Path(limits["compute_ledger"])
        if compute_log.log_path().resolve() != ledger.resolve():
            raise ValueError("Set GUIDE_COMPUTE_LOG to the separate T3-D ledger")
        if (limits["gpu"], limits["startup_seconds"], limits["execution_seconds"]) != ("L40S", 180, 540):
            raise ValueError("T3-D reservation must match the worker time limits")
        reservation = limits["execution_seconds"] + limits["startup_seconds"]
        rate = compute_log.price_per_hour("modal", limits["gpu"])
        reserve = reservation * (rate / 3600 + 2 * 0.0000131 + 8 * 0.00000222)
        monthly = float(os.environ.get("GUIDE_MONTHLY_BUDGET_USD", "30"))
        if rate <= 0 or compute_log.spent_this_month() + reserve > monthly:
            raise ValueError("T3-D reserve exceeds the separate monthly ledger cap")
        call = run_t3d_validation.spawn(staged, bound)
        seconds = reservation
        print(f"T3-D validation call {call.object_id}", flush=True)
        try:
            result = call.get()
            seconds = min(reservation, result["worker_seconds"] + limits["startup_seconds"])
        finally:
            compute_log.append("modal", limits["gpu"], "t3d_validation", config, seconds,
                               notes=f"Worker runtime plus startup allowance, capped at reservation. {call.object_id}",
                               run_name="t3d_validation")
    if result["staged_sha256"] != bound:
        raise ValueError("Recovered T3-D result differs from the staging hash")
    save(result_path, result)
    print(f"Collected {len(result['per_problem'])} validation drafts in {result['worker_seconds']:.1f} worker seconds.")


@t3c_app.function(
    gpu="L40S", cpu=2, memory=8192, timeout=1620, startup_timeout=180,
    retries=0, max_containers=1, scaledown_window=2,
    volumes={"/t3c": t3c_volume}, env={"HF_HOME": "/t3c/hf", "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1"},
)
def run_t3d_heldout(staged_hash):
    """Refine only the approved MBPP exact-count masks."""
    import sys

    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModel, AutoTokenizer

    sys.path[:0] = ["/root/guide_src", "/root/guide_scripts"]
    from t3c import fingerprint, read
    from t3d_heldout import execute

    started = time.monotonic()
    root = Path("/t3c/t3d_heldout")
    staged = read(root / f"{staged_hash}.json")
    if fingerprint(staged) != staged_hash:
        raise ValueError("T3-D held-out staged input hash differs")
    refine = staged["refine"]
    snapshot = Path(snapshot_download(refine["model"], revision=refine["revision"]))
    if snapshot.name != refine["revision"]:
        raise ValueError("LLaDA snapshot differs from the freeze")
    tokenizer = AutoTokenizer.from_pretrained(snapshot, trust_remote_code=True)
    model = AutoModel.from_pretrained(snapshot, trust_remote_code=True,
                                      torch_dtype=torch.bfloat16, device_map="auto").eval()
    records = execute(staged, root / staged_hash, tokenizer, model, t3c_volume.commit)
    return {"staged_sha256": staged_hash, "per_problem": records,
            "worker_seconds": time.monotonic() - started, "gpu": torch.cuda.get_device_name(),
            "call_id": modal.current_function_call_id()}


@t3c_app.local_entrypoint()
def t3d_heldout(launch: bool = False, call_id: str = ""):
    """Replay, launch or collect the approved MBPP T3-D experiment."""
    import csv
    import io
    import subprocess
    import sys

    sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
    from t3_grade_control import save
    from t3c import encode, fingerprint, read
    from t3d_heldout import APPROVAL, FREEZE, materialize

    from guide import compute_log

    staged = materialize()
    bound = fingerprint(staged)
    directory = Path("results/t3d_mbpp_test")
    directory.mkdir(parents=True, exist_ok=True)
    save(directory / "mask_plan.json", {key: value for key, value in staged.items() if key != "drafts"})
    if launch and call_id:
        raise ValueError("Choose launch or call recovery")
    if not launch and not call_id:
        print(f"Replayed {len(staged['drafts'])} frozen drafts. Staging SHA-256 {bound}. No GPU submitted.")
        return
    output = directory / "refinement.json"
    if call_id:
        result = modal.FunctionCall.from_id(call_id).get()
    else:
        if output.exists():
            raise FileExistsError(f"Held-out run already collected at {output}")
        for path in (APPROVAL, FREEZE, Path("scripts/t3d_heldout.py"), Path("modal_app.py")):
            if subprocess.check_output(["git", "show", f"HEAD:{path}"]) != path.read_bytes():
                raise ValueError(f"Commit {path} before launching T3-D")
        ledger = Path(read(FREEZE)["config"]["execution"]["compute_ledger"])
        if compute_log.log_path().resolve() != ledger.resolve():
            raise ValueError("Set GUIDE_COMPUTE_LOG to the separate T3-D ledger")
        with ledger.open() as src:
            spent = sum(float(row["seconds"]) for row in csv.DictReader(src) if row["job"] == "t3d_heldout")
        reservation = read(APPROVAL)["gpu_seconds"]
        allowance = int(reservation - spent - 180)
        rate = compute_log.price_per_hour("modal", "L40S")
        reserve = (allowance + 180) * (rate / 3600 + 2 * 0.0000131 + 8 * 0.00000222)
        if allowance <= 0 or allowance > 1620 or rate <= 0 or (
            compute_log.spent_this_month() + reserve > float(os.environ.get("GUIDE_MONTHLY_BUDGET_USD", "30"))
        ):
            raise ValueError("T3-D held-out reservation exceeds the approved or monthly allowance")
        with t3c_volume.batch_upload(force=True) as upload:
            upload.put_file(io.BytesIO(encode(staged).encode()), f"t3d_heldout/{bound}.json")
        call = run_t3d_heldout.with_options(timeout=allowance).spawn(bound)
        print(f"T3-D held-out call {call.object_id}", flush=True)
        seconds = allowance + 180
        try:
            result = call.get()
            seconds = min(seconds, result["worker_seconds"] + 180)
        finally:
            compute_log.append("modal", "L40S", "t3d_heldout", str(FREEZE), seconds, run_name="t3d_mbpp_test",
                               notes=f"Worker runtime plus startup allowance, capped at reservation. {call.object_id}")
    if result["staged_sha256"] != bound or len(result["per_problem"]) != len(staged["drafts"]):
        raise ValueError("Recovered T3-D result differs from the frozen cohort")
    save(output, result)
    print(f"Collected {len(result['per_problem'])} held-out drafts in {result['worker_seconds']:.1f} seconds.")
