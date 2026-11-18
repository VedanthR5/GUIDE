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
import zlib
from pathlib import Path

import numpy as np

from . import budgets
from . import mask as M
from .align import transfer_scores
from .answers import SCORER_VERSION, extract_with_method, normalize_number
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
    """cache/<dataset>_<split>, plus _<cache_tag> if set (smoke tests use their own cache)."""
    d = cfg["data"]
    tag = d.get("cache_tag")
    return Path(cfg["paths"]["cache"]) / (f"{d['dataset']}_{d['split']}" + (f"_{tag}" if tag else ""))


def run_ids(cfg: dict) -> list[str]:
    """The problem IDs a run uses. Draft and refine both call this, so a `limit` selects the same
    fixed subset in both stages."""
    from .data import problem_ids

    d = cfg["data"]
    available = problem_ids(d["split"], d.get("limit"), d.get("subset_seed", 0), d.get("dataset", "gsm8k"))
    explicit = d.get("ids")
    if explicit is None:
        return available
    if not explicit or len(set(explicit)) != len(explicit):
        raise ValueError("data.ids must be nonempty and unique")
    if not set(explicit) <= set(available):
        raise ValueError("data.ids must belong to the selected split and subset")
    return explicit


def ids_sha256(ids: list[str]) -> str:
    return hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()[:12]


def problem_seed(seed: int, problem_id: str) -> int:
    """Seed for one problem: derived from the run seed and the problem ID, so random rules draw
    independently across problems and reproducibly across runs."""
    return int(np.random.SeedSequence([seed, zlib.crc32(problem_id.encode())]).generate_state(1)[0])


def _draft_settings(cfg: dict) -> dict:
    from .answers import STOP_STRINGS
    from .draft import MODEL_ID, PROMPTS

    opts = cfg.get("draft", {})
    prompt = opts.get("prompt", "current")
    return {"version": 1, "model": MODEL_ID, "prompt": prompt, "template": PROMPTS[prompt],
            "stops": list(STOP_STRINGS), "max_new_tokens": opts.get("max_new_tokens", 256),
            "quant_4bit": opts.get("quant_4bit", True)}


def _check_draft_cache(cfg: dict) -> tuple[Path, dict]:
    settings = _draft_settings(cfg)
    path = cache_dir(cfg) / "draft_settings.json"
    if path.exists():
        if json.loads(path.read_text()) != settings:
            raise ValueError(f"{path} records different draft settings. Select another cache_tag.")
    elif path.with_name("drafts.jsonl").exists() and settings["prompt"] != "current":
        raise ValueError("An unversioned draft cache cannot be used for this prompt. Select another cache_tag.")
    return path, settings


def run_draft(cfg: dict) -> Path:
    from .data import load_gsm8k
    from .draft import run

    d = cfg["data"]
    drafts_file = cache_dir(cfg) / "drafts.jsonl"
    settings_path, settings = _check_draft_cache(cfg)
    wanted = set(run_ids(cfg))
    have = set()
    if drafts_file.exists():
        from .draft import load_hidden, save_hidden

        good = []
        truncated = False
        for line in drafts_file.read_text().splitlines():
            try:
                good.append(json.loads(line))
            except json.JSONDecodeError:
                truncated = True
                break  # cut off by an interruption
        # A draft counts as done only if its line hidden states were saved too (they're saved every 50
        # problems). Drafts without them are dropped here and redrafted, so the router's features are complete.
        hidden = load_hidden(cache_dir(cfg) / "line_hidden.npz")
        complete = [r for r in good if r["id"] in hidden]
        have = {r["id"] for r in complete}
        needs_repair = truncated or len(complete) != len(good) or set(hidden) != have
        if not settings_path.exists() and (needs_repair or not wanted <= have):
            raise ValueError("Cannot extend or repair an unversioned draft cache. Select another cache_tag.")
        if len(complete) < len(good):
            print(f"{len(good) - len(complete)} cached drafts have no saved hidden states. Redrafting them.")
        if needs_repair:
            repaired = drafts_file.with_suffix(".partial.jsonl")
            repaired.write_text("".join(json.dumps(r) + "\n" for r in complete))
            repaired.replace(drafts_file)
        if set(hidden) - have:  # hidden states whose draft row was lost: drop them too
            save_hidden(cache_dir(cfg) / "line_hidden.npz", {k: v for k, v in hidden.items() if k in have})
        if wanted <= have:
            print(f"{drafts_file} already has all {len(wanted)} drafts. Not redrafting (protocol rule 3).")
            return cache_dir(cfg)
        if have:
            print(f"Resuming drafts: {len(wanted & have)} of {len(wanted)} already cached. Existing drafts are kept.")
    if not settings_path.exists():
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        with settings_path.open("x") as f:
            json.dump(settings, f, indent=2)
    problems = [p for p in load_gsm8k(d["split"], limit=d.get("limit"), subset_seed=d.get("subset_seed", 0))
                if p["id"] in wanted and p["id"] not in have]
    with Tracker(cfg, "draft") as tracker:
        out = run(problems, cache_dir(cfg), quant_4bit=cfg["draft"]["quant_4bit"],
                  max_new_tokens=cfg["draft"]["max_new_tokens"], append=bool(have), prompt_name=settings["prompt"],
                  score_drafts=cfg.get("score_drafts", True))
        if tracker.enabled and cfg.get("score_drafts", True):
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


