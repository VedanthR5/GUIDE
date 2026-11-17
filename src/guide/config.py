"""Experiment configs: YAML files in configs/, merged over configs/base.yaml."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]


def _merge(a: dict, b: dict) -> dict:
    out = dict(a)
    for k, v in b.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load_config(path: str | Path) -> dict[str, Any]:
    base = yaml.safe_load((ROOT / "configs" / "base.yaml").read_text())
    cfg = yaml.safe_load(Path(path).read_text()) or {}
    merged = _merge(base, cfg)
    merged["_config_path"] = str(path)
    if merged.get("tune_on") == "test":
        raise ValueError("Tuning on the test split is forbidden (docs/protocol.md).")
    return merged
