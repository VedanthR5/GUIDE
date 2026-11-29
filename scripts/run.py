"""Run one experiment stage locally (Colab or a GPU box).

    python scripts/run.py --config configs/smoke_draft.yaml
    python scripts/run.py --config configs/smoke_refine.yaml --wandb   # also log to W&B
    # Colab: keep cache and results on Google Drive so a disconnect loses nothing, then rerun to resume
    python scripts/run.py --config <yaml> --platform colab --gpu A100-40GB \
        --cache /content/drive/MyDrive/GUIDE/cache --results /content/drive/MyDrive/GUIDE/results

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
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--config")
    source.add_argument("--t3c-manifest", type=Path)
    ap.add_argument("--benchmark", choices=("humaneval", "mbpp"))
    ap.add_argument("--policy")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--platform", default="colab", help="colab | modal | local (for the compute log)")
    ap.add_argument("--gpu", default="unknown", help="GPU name as on Modal's price list (configs/compute_prices.yaml), e.g. L4, L40S, A100-40GB")
    ap.add_argument("--wandb", action="store_true", help="log this run to Weights & Biases (README)")
    ap.add_argument("--cache", help="cache folder (default: cache/). On Colab, a Google Drive path survives disconnects")
    ap.add_argument("--results", help="results folder (default: results/). Copy finished runs back into the repo's results/")
    args = ap.parse_args()

    if args.t3c_manifest:
        from t3c import run

        if args.benchmark is None or args.policy is None or args.seed is None:
            ap.error("--t3c-manifest requires --benchmark, --policy and --seed")
        out = run(args, args.platform, args.gpu)
        print(f"done: {out}")
        return
    if any(value is not None for value in (args.benchmark, args.policy, args.seed)):
        ap.error("--benchmark, --policy and --seed require --t3c-manifest")

    cfg = load_config(args.config)
    if args.cache:
        cfg["paths"]["cache"] = args.cache
    if args.results:
        cfg["paths"]["results"] = args.results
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
