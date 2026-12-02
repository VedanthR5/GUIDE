"""LLaDA runs that are not plain SpecRef: line plus tail with exact-count entropy, Soft hints, and the mask check.

Line plus tail reuses `guide.t5_refine` (arm checks, refining each distinct mask once, batch checkpoints, paired
summary). Soft hints pass a constant blend strength on SpecRef's own mask through `guide.refine.infill`'s
`strength` input. Shared upstream files are called, never edited.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from .common import LINE_ROUTERS, LLADA_REVISION, dump_json, sha256_text

REF = {"steps": 64, "temperature": 0.0, "seeds": [0]}  # the frozen greedy S=64 settings
SPECREF_MASK = {"name": "topk", "k": 0.6, "specref_expand": True, "math_chars": "strict"}
SOFT_LEVELS = {"20": 0.8, "50": 0.5}  # hint share -> [M] share (blend strength) at every hidden position
SECONDS_PER_PASS = 276.2 / 4914  # upstream's planning rate for this refiner (scripts/t5_refine.py)


def load_llada(revision: str = LLADA_REVISION):
    """`guide.refine.load_llada` with the model revision pinned."""
    import torch
    from transformers import AutoModel, AutoTokenizer

    from guide.refine import MODEL_ID
    tok = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True, revision=revision)
    model = AutoModel.from_pretrained(MODEL_ID, trust_remote_code=True, torch_dtype=torch.bfloat16,
                                      device_map="auto", revision=revision)
    model.eval()
    return model, tok


def load_llada_tokenizer(revision: str = LLADA_REVISION):
    from transformers import AutoTokenizer

    from guide.refine import MODEL_ID
    return AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True, revision=revision)


def specref_rule() -> dict:
    """SpecRef's mask exactly as the saved SpecRef runs resolved it (base config merged with SPECREF_MASK)."""
    import yaml

    from guide import budgets
    from guide.pipeline import ROOT as GUIDE_ROOT
    base = yaml.safe_load((GUIDE_ROOT / "configs/base.yaml").read_text())
    return budgets.resolve({**base, "mask": {**base["mask"], **SPECREF_MASK}})


# ---------------------------------------------------------------- line plus tail
def line_starts(tok, row) -> tuple[int, dict, list]:
    """LLaDA draft token count, each line's first LLaDA token (None when the line has none), and token offsets."""
    from guide.align import line_token_ids
    from guide.finding import blind_draft
    from guide.refine import tokenize_draft
    _, d_ids, offsets = tokenize_draft(tok, row["question"], row["draft"])
    if not row["draft"]:
        return len(d_ids), {}, offsets
    blind = blind_draft(row)["lines"]
    groups = line_token_ids([(x["start"], x["end"]) for x in blind], offsets)
    return len(d_ids), {x["line_id"]: (g[0] if g else None) for x, g in zip(blind, groups)}, offsets


def first_flagged(lines, cutoff: float, start_of: dict):
    """The first line, in draft order, scoring above the cutoff and having LLaDA tokens."""
    return next((lid for lid, p in lines if p > cutoff and start_of.get(lid) is not None), None)


def line_tail_arms(router: str, first, start_of: dict, n_tokens: int, scores: np.ndarray) -> dict:
    """Line plus tail and entropy at the same per-draft count. Empty arms keep the draft."""
    from guide.mask import fixed_count
    if first is None:
        return {f"{router}_tail": [], f"{router}_tail_entropy": []}
    tail = list(range(start_of[first], n_tokens))
    entropy = np.flatnonzero(fixed_count(scores, len(tail), "topk", None)).tolist()
    return {f"{router}_tail": tail, f"{router}_tail_entropy": entropy}


