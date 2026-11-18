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
    if cfg.get("smoke_interrupt_after"):
        from guide.smoke import verify_resume
        out = verify_resume(cfg)
    else:
        out = {"draft": run_draft, "refine": run_refine}[cfg["stage"]](cfg)
    volume.commit()
    return str(out)


@app.local_entrypoint()
def main(config: str, wandb: bool = False):
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    from guide import compute_log
    from guide.config import load_config
    from guide.pipeline import git_sha

    if compute_log.price_per_hour("modal", GPU) <= 0:
        raise ValueError(f"No Modal rate for {GPU!r} in configs/compute_prices.yaml. Add a verified rate before launch.")
    compute_log.check_budget("modal")
    cfg = load_config(config)
    if wandb:
        cfg["wandb"]["enabled"] = True
    cfg["_git_sha"] = git_sha()  # the container has no .git, so record the commit here
    fn = run_stage
    if (cfg.get("wandb") or {}).get("enabled"):
        # Only W&B runs need the "wandb" secret, so people who don't use W&B never have to create it.
        fn = run_stage.with_options(secrets=[modal.Secret.from_name("huggingface"), modal.Secret.from_name("wandb")])
    t0 = time.time()
    out = fn.remote(cfg)
    row = compute_log.append("modal", GPU, cfg["stage"], config, time.time() - t0, run_name=cfg["run_name"])
    print(f"done: {out}  ({row['gpu_hours']} GPU-h, ~${row['usd_estimate']})")
