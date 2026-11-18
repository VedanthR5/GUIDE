"""Interrupt and resume the Modal T0 refinement worker using the same config."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from .pipeline import run_ids, run_refine


def verify_resume(cfg: dict) -> Path:
    ids = run_ids(cfg)
    after = cfg["smoke_interrupt_after"]
    if cfg["data"].get("cache_tag") != "smoke" or not 0 < after < len(ids):
        raise ValueError("The interruption check needs a partial batch from the smoke cache.")
    output = Path(cfg["paths"]["results"]) / cfg["run_name"]
    rows = output / "per_problem.jsonl"
    evidence = output / "resume_check.json"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    worker = [sys.executable, "-c", "import json,sys; from guide.pipeline import run_refine; "
              "run_refine(json.loads(sys.argv[1]))", json.dumps(cfg)]
    if not rows.exists() or rows.stat().st_size == 0:
        with subprocess.Popen(worker, env=env) as child:
            while child.poll() is None:
                if rows.exists() and rows.read_bytes().count(b"\n") >= after:
                    child.send_signal(signal.SIGINT)
                    break
                time.sleep(0.02)
            code = child.wait()
            if code not in (-signal.SIGINT, 128 + signal.SIGINT):
                raise RuntimeError(f"Expected an interrupted smoke worker, got exit {code}")
    if evidence.exists():
        # Keep the normal fingerprint check on repeat invocations.
        return run_refine(cfg)
    saved = rows.read_bytes()
    prefix = [json.loads(line)["id"] for line in saved.splitlines()]
    if not 0 < len(prefix) < len(ids) or prefix != ids[:len(prefix)]:
        raise RuntimeError("Expected a valid partial smoke checkpoint before resuming.")
    subprocess.run(worker, env=env, check=True)
    final = rows.read_bytes()
    if not final.startswith(saved) or [json.loads(line)["id"] for line in final.splitlines()] != ids:
        raise RuntimeError("Resume changed completed rows or did not finish the original batch.")
    evidence.write_text(json.dumps({"interrupted_ids": prefix, "resumed_ids": ids[len(prefix):],
                                    "checkpoint_bytes_preserved": len(saved)}, indent=2))
    return output