def plan_linetail(drafts: list[dict], line_scores: dict, cutoffs: dict, tok, routers=LINE_ROUTERS) -> dict:
    from guide.align import transfer_scores
    from guide.t5_refine import checked
    records = []
    for d in sorted(drafts, key=lambda r: r["id"]):
        n, start_of, offsets = line_starts(tok, d)
        scores = transfer_scores(d["token_spans"], d["entropy_norm"], offsets)
        arms, flagged = {}, {}
        for r in routers:
            flagged[r] = first_flagged(line_scores[r].get(d["id"], []), cutoffs[r], start_of)
            arms |= line_tail_arms(r, flagged[r], start_of, n, scores)
        checked(arms, n)
        records.append({"id": d["id"], "draft_sha256": sha256_text(d["draft"]), "draft_tokens": n,
                        "flagged": flagged, "arms": arms})
    masks = {(r["id"], tuple(v)) for r in records for v in r["arms"].values() if v}
    passes = sum(min(len(m), REF["steps"]) for _, m in masks)
    return {"routers": list(routers), "cutoffs": {r: cutoffs[r] for r in routers}, "llada_revision": LLADA_REVISION,
            "steps": REF["steps"], "scorer": "gsm8k-v3", "distinct_masks": len(masks), "planned_passes": passes,
            "estimated_seconds": round(passes * SECONDS_PER_PASS, 1),
            "abstentions": {r: sum(rec["flagged"][r] is None for rec in records) for r in routers},
            "pairs": [[f"{r}_tail", f"{r}_tail_entropy"] for r in routers], "records": records}


def run_linetail(plan: dict, plan_sha256: str, drafts: dict, out_dir: Path, model, tok, persist=lambda: None):
    from guide.t5_refine import checkpoint_rows, refine_arms
    rows_, reused = checkpoint_rows(Path(out_dir) / "batches", plan_sha256, plan["records"],
                                    lambda batch: refine_arms(batch, drafts, model, tok, REF), persist)
    return rows_, reused


