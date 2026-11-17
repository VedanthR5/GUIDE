"""Optional Weights & Biases logging.

W&B is a viewing layer: live progress, a shared dashboard, and per-problem tables for
browsing edits. Paper numbers never come from W&B. They come from results/ via scripts.

Turn it on per config with `wandb: {enabled: true}`. When it is off (the default),
every method here is a no-op and wandb is never imported, so CPU tests and CI don't need it.
The API key comes from `wandb login`, WANDB_API_KEY, or the Modal secret "wandb", never a file in the repo.
"""
from __future__ import annotations

from typing import Any


class Tracker:
    def __init__(self, cfg: dict, job_type: str):
        wcfg = cfg.get("wandb") or {}
        self.run = None
        if not wcfg.get("enabled", False):
            return
        try:
            import wandb
        except ImportError as exc:
            raise RuntimeError("This config sets wandb.enabled: true but wandb is not installed. "
                               "Run `pip install wandb` (or `pip install -e \".[track]\"`), or turn it off.") from exc
        self._wandb = wandb
        tags = [t for t in (cfg.get("rq"), cfg["data"]["split"], cfg.get("mask", {}).get("name"),
                            cfg.get("score"), "final" if cfg.get("final") else None) if t]
        public = {k: v for k, v in cfg.items() if not k.startswith("_") and k != "wandb"}
        public["git_sha"] = cfg.get("_git_sha")
        public["config_path"] = cfg.get("_config_path")
        self.run = wandb.init(project=wcfg.get("project") or "guide", entity=wcfg.get("entity") or None,
                              name=cfg["run_name"], group=cfg.get("rq") or None, job_type=job_type,
                              tags=tags, config=public, reinit="finish_previous")

    @property
    def enabled(self) -> bool:
        return self.run is not None

    def log(self, data: dict[str, Any]) -> None:
        if self.run is not None:
            self.run.log(data)

    def summary(self, data: dict[str, Any]) -> None:
        if self.run is not None:
            for k, v in data.items():
                self.run.summary[k] = list(v) if isinstance(v, tuple) else v

    def table(self, name: str, rows: list[dict[str, Any]]) -> None:
        if self.run is not None and rows:
            cols = list(rows[0].keys())
            self.run.log({name: self._wandb.Table(columns=cols, data=[[r.get(c) for c in cols] for r in rows])})

    def finish(self, exit_code: int | None = None) -> None:
        if self.run is not None:
            self.run.finish(exit_code=exit_code)
            self.run = None

    def __enter__(self) -> Tracker:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.finish(exit_code=1 if exc_type else None)
