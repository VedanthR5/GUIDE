"""Run one experiment stage locally (Colab or a GPU box).

    python scripts/run.py --config configs/baseline_phi2_draft.yaml
    python scripts/run.py --config configs/specref_topk.yaml --wandb   # also log to W&B

On Modal use:  modal run modal_app.py --config <yaml>
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from guide import compute_log
from guide.config import load_config
from guide.pipeline import run_draft, run_refine


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--platform", default="colab", help="colab | modal | local (for the compute log)")
    ap.add_argument("--gpu", default="unknown", help="e.g. T4, L4, A10G, A100-40GB")
    ap.add_argument("--wandb", action="store_true", help="log this run to Weights & Biases (README)")
    args = ap.parse_args()

    cfg = load_config(args.config)
    if args.wandb:
        cfg["wandb"]["enabled"] = True
    stage = cfg["stage"]
    t0 = time.time()
    out = {"draft": run_draft, "refine": run_refine}[stage](cfg)
    secs = time.time() - t0
    row = compute_log.append(args.platform, args.gpu, stage, args.config, secs, run_name=cfg["run_name"])
    print(f"done: {out}  ({row['gpu_hours']} GPU-h, ~${row['usd_estimate']})")


if __name__ == "__main__":
    main()