# fixed_count picks: which mask rule chooses the tokens once the count is fixed
PICKS = {"entropy": "topk", "random": "random", "graded": "graded"}


def _count_target(rule: dict, s: np.ndarray, fixed: np.ndarray, free: np.ndarray | None) -> int:
    """How many tokens a fixed_count run hides on this draft (among its candidates)."""
    count_from = rule.get("count_from", "fixed_rules")
    specref_top = M.topk(s, rule.get("count_k", 0.6))  # SpecRef's entropy part, ranked over all tokens
    if count_from == "specref_extra":
        # SpecRef's entropy picks that fall outside the fixed rules: the all-math-hidden comparison
        if free is None:
            raise ValueError("count_from: specref_extra needs choose_from: non_math")
        return int((specref_top & ~fixed).sum())
    if free is not None:
        raise ValueError(f"count_from: {count_from} needs choose_from: all")
    if count_from == "fixed_rules":
        return int(fixed.sum())
    if count_from == "specref":
        return int((specref_top | fixed).sum())  # SpecRef's whole mask on this draft
    raise ValueError(f"unknown count_from {count_from}")


def _make_mask(rule: dict, phi_spans, phi_scores, llada_spans, llada_texts,
               rng) -> tuple[np.ndarray, np.ndarray | None, dict]:
    """Returns (hide, strength or None, counts). counts records, per draft: tokens, what the fixed
    rules would hide, how many candidates the rule had, how many it picked, how many end up hidden,
    and for fixed_count the count it had to match."""
    s = transfer_scores(phi_spans, phi_scores, llada_spans)
    n = len(s)
    fixed = _fixed_rules(rule, llada_texts, n)
    free = _free_tokens(rule, llada_texts, n)
    cand = np.arange(n) if free is None else np.flatnonzero(free)
    target = None
    if rule["name"] == "fixed_count":
        target = _count_target(rule, s, fixed, free)
        pick = rule.get("pick", "entropy")
        if pick not in PICKS:
            raise ValueError(f"unknown pick {pick}")
        sub = M.fixed_count(s[cand], target, PICKS[pick], rng, tau_lo=rule.get("tau_lo", 0.0), w=rule.get("w", 1.0))
        if int(sub.sum()) != min(target, len(cand)):
            raise AssertionError(f"fixed_count hid {int(sub.sum())} tokens, expected {target}")
        sub_strength = None
    else:
        sub, sub_strength = _rule_mask(rule, s[cand], rng)
    m = np.zeros(n, dtype=bool)
    m[cand] = sub
    strength = None
    if sub_strength is not None:
        strength = np.zeros(n)
        strength[cand] = sub_strength
    picked = int(m.sum())
    if rule.get("specref_expand", False):
        expanded = _fixed_rules(rule, llada_texts, n, base=m)
        if strength is not None:
            strength = np.where(expanded & ~m, 1.0, strength)
        m = expanded
    counts = {"tokens": n, "fixed_rules": int(fixed.sum()), "candidates": len(cand), "picked": picked,
              "hidden": int(m.sum()), "count_target": target}
    return m, strength, counts


