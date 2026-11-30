"""Plan, cost and approval for every T5 draft-gates Modal launch (the `scripts/t5_refine.py` flow).

    python -m t5_gates.launch plan <kind> --run-name <name> [--args '<json>'] [--seconds <estimate>]
    # a person reviews results/<name>/plan.json and cost.json, then writes results/<name>/approval.json
    # from approval_template.json: approver, the plan's SHA-256 and a dollar cap
    modal run t5_gates/modal_app.py::launch --run-name <name>

Spending is checked against the separate ledger docs/compute_log_t5_gates_modal.csv, which has its own monthly
budget (GUIDE_MONTHLY_BUDGET_USD, default 30), as for the T3-C and T3-D runs in a separate workspace.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .common import LEDGER, RESULTS, ROOT, dump_json, sha256_file

GPU = "L40S"
CPU_CORE_USD_S, MEM_GIB_USD_S = 0.0000131, 0.00000222  # Modal list prices per core-second and GiB-second
CONTAINERS = {"gpu": {"cpu": 4, "memory_gib": 32}, "cpu": {"cpu": 4, "memory_gib": 16}}
STARTUP_SECONDS, SAFETY = 300, 1.5

KINDS = {  # kind -> (container, needs a GPU)
    "prepare_assets": ("cpu", False),
    "features": ("gpu", True),
    "mask_check": ("cpu", False),
    "specref": ("gpu", True),
    "fit": ("gpu", True),
    "predict": ("gpu", True),
    "plan_linetail": ("cpu", False),
    "linetail": ("gpu", True),
    "soft_hint": ("gpu", True),
}


def use_ledger() -> Path:
    """Point guide.compute_log at the separate ledger, creating it with the standard header if missing."""
    from guide import compute_log
    os.environ["GUIDE_COMPUTE_LOG"] = str(LEDGER)
    if not LEDGER.exists() or not LEDGER.read_text().strip():
        LEDGER.write_text(",".join(compute_log.FIELDS) + "\n")
    return LEDGER


CODE_PATHS = ("t5_gates", "src", "configs", "data", "modal_app.py")


def _git(*args) -> str:
    import subprocess
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def code_commit() -> str:
    """The current commit, refusing uncommitted changes to code, configs or data (results and ledgers may change)."""
    if _git("status", "--porcelain", "--", *CODE_PATHS):
        raise ValueError("Commit code, config and data changes before planning or launching")
    return _git("rev-parse", "HEAD")


def code_unchanged_since(commit: str) -> bool:
    import subprocess
    return subprocess.run(["git", "diff", "--quiet", commit, "HEAD", "--", *CODE_PATHS], cwd=ROOT).returncode == 0


def cost_for(kind: str, seconds: float) -> dict:
    from guide.compute_log import price_per_hour
    container, gpu = KINDS[kind]
    size = CONTAINERS[container]
    rate = (price_per_hour("modal", GPU) / 3600 if gpu else 0.0) + size["cpu"] * CPU_CORE_USD_S \
        + size["memory_gib"] * MEM_GIB_USD_S
    budget_seconds = (seconds + STARTUP_SECONDS) * SAFETY
    return {"kind": kind, "gpu": GPU if gpu else None, **size, "estimated_seconds": seconds,
            "budget_check_seconds": round(budget_seconds, 1), "usd_per_second": rate,
            "budget_check_usd": round(budget_seconds * rate, 4)}


def write_plan(kind: str, run_name: str, args: dict, seconds: float, inputs: dict | None = None) -> Path:
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind}")
    out = RESULTS / run_name
    if (out / "plan.json").exists():
        raise FileExistsError(f"{out / 'plan.json'} exists. Use a new run name.")
    plan = {"card": "docs/tasks/T5-draft-gates.md", "kind": kind, "run_name": run_name, "args": args,
            "inputs_sha256": inputs or {}, "code_commit": code_commit()}
    dump_json(out / "plan.json", plan)
    cost = cost_for(kind, seconds)
    dump_json(out / "cost.json", cost)
    dump_json(out / "approval_template.json", {"approver": "", "plan_sha256": sha256_file(out / "plan.json"),
                                               "cost_sha256": sha256_file(out / "cost.json"),
                                               "max_usd": cost["budget_check_usd"], "monthly_ceiling_usd": 30.0})
    return out


def check_launch(run_name: str) -> dict:
    """Refuse a launch unless the approval names a person, binds this plan and cost, and the spend fits."""
    from guide import compute_log
    out = RESULTS / run_name
    plan_path, cost_path, approval_path = out / "plan.json", out / "cost.json", out / "approval.json"
    for p in (plan_path, cost_path, approval_path):
        if not p.exists():
            raise FileNotFoundError(f"{p} is missing")
    plan, cost, approval = (json.loads(p.read_text()) for p in (plan_path, cost_path, approval_path))
    if not str(approval.get("approver", "")).strip():
        raise ValueError("The approval must name the approver")
    if approval.get("plan_sha256") != sha256_file(plan_path) or approval.get("cost_sha256") != sha256_file(cost_path):
        raise ValueError("The approval must bind this exact plan and cost")
    if cost["budget_check_usd"] > float(approval["max_usd"]):
        raise ValueError("The cost estimate exceeds the approved cap")
    use_ledger()
    spent = compute_log.spent_this_month("modal")
    ceiling = min(float(approval["monthly_ceiling_usd"]), float(os.environ.get("GUIDE_MONTHLY_BUDGET_USD", "30")))
    if spent + cost["budget_check_usd"] > ceiling:
        raise ValueError(f"${spent:.2f} spent this month plus ${cost['budget_check_usd']:.2f} exceeds ${ceiling:.2f}")
    code_commit()
    if not code_unchanged_since(plan["code_commit"]):
        raise ValueError("Code, configs or data changed since the plan was written")
    launch = {"run_name": run_name, "kind": plan["kind"], "plan_sha256": approval["plan_sha256"],
              "cost_sha256": approval["cost_sha256"], "approval_sha256": sha256_file(approval_path),
              "approver": approval["approver"], "spent_before_usd": spent}
    dump_json(out / "launch.json", launch)
    return {"plan": plan, "cost": cost, "launch": launch}


def log_compute(run_name: str, kind: str, seconds: float, notes: str = "") -> dict:
    from guide import compute_log
    use_ledger()
    _, gpu = KINDS[kind]
    return compute_log.append("modal", GPU if gpu else "cpu", kind, "docs/tasks/T5-draft-gates.md", seconds,
                              notes=notes, run_name=run_name)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("kind", choices=sorted(KINDS))
    p.add_argument("--run-name", required=True)
    p.add_argument("--args", default="{}", help="JSON arguments for the remote function")
    p.add_argument("--seconds", type=float, required=True, help="estimated work seconds, before start-up")
    p.add_argument("--input", action="append", default=[],
                   help="repository-relative path of a file the launch reads, bound by SHA-256")
    a = ap.parse_args()
    inputs = {}
    for rel in a.input:
        if Path(rel).is_absolute():
            raise ValueError("Bind inputs by repository-relative path")
        inputs[rel] = sha256_file(ROOT / rel)
    out = write_plan(a.kind, a.run_name, json.loads(a.args), a.seconds, inputs)
    print(json.dumps(json.loads((out / "cost.json").read_text()), indent=2))
    print(f"Review {out}/plan.json, then write {out}/approval.json from approval_template.json")


if __name__ == "__main__":
    main()
