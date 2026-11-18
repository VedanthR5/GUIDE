"""GPU usage log (feeds the midway/final 'Thought-Experiment on Compute').

Every GPU job appends one row to docs/compute_log.csv. A budget check runs
before Modal launches (GUIDE_MONTHLY_BUDGET_USD, default 30).
"""
from __future__ import annotations

import csv
import datetime as dt
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "docs" / "compute_log.csv"


def log_path() -> Path:
    """docs/compute_log.csv, or GUIDE_COMPUTE_LOG if set (the Colab notebook keeps its log on Google Drive,
    since the Colab copy of the repo is deleted when the session ends)."""
    return Path(os.environ.get("GUIDE_COMPUTE_LOG") or LOG)
FIELDS = ["date", "user", "platform", "gpu", "job", "config", "run_name", "seconds", "gpu_hours", "usd_estimate", "notes"]


def price_per_hour(platform: str, gpu: str) -> float:
    prices = yaml.safe_load((ROOT / "configs" / "compute_prices.yaml").read_text())
    return float(prices.get(platform, {}).get(gpu, 0.0))


def append(platform: str, gpu: str, job: str, config: str, seconds: float, notes: str = "", run_name: str = "") -> dict:
    hours = seconds / 3600
    row = {
        "date": dt.date.today().isoformat(),
        "user": os.environ.get("GUIDE_USER", os.environ.get("USER", "unknown")),
        "platform": platform, "gpu": gpu, "job": job, "config": config, "run_name": run_name,
        "seconds": round(seconds, 1), "gpu_hours": round(hours, 4),
        "usd_estimate": round(hours * price_per_hour(platform, gpu), 4), "notes": notes,
    }
    LOG = log_path()
    LOG.parent.mkdir(parents=True, exist_ok=True)
    new = not LOG.exists() or not LOG.read_text().strip()
    if not new:
        with LOG.open() as f:
            header = next(csv.reader(f), [])
        if header != FIELDS:
            raise RuntimeError(f"{LOG} has columns {header}, expected {FIELDS}. Fix the header before logging.")
    with LOG.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow(row)
    return row


def spent_this_month(platform: str = "modal") -> float:
    LOG = log_path()
    if not LOG.exists():
        return 0.0
    month = dt.date.today().isoformat()[:7]
    with LOG.open() as f:
        return sum(float(r["usd_estimate"] or 0) for r in csv.DictReader(f)
                   if r["platform"] == platform and r["date"].startswith(month))


def check_budget(platform: str = "modal") -> None:
    budget = float(os.environ.get("GUIDE_MONTHLY_BUDGET_USD", "30"))
    spent = spent_this_month(platform)
    if spent >= budget:
        raise RuntimeError(f"{platform} budget reached: ${spent:.2f} of ${budget:.2f} this month. "
                           "Ask the team before raising GUIDE_MONTHLY_BUDGET_USD.")
