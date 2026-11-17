"""Stage runners used by scripts/run.py and modal_app.py.

Stages
- draft:  Phi-2 drafts + features  -> cache/<dataset>_<split>/
- refine: mask + LLaDA infill      -> results/<run_name>/
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import subprocess
import time
from pathlib import Path

import numpy as np

from . import mask as M
from .align import transfer_scores
from .answers import is_correct, normalize_number
from .evaluate import bootstrap_ci, check_eq1, fix_break
from .tracking import Tracker

ROOT = Path(__file__).resolve().parents[2]


def git_sha() -> str:
    """Short commit of the code that ran, plus "-dirty" if tracked code changed (logs and results excluded)."""
    try:
        sha = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True,
                                      stderr=subprocess.DEVNULL).strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no", "--", ".",
                                ":(exclude)docs/compute_log.csv", ":(exclude)results"],
                               cwd=ROOT, capture_output=True, text=True).stdout.strip()
        return sha + ("-dirty" if dirty else "")
    except Exception:
        return "unknown"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def _ci(values: np.ndarray) -> tuple[float, float] | None:
    return bootstrap_ci(values) if len(values) else None


def masked_view(text: str, spans, hide, open_: str = "[[", close: str = "]]") -> str:
    """The draft with each run of hidden tokens wrapped in [[ ]], for reading what a rule masked."""
    pieces, pos, in_mask, last_end = [], 0, False, 0
    for (a, b), h in zip(spans, hide):
        if h and not in_mask:
            pieces += [text[pos:a], open_]
            pos, in_mask = a, True
        elif not h and in_mask:
            pieces += [text[pos:last_end], close]
            pos, in_mask = last_end, False
        last_end = b
    if in_mask:
        pieces += [text[pos:last_end], close]
        pos = last_end
    pieces.append(text[pos:])
    return "".join(pieces)


def cache_dir(cfg: dict) -> Path:
    return Path(cfg["paths"]["cache"]) / f"{cfg['data']['dataset']}_{cfg['data']['split']}"


def run_draft(cfg: dict) -> Path:
    from .data import load_gsm8k
    from .draft import run

    d = cfg["data"]
    problems = load_gsm8k(d["split"], limit=d.get("limit"), subset_seed=d.get("subset_seed", 0))
    with Tracker(cfg, "draft") as tracker:
        out = run(problems, cache_dir(cfg), quant_4bit=cfg["draft"]["quant_4bit"],
                  max_new_tokens=cfg["draft"]["max_new_tokens"])
        if tracker.enabled:
            correct = np.array([json.loads(l)["draft_correct"]
                                for l in (cache_dir(cfg) / "drafts.jsonl").read_text().splitlines()], dtype=float)
            tracker.summary({"n": len(correct), "a0": float(correct.mean()), "a0_ci95": _ci(correct)})
    return out


def _fixed_rules(rule: dict, texts, n: int, base: np.ndarray | None = None) -> np.ndarray:
    """SpecRef's fixed rules with this config's options, added to `base` (default: nothing hidden)."""
    return M.specref_expand(np.zeros(n, dtype=bool) if base is None else base, texts,
                            window=rule.get("window", 2), position_cutoff=rule.get("position_cutoff", 150),
                            math=rule.get("math_expand", True),
                            math_chars=M.MATH_CHAR_SETS[rule.get("math_chars", "strict")])


def _free_tokens(rule: dict, texts, n: int) -> np.ndarray | None:
    """In the all-math-hidden arena (choose_from: non_math), the tokens the fixed rules leave visible.
    None in the selective-math arena, where every token is a candidate."""
    choose_from = rule.get("choose_from", "all")
    if choose_from == "all":
        return None
    if choose_from != "non_math":
        raise ValueError(f"unknown choose_from {choose_from}")
    if not rule.get("specref_expand", False):
        raise ValueError("choose_from: non_math needs specref_expand: true (the fixed rules hide the math tokens)")
    return ~_fixed_rules(rule, texts, n)


def _rule_mask(rule: dict, s: np.ndarray, rng) -> tuple[np.ndarray, np.ndarray | None]:
    """Apply one masking rule to the scores of its candidate tokens."""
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
    return m, strength


def _make_mask(rule: dict, phi_spans, phi_scores, llada_spans, llada_texts, rng) -> tuple[np.ndarray, np.ndarray | None]:
    s = transfer_scores(phi_spans, phi_scores, llada_spans)
    n = len(s)
    free = _free_tokens(rule, llada_texts, n)
    if rule["name"] == "fixed_count":
        if free is not None:
            raise ValueError("fixed_count is a decomposition control and only runs with choose_from: all")
        # Hide exactly n_i tokens per draft, where n_i is what another mask would hide on this draft:
        # count_from "fixed_rules" (math window + tail) or "specref" (TopK k + fixed rules).
        # pick says which tokens: "entropy" (highest scores) or "random".
        count_from = rule.get("count_from", "fixed_rules")
        source = _fixed_rules(rule, llada_texts, n)
        if count_from == "specref":
            source |= M.topk(s, rule.get("count_k", 0.6))
        elif count_from != "fixed_rules":
            raise ValueError(f"unknown count_from {count_from}")
        pick = rule.get("pick", "entropy")
        if pick not in {"entropy", "random"}:
            raise ValueError(f"unknown pick {pick}")
        m, strength = M.fixed_count(s, int(source.sum()), "random" if pick == "random" else "topk", rng), None
    elif free is None:
        m, strength = _rule_mask(rule, s, rng)
    else:
        # The rule only sees the visible (non-math) tokens, so k, frac, and budgets are shares of those.
        idx = np.flatnonzero(free)
        sub_m, sub_strength = _rule_mask(rule, s[idx], rng)
        m = np.zeros(n, dtype=bool)
        m[idx] = sub_m
        if sub_strength is not None:
            strength = np.zeros(n)
            strength[idx] = sub_strength
        else:
            strength = None
    if rule.get("specref_expand", False):
        expanded = _fixed_rules(rule, llada_texts, n, base=m)
        if strength is not None:
            strength = np.where(expanded & ~m, 1.0, strength)
        m = expanded
    return m, strength


def run_refine(cfg: dict) -> Path:
    from .refine import infill, load_llada, tokenize_draft

    sha = cfg.get("_git_sha") or git_sha()  # Modal sets _git_sha locally, since the container has no .git
    started = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    drafts_file = cache_dir(cfg) / "drafts.jsonl"
    rows = [json.loads(l) for l in drafts_file.read_text().splitlines()]
    out = Path(cfg["paths"]["results"]) / cfg["run_name"]
    out.mkdir(parents=True, exist_ok=True)
    model, tok = load_llada()
    rule, ref = cfg["mask"], cfg["refine"]
    seeds = ref.get("seeds", [0])
    t0 = time.time()
    per_problem = []
    with Tracker({**cfg, "_git_sha": sha}, "refine") as tracker:
        for i, r in enumerate(rows, 1):
            _, d_ids, d_spans = tokenize_draft(tok, r["question"], r["draft"])
            texts = [r["draft"][a:b] for a, b in d_spans]
            gold = normalize_number(r["gold"]) if r["gold"] != "None" else None
            outcomes, shares, free_shares = [], [], []
            for seed in seeds:
                rng = np.random.default_rng(seed)
                hide, strength = _make_mask(rule, r["token_spans"], r["entropy_norm"], d_spans, texts, rng)
                hidden = strength if strength is not None else hide.astype(float)
                shares.append(float(hidden.mean()))
                free = _free_tokens(rule, texts, len(hide))
                if free is not None:
                    free_shares.append(float(hidden[free].mean()) if free.any() else 0.0)
                edited = infill(model, tok, r["question"], r["draft"], hide, ref["steps"], strength,
                                temperature=ref.get("temperature", 0.0), seed=seed) if hide.any() else r["draft"]
                outcomes.append(int(is_correct(edited, gold)))
                if seed == seeds[0]:
                    first_edit, first_view = edited, masked_view(r["draft"], d_spans, hide)
            per_problem.append({"id": r["id"], "before": r["draft_correct"], "after": float(np.mean(outcomes)),
                                "masked_share": float(np.mean(shares)), "edited": first_edit,
                                "masked_view": first_view})
            if free_shares:
                per_problem[-1]["free_masked_share"] = float(np.mean(free_shares))
            if tracker.enabled and (i % 25 == 0 or i == len(rows)):
                done_before = np.array([p["before"] for p in per_problem], dtype=float)
                done_after = np.array([p["after"] for p in per_problem], dtype=float)
                tracker.log({"progress/problems": i, "progress/a": float(done_after.mean()),
                             "progress/a0": float(done_before.mean()),
                             "progress/masked_share": float(np.mean([p["masked_share"] for p in per_problem])),
                             "progress/seconds_per_problem": (time.time() - t0) / i})
        secs = time.time() - t0
        before = np.array([p["before"] for p in per_problem], dtype=float)
        after = np.array([p["after"] for p in per_problem], dtype=float)
        fb = fix_break(before, after)
        assert check_eq1(fb), "Eq. 1 identity failed; metric bug"
        metrics = {**fb.as_dict(), "a0_ci95": _ci(before), "a_ci95": _ci(after),
                   "f_ci95": _ci(after[before == 0]), "b_ci95": _ci(1 - after[before == 1]),
                   "masked_share": float(np.mean([p["masked_share"] for p in per_problem])),
                   "free_masked_share": (float(np.mean([p["free_masked_share"] for p in per_problem]))
                                         if per_problem and "free_masked_share" in per_problem[0] else None),
                   "seconds": secs, "seconds_per_problem": secs / max(1, len(per_problem))}
        manifest = {"config": cfg, "git_sha": sha, "date": started, "n": len(per_problem), "seeds": len(seeds),
                    "drafts": str(drafts_file), "drafts_sha256": _sha256(drafts_file)}
        (out / "per_problem.jsonl").write_text("\n".join(json.dumps(p) for p in per_problem))
        (out / "metrics.json").write_text(json.dumps(metrics, indent=2))
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
        tracker.summary(metrics)
        if tracker.enabled:
            by_id = {r["id"]: r for r in rows}
            tracker.table("problems", [{"id": p["id"], "question": by_id[p["id"]]["question"],
                                        "masked_draft": p["masked_view"], "edited": p["edited"],
                                        "before": p["before"], "after": p["after"],
                                        "outcome": _outcome(p["before"], p["after"]),
                                        "masked_share": p["masked_share"]} for p in per_problem])
    return out


def _outcome(before: int, after: float) -> str:
    """Label for browsing: fixed, broken, stayed right, stayed wrong (mixed if seeds disagree)."""
    if 0 < after < 1:
        return "mixed"
    if before == 0:
        return "fixed" if after == 1 else "stayed wrong"
    return "stayed right" if after == 1 else "broken"
