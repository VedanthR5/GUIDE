"""Stage runners used by scripts/run.py and modal_app.py.

Stages
- draft:  Phi-2 drafts + features  -> cache/<dataset>_<split>/
- refine: mask + LLaDA infill      -> results/<run_name>/
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import numpy as np

from . import mask as M
from .align import transfer_scores
from .answers import is_correct, normalize_number
from .evaluate import bootstrap_ci, check_eq1, fix_break

ROOT = Path(__file__).resolve().parents[2]


def _git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def cache_dir(cfg: dict) -> Path:
    return Path(cfg["paths"]["cache"]) / f"{cfg['data']['dataset']}_{cfg['data']['split']}"


def run_draft(cfg: dict) -> Path:
    from .data import load_gsm8k
    from .draft import run

    d = cfg["data"]
    problems = load_gsm8k(d["split"], limit=d.get("limit"), subset_seed=d.get("subset_seed", 0))
    return run(problems, cache_dir(cfg), quant_4bit=cfg["draft"]["quant_4bit"], max_new_tokens=cfg["draft"]["max_new_tokens"])


def _make_mask(rule: dict, phi_spans, phi_scores, llada_spans, llada_texts, rng) -> tuple[np.ndarray, np.ndarray | None]:
    s = transfer_scores(phi_spans, phi_scores, llada_spans)
    name = rule["name"]
    strength = None
    if name == "topk":
        m = M.topk(s, rule["k"])
    elif name == "thresh":
        m = M.thresh(s, rule["tau"])
    elif name == "graded":
        m = M.graded(s, rule["tau_lo"], rule["w"], rng)
    elif name == "soft":
        strength = M.soft(s, rule["tau_lo"], rule["w"])
        m = strength > 0
    elif name == "random":
        m = M.random_mask(len(s), rule["frac"], rng)
    elif name == "none":
        m = np.zeros(len(s), dtype=bool)
    else:
        raise ValueError(f"unknown rule {name}")
    if rule.get("specref_expand", False):
        expanded = M.specref_expand(m, llada_texts, window=rule.get("window", 2),
                                    position_cutoff=rule.get("position_cutoff", 150))
        if strength is not None:
            strength = np.where(expanded & ~m, 1.0, strength)
        m = expanded
    return m, strength


def run_refine(cfg: dict) -> Path:
    from .refine import infill, load_llada, tokenize_draft

    rows = [json.loads(l) for l in (cache_dir(cfg) / "drafts.jsonl").read_text().splitlines()]
    out = Path(cfg["paths"]["results"]) / cfg["run_name"]
    out.mkdir(parents=True, exist_ok=True)
    model, tok = load_llada()
    rule, ref = cfg["mask"], cfg["refine"]
    seeds = ref.get("seeds", [0])
    t0 = time.time()
    per_problem = []
    for r in rows:
        _, d_ids, d_spans = tokenize_draft(tok, r["question"], r["draft"])
        texts = [r["draft"][a:b] for a, b in d_spans]
        gold = normalize_number(r["gold"]) if r["gold"] != "None" else None
        outcomes, shares = [], []
        for seed in seeds:
            rng = np.random.default_rng(seed)
            hide, strength = _make_mask(rule, r["token_spans"], r["entropy_norm"], d_spans, texts, rng)
            shares.append(float(strength.mean()) if strength is not None else float(hide.mean()))
            edited = infill(model, tok, r["question"], r["draft"], hide, ref["steps"], strength,
                            temperature=ref.get("temperature", 0.0), seed=seed) if hide.any() else r["draft"]
            outcomes.append(int(is_correct(edited, gold)))
            if seed == seeds[0]:
                first_edit = edited
        per_problem.append({"id": r["id"], "before": r["draft_correct"], "after": float(np.mean(outcomes)),
                            "masked_share": float(np.mean(shares)), "edited": first_edit})
    secs = time.time() - t0
    before = np.array([p["before"] for p in per_problem])
    after = np.array([p["after"] for p in per_problem])
    fb = fix_break(before, after)
    assert check_eq1(fb), "Eq. 1 identity failed; metric bug"
    metrics = {**fb.as_dict(), "a_ci95": bootstrap_ci(after), "masked_share": float(np.mean([p["masked_share"] for p in per_problem])),
               "seconds": secs, "seconds_per_problem": secs / max(1, len(per_problem))}
    (out / "per_problem.jsonl").write_text("\n".join(json.dumps(p) for p in per_problem))
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2))
    (out / "manifest.json").write_text(json.dumps({"config": cfg, "git_sha": _git_sha(), "n": len(per_problem)}, indent=2, default=str))
    return out
