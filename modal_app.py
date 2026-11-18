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
def main(config: str, wandb: bool = False, prepare_cache: bool = False, cached_assets: bool = False):
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    from guide import compute_log
    from guide.config import load_config
    from guide.pipeline import git_sha

    cfg = load_config(config)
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