# ---------------------------------------------------------------- Soft hints on SpecRef's mask
def run_soft_hint(drafts: list[dict], strength_value: float, out_dir: Path, model, tok, run_name: str,
                  persist=lambda: None, split: str = "dev") -> dict:
    """SpecRef S=64's mask on every draft, each hidden position fed `strength_value` [M] blended with the draft
    token. Writes per_problem.jsonl, outcomes.csv, metrics.json and manifest.json like `guide.pipeline.run_refine`."""
    from guide.answers import SCORER_VERSION, extract_with_method, normalize_number
    from guide.evaluate import bootstrap_ci, check_eq1, fix_break
    from guide.pipeline import _make_mask, masked_view, problem_seed
    from guide.refine import infill, tokenize_draft
    if not 0 < strength_value < 1:
        raise ValueError("A Soft hint needs a blend strength strictly between 0 and 1")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rule = specref_rule()
    pp_path = out_dir / "per_problem.jsonl"
    done = {json.loads(line)["id"] for line in pp_path.read_text().splitlines()} if pp_path.exists() else set()
    started = time.time()
    with pp_path.open("a") as f:
        for r in sorted(drafts, key=lambda x: x["id"]):
            if r["id"] in done:
                continue
            t0 = time.time()
            _, d_ids, d_spans = tokenize_draft(tok, r["question"], r["draft"])
            texts = [r["draft"][a:b] for a, b in d_spans]
            gold = normalize_number(r["gold"]) if r["gold"] != "None" else None
            draft_value, draft_method = extract_with_method(r["draft"])
            pseed = problem_seed(REF["seeds"][0], r["id"])
            hide, _, counts = _make_mask(rule, r["token_spans"], r["entropy_norm"], d_spans, texts,
                                         np.random.default_rng(pseed))
            strength = np.where(hide, strength_value, 0.0)
            stats = {"check_visible": True, "changed_tokens": 0}
            edited = (infill(model, tok, r["question"], r["draft"], hide, REF["steps"], strength,
                             temperature=REF["temperature"], seed=pseed, stats=stats) if hide.any() else r["draft"])
            value, method = extract_with_method(edited)
            f.write(json.dumps({
                "id": r["id"], "before": int(draft_value is not None and draft_value == gold),
                "after": float(int(value is not None and value == gold)), "draft_extract_method": draft_method,
                "draft_extracted_answer": str(draft_value) if draft_value is not None else None,
                "extract_method": method, "extracted_answer": str(value) if value is not None else None,
                "scorer_version": SCORER_VERSION,
                "masked_share": float(strength.mean()) if len(strength) else 0.0,
                "touched_share": float(hide.mean()) if len(hide) else 0.0, "hint_strength": strength_value,
                "forward_passes": stats.get("passes", 0), "changed_tokens": stats.get("changed_tokens", 0),
                "seconds": time.time() - t0, "counts": counts, "edited": edited,
                "masked_view": masked_view(r["draft"], d_spans, hide)}) + "\n")
            f.flush()
            persist()
    per_problem = sorted((json.loads(line) for line in pp_path.read_text().splitlines()), key=lambda x: x["id"])
    before = np.array([p["before"] for p in per_problem], float)
    after = np.array([p["after"] for p in per_problem], float)
    fb = fix_break(before, after)
    assert check_eq1(fb), "Eq. 1 identity failed"
    ci = lambda v: list(bootstrap_ci(v)) if len(v) else None  # noqa: E731
    metrics = {**fb.as_dict(), "a0_ci95": ci(before), "a_ci95": ci(after), "f_ci95": ci(after[before == 0]),
               "b_ci95": ci(1 - after[before == 1]),
               "masked_share": float(np.mean([p["masked_share"] for p in per_problem])),
               "touched_share": float(np.mean([p["touched_share"] for p in per_problem])),
               "forward_passes_mean": float(np.mean([p["forward_passes"] for p in per_problem])),
               "seconds": float(sum(p["seconds"] for p in per_problem)),
               "seconds_per_problem": float(np.mean([p["seconds"] for p in per_problem]))}
    (out_dir / "outcomes.csv").write_text("id,before,after,masked_share\n" + "".join(
        f"{p['id']},{p['before']},{p['after']:.6g},{p['masked_share']:.6g}\n" for p in per_problem))
    dump_json(out_dir / "metrics.json", metrics)
    dump_json(out_dir / "manifest.json", {"scorer_version": SCORER_VERSION, "n": len(per_problem), "seeds": 1,
                                          "config": {"stage": "soft_hint", "run_name": run_name, "rq": "RQ7",
                                                     "final": False, "score": "entropy",
                                                     "data": {"split": split}, "mask": {**rule, "hint_strength": strength_value},
                                                     "refine": REF},
                                          "llada_revision": LLADA_REVISION, "wall_seconds": time.time() - started})
    return metrics


# ---------------------------------------------------------------- mask check against saved SpecRef runs
def mask_check(drafts: dict, saved_rows: list[dict], tok) -> dict:
    """Rebuild SpecRef's mask from these caches and compare it with a saved SpecRef run, draft by draft."""
    from guide.pipeline import _make_mask, masked_view, problem_seed
    from guide.refine import tokenize_draft
    rule = specref_rule()
    mismatched = []
    for s in saved_rows:
        r = drafts[s["id"]]
        _, _, d_spans = tokenize_draft(tok, r["question"], r["draft"])
        texts = [r["draft"][a:b] for a, b in d_spans]
        hide, _, counts = _make_mask(rule, r["token_spans"], r["entropy_norm"], d_spans, texts,
                                     np.random.default_rng(problem_seed(0, r["id"])))
        saved_counts = s["counts"] if isinstance(s["counts"], dict) else s["counts"][0]
        if (masked_view(r["draft"], d_spans, hide) != s["masked_view"]
                or any(counts[k] != saved_counts.get(k) for k in ("tokens", "fixed_rules", "picked", "hidden"))):
            mismatched.append(s["id"])
    return {"checked": len(saved_rows), "mismatched": mismatched}
