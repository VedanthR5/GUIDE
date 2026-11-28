"""Read every run in results/ into flat rows.

The results/<run>/ folders are the source of truth. results/index.csv is rebuilt from them
(`make index`) instead of being appended to, so reruns and deleted runs can't leave stale rows
and teammates can't conflict on it. scripts/make_tables.py reads the same rows.
"""
from __future__ import annotations

import csv
import io
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

COLUMNS = [
    "run_name", "date", "git_sha", "rq", "split", "final", "score", "rule", "rule_params", "specref_expand",
    "math_chars", "choose_from",    "steps", "seeds", "temperature", "target_share", "masked_share", "free_masked_share", "n",
    "a0", "a0_lo", "a0_hi", "a", "a_lo", "a_hi", "fix_rate", "f_lo", "f_hi", "break_rate", "b_lo", "b_hi",
    "seconds_per_problem", "forward_passes_mean", "gpu_hours", "usd", "ids_sha256", "drafts_sha256",
]
# Mask settings that define each rule (anything else in the mask block is shared).
RULE_PARAMS = {"topk": ["k"], "thresh": ["tau"], "graded": ["tau_lo", "w"], "soft": ["tau_lo", "w"],
               "random": ["frac"], "none": [], "fixed_count": ["count_from", "pick"]}


def run_costs(compute_log: Path) -> dict[str, tuple[float, float]]:
    """GPU hours and estimated USD per run name, summed over the compute log rows for that run."""
    costs: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    if compute_log.exists():
        with compute_log.open() as f:
            for r in csv.DictReader(f):
                if r.get("run_name"):
                    costs[r["run_name"]][0] += float(r.get("gpu_hours") or 0)
                    costs[r["run_name"]][1] += float(r.get("usd_estimate") or 0)
    return {k: (v[0], v[1]) for k, v in costs.items()}


def _ci(m: dict, key: str) -> tuple[float | None, float | None]:
    v = m.get(key)
    return (v[0], v[1]) if v else (None, None)


def load_runs(results_dir: Path, compute_log: Path | None = None) -> list[dict]:
    """One row per results/<run>/ that has metrics.json and manifest.json, sorted by date then name."""
    costs = run_costs(compute_log) if compute_log else {}
    rows = []
    for mpath in sorted(Path(results_dir).glob("*/metrics.json")):
        man_path = mpath.parent / "manifest.json"
        if not man_path.exists():
            continue
        m = json.loads(mpath.read_text())
        man = json.loads(man_path.read_text())
        cfg = man.get("config", {})
        mask, ref = cfg.get("mask", {}), cfg.get("refine", {})
        rule = mask.get("name", "")
        name = cfg.get("run_name", mpath.parent.name)
        gpu_h, usd = costs.get(name, (None, None))
        split = cfg.get("data", {}).get("split", "")
        # This test run compares named policies. Represent its preregistered treatment in the flat index.
        primary_arm = None
        if split == "test" and cfg.get("stage") == "t5_refine" and m.get("primary"):
            primary_arm = m["primary"][0]
            arm = m["arms"][primary_arm]
            m.update(a0=m["initial_accuracy"], a=arm["accuracy"], fix_rate=arm["fix_rate"],
                     break_rate=arm["break_rate"], masked_share=arm["masked_share_mean"],
                     seconds_per_problem=arm["seconds_per_problem"], forward_passes_mean=arm["forward_passes_per_problem"])
        row = {
            "run_name": name, "date": man.get("date", ""), "git_sha": man.get("git_sha", ""),
            "rq": cfg.get("rq") or "", "split": split,
            "final": bool(cfg.get("final", False)), "score": cfg.get("score", "entropy"), "rule": rule,
            "rule_params": " ".join(f"{p}={mask[p]}" for p in RULE_PARAMS.get(rule, []) if p in mask),
            "specref_expand": bool(mask.get("specref_expand", False)),
            "math_expand": mask.get("math_expand", True), "position_cutoff": mask.get("position_cutoff", 150),
            "window": mask.get("window", 2), "math_chars": mask.get("math_chars", "strict"), "choose_from": mask.get("choose_from", "all"),
            "steps": ref.get("steps"),
            "seeds": man.get("seeds", len(ref.get("seeds", [0]))), "temperature": ref.get("temperature"),
            "target_share": cfg.get("target_share"), "masked_share": m.get("masked_share"),
            "free_masked_share": m.get("free_masked_share"), "n": m.get("n"),
            "a0": m.get("a0"), "a": m.get("a"), "fix_rate": m.get("fix_rate"), "break_rate": m.get("break_rate"),
            "seconds_per_problem": m.get("seconds_per_problem"), "gpu_hours": gpu_h, "usd": usd,
            "drafts_sha256": man.get("drafts_sha256", ""), "ids_sha256": man.get("ids_sha256", ""),
            "forward_passes_mean": m.get("forward_passes_mean"), "dir": str(mpath.parent),
        }
        if primary_arm is not None:
            row["primary_arm"] = primary_arm
        row["a0_lo"], row["a0_hi"] = _ci(m, "a0_ci95")
        row["a_lo"], row["a_hi"] = _ci(m, "a_ci95")
        row["f_lo"], row["f_hi"] = _ci(m, "f_ci95")
        row["b_lo"], row["b_hi"] = _ci(m, "b_ci95")
        rows.append(row)
    return sorted(rows, key=lambda r: (r["date"], r["run_name"]))


def load_outcomes(row: dict) -> dict[str, tuple[float, float]] | None:
    """Per-problem (before, after) from results/<run>/outcomes.csv, or None if the run has none."""
    f = Path(row["dir"]) / "outcomes.csv"
    if not f.exists():
        return None
    after = row.get("primary_arm", "after")
    with f.open() as fh:
        return {r["id"]: (float(r["before"]), float(r[after])) for r in csv.DictReader(fh)}


def _fmt(v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:.4f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v))
    return str(v)


def index_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLUMNS)
    for r in rows:
        w.writerow([_fmt(r.get(c)) for c in COLUMNS])
    return buf.getvalue()
