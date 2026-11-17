"""Run experiment stages on Modal GPUs.

    modal run modal_app.py --config configs/specref_topk.yaml

Setup (once per person): `pip install modal && modal setup`, then create a
Hugging Face secret:  modal secret create huggingface HF_TOKEN=<token>
The cache (drafts, features) and results live on the Modal volume "guide-data";
download results with:  modal volume get guide-data results/<run_name> results/
A monthly budget check runs before every launch (GUIDE_MONTHLY_BUDGET_USD).
"""
from __future__ import annotations

import time
from pathlib import Path

import modal

ROOT = Path(__file__).parent
GPU = "A10G"  # change per config if needed; prices in configs/compute_prices.yaml

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("torch==2.4.1", "transformers==4.46.3", "accelerate==1.1.1", "bitsandbytes==0.44.1",
                 "datasets==3.1.0", "pyyaml", "numpy<2.1", "pandas")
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
    out = {"draft": run_draft, "refine": run_refine}[cfg["stage"]](cfg)
    volume.commit()
    return str(out)


@app.local_entrypoint()
def main(config: str):
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    from guide import compute_log
    from guide.config import load_config

    compute_log.check_budget("modal")
    cfg = load_config(config)
    t0 = time.time()
    out = run_stage.remote(cfg)
    row = compute_log.append("modal", GPU, cfg["stage"], config, time.time() - t0)
    print(f"done: {out}  ({row['gpu_hours']} GPU-h, ~${row['usd_estimate']})")