def run_refine(cfg: dict) -> Path:
    from .refine import infill, load_llada, tokenize_draft

    sha = cfg.get("_git_sha") or git_sha()  # Modal sets _git_sha locally, since the container has no .git
    started = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    drafts_file = cache_dir(cfg) / "drafts.jsonl"
    _check_draft_cache(cfg)
    ids = run_ids(cfg)
    by_id = {r["id"]: r for r in map(json.loads, drafts_file.read_text().splitlines()) if r}
    missing = [i for i in ids if i not in by_id]
    if missing:
        raise ValueError(f"{len(missing)} of this run's {len(ids)} problems have no cached draft in {drafts_file} "
                         f"(first: {missing[0]}). Run the draft stage on the full split first.")
    rows = [by_id[i] for i in ids]
    out = Path(cfg["paths"]["results"]) / cfg["run_name"]
    out.mkdir(parents=True, exist_ok=True)
    rule = budgets.resolve(cfg)  # replaces `auto` parameters with the values calibrated on dev
    cfg = {**cfg, "mask": rule}
    ref = cfg["refine"]
    seeds = ref.get("seeds", [0])
    # Resume: finished problems are appended to per_problem.jsonl one by one, so a disconnect or a
    # preempted container loses at most the problem in progress. A rerun with the same settings skips
    # what's done. progress.json holds a fingerprint of the settings, so a rerun with different ones stops.
    fingerprint = hashlib.sha256(json.dumps(
        {"scoring_version": SCORER_VERSION, "mask": rule, "refine": ref, "data": cfg["data"],
         "ids": ids_sha256(ids), "drafts": _sha256(drafts_file)},
        sort_keys=True, default=str).encode()).hexdigest()[:16]
    per_problem = _load_partial(out, fingerprint, cfg["run_name"])
    (out / "progress.json").write_text(json.dumps({"fingerprint": fingerprint, "ids_sha256": ids_sha256(ids)}))
    done_ids = {p["id"] for p in per_problem}
    todo = [r for r in rows if r["id"] not in done_ids]
    if per_problem:
        print(f"Resuming {cfg['run_name']}: {len(per_problem)} of {len(rows)} problems already done.")
    model, tok = load_llada() if todo else (None, None)
    t0 = time.time()
    pp_file = (out / "per_problem.jsonl").open("a")
    with Tracker({**cfg, "_git_sha": sha}, "refine") as tracker:
        for r in todo:
            _, d_ids, d_spans = tokenize_draft(tok, r["question"], r["draft"])
            texts = [r["draft"][a:b] for a, b in d_spans]
            gold = normalize_number(r["gold"]) if r["gold"] != "None" else None
            draft_value, draft_method = extract_with_method(r["draft"])
            before = int(draft_value is not None and draft_value == gold)
            seed_edits, shares, touched, free_shares, passes, counts_all = [], [], [], [], [], []
            t_problem = time.time()
            for seed in seeds:
                pseed = problem_seed(seed, r["id"])
                rng = np.random.default_rng(pseed)
                hide, strength, counts = _make_mask(rule, r["token_spans"], r["entropy_norm"], d_spans, texts, rng)
                hidden = strength if strength is not None else hide.astype(float)
                shares.append(float(hidden.mean()) if len(hidden) else 0.0)
                touched.append(float(hide.mean()) if len(hide) else 0.0)  # differs from shares only for Soft
                free = _free_tokens(rule, texts, len(hide))
                if free is not None and free.any():
                    free_shares.append(float(hidden[free].mean()))
                stats: dict = {"check_visible": cfg["data"].get("cache_tag") == "smoke"}
                edited = (infill(model, tok, r["question"], r["draft"], hide, ref["steps"], strength,
                                 temperature=ref.get("temperature", 0.0), seed=pseed, stats=stats)
                          if hide.any() else r["draft"])
                passes.append(stats.get("passes", 0))
                if "visible_verified" in stats:
                    counts["visible_ids_verified"] = stats["visible_verified"]
                counts_all.append(counts)
                value, method = extract_with_method(edited)
                seed_edits.append({"seed": seed, "edited": edited, "scorer_version": SCORER_VERSION, "extract_method": method,
                                   "extracted_answer": str(value) if value is not None else None,
                                   "correct": int(value is not None and value == gold)})
                if seed == seeds[0]:
                    first_view = masked_view(r["draft"], d_spans, hide)
            first = seed_edits[0]
            per_problem.append({"id": r["id"], "before": before, "after": float(np.mean([e["correct"] for e in seed_edits])),
                                "draft_extract_method": draft_method,
                                "draft_extracted_answer": str(draft_value) if draft_value is not None else None,
                                "extract_method": first["extract_method"], "extracted_answer": first["extracted_answer"],
                                "seed_edits": seed_edits,
                                "masked_share": float(np.mean(shares)), "touched_share": float(np.mean(touched)),
                                "free_masked_share": float(np.mean(free_shares)) if free_shares else None,
                                "forward_passes": float(np.mean(passes)), "seconds": time.time() - t_problem,
                                "counts": counts_all[0] if len(seeds) == 1 else counts_all,
                                "edited": first["edited"], "masked_view": first_view})
            pp_file.write(json.dumps(per_problem[-1]) + "\n")
            pp_file.flush()
            i = len(per_problem)
            if tracker.enabled and (i % 25 == 0 or i == len(rows)):
                done_before = np.array([p["before"] for p in per_problem], dtype=float)
                done_after = np.array([p["after"] for p in per_problem], dtype=float)
                tracker.log({"progress/problems": i, "progress/a": float(done_after.mean()),
                             "progress/a0": float(done_before.mean()),
                             "progress/masked_share": float(np.mean([p["masked_share"] for p in per_problem])),
                             "progress/seconds_per_problem": (time.time() - t0) / max(1, i - len(done_ids))})
        pp_file.close()
        order = {pid: k for k, pid in enumerate(ids)}
        per_problem.sort(key=lambda p: order[p["id"]])
        secs = float(sum(p["seconds"] for p in per_problem))  # summed over sessions if the run was resumed
        before = np.array([p["before"] for p in per_problem], dtype=float)
        after = np.array([p["after"] for p in per_problem], dtype=float)
        fb = fix_break(before, after)
        assert check_eq1(fb), "Eq. 1 identity failed; metric bug"
        free_vals = [p["free_masked_share"] for p in per_problem if p["free_masked_share"] is not None]
        metrics = {**fb.as_dict(), "a0_ci95": _ci(before), "a_ci95": _ci(after),
                   "f_ci95": _ci(after[before == 0]), "b_ci95": _ci(1 - after[before == 1]),
                   "masked_share": float(np.mean([p["masked_share"] for p in per_problem])),
                   "touched_share": float(np.mean([p["touched_share"] for p in per_problem])),
                   "free_masked_share": float(np.mean(free_vals)) if free_vals else None,
                   "drafts_without_free_tokens": (sum(p["free_masked_share"] is None for p in per_problem)
                                                  if rule.get("choose_from", "all") == "non_math" else None),
                   "forward_passes_mean": float(np.mean([p["forward_passes"] for p in per_problem])),
                   "seconds": secs, "seconds_per_problem": secs / max(1, len(per_problem))}
        manifest = {"scorer_version": SCORER_VERSION, "config": cfg, "git_sha": sha, "date": started, "n": len(per_problem), "seeds": len(seeds),
                    "ids_sha256": ids_sha256(ids), "drafts": str(drafts_file), "drafts_sha256": _sha256(drafts_file)}
        (out / "per_problem.jsonl").write_text("".join(json.dumps(p) + "\n" for p in per_problem))
        # Small, committed per-problem outcomes so report tables can compute paired comparisons.
        (out / "outcomes.csv").write_text("id,before,after,masked_share\n" + "".join(
            f"{p['id']},{p['before']},{p['after']:.6g},{p['masked_share']:.6g}\n" for p in per_problem))
        # An empty conditioning group has an undefined rate. JSON represents it as null.
        if fb.n_wrong == 0:
            metrics["fix_rate"] = None
        if fb.n_right == 0:
            metrics["break_rate"] = None
        (out / "metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False))
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
        tracker.summary(metrics)
        if tracker.enabled:
            tracker.table("problems", [{"id": p["id"], "question": by_id[p["id"]]["question"],
                                        "masked_draft": p["masked_view"], "edited": p["edited"],
                                        "before": p["before"], "after": p["after"],
                                        "outcome": _outcome(p["before"], p["after"]),
                                        "masked_share": p["masked_share"]} for p in per_problem])
    return out


def _load_partial(out: Path, fingerprint: str, run_name: str) -> list[dict]:
    """Rows already finished by an earlier, interrupted session of this same run."""
    pp = out / "per_problem.jsonl"
    if not pp.exists() or not pp.read_text().strip():
        return []
    prog = out / "progress.json"
    old = json.loads(prog.read_text()).get("fingerprint") if prog.exists() else None
    if old != fingerprint:
        raise RuntimeError(f"{out} already has results from different settings for run '{run_name}'. "
                           "Give the new run its own run_name, or move the old folder away.")
    rows = []
    for line in pp.read_text().splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            break  # a line cut off by the interruption: redo that problem
    pp.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return rows


def _outcome(before: int, after: float) -> str:
    """Label for browsing: fixed, broken, stayed right, stayed wrong (mixed if seeds disagree)."""
    if 0 < after < 1:
        return "mixed"
    if before == 0:
        return "fixed" if after == 1 else "stayed wrong"
    return "stayed right" if after == 1 else "broken"
