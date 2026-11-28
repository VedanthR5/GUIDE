"""CPU time to score every line of the 500 frozen dev drafts with each saved router (features already cached).

The Phi-2 features come from the drafting pass the pipeline runs anyway, so this is the router's own cost.
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from t5_processbench import load_router  # noqa: E402

from guide.router import predict_router  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drafts", type=Path, required=True)
    parser.add_argument("--hidden", type=Path, required=True)
    parser.add_argument("--router", action="append", required=True, help="name=path.npz")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.drafts.read_text().splitlines()]
    with np.load(args.hidden, allow_pickle=False) as archive:
        hidden = {pid: archive[pid] for pid in archive.files}
    result = {"drafts": len(rows), "machine": f"{platform.system()} {platform.machine()}", "routers": {}}
    for spec in args.router:
        name, path = spec.split("=", 1)
        model = load_router(Path(path))
        started = time.perf_counter()
        for row in rows:
            predict_router(model, row, hidden[row["id"]] if model.hidden_components.size else None)
        seconds = time.perf_counter() - started
        result["routers"][name] = {"seconds_total": round(seconds, 3), "ms_per_draft": round(1000 * seconds / len(rows), 2)}
    with args.out.open("x") as f:
        f.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
