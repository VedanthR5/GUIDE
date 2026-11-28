"""T5 finder-guided refinement on the shared dev 100 (decisions.md, 2026-11-27, consequence-covering masks).

Each draft gets named arms, each a sorted list of LLaDA draft-token indices. An empty arm means the finder
abstained and the draft is kept as written. Identical masks on one draft are refined once.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from .answers import extract_with_method, normalize_number
from .evaluate import bootstrap_ci, mcnemar_exact
from .mask import fixed_count
from .pipeline import problem_seed
from .refine import infill, tokenize_draft

FINDER_ARMS = ("tail", "tail_entropy", "trace", "trace_entropy")


def line_range(ranges: dict, line_id: str) -> range:
    span = ranges[line_id]
    if not span or not 0 <= span[0] < span[1]:
        raise ValueError(f"No nonempty token span for {line_id}")
    return range(*span)


def finder_arms(prefix: str, first_line: str | None, trace_lines: list[str], ranges: dict,
                scores: np.ndarray) -> dict[str, list[int]]:
    """Line plus tail, line plus traced dependents, and entropy at each of their exact counts."""
    if first_line is None:
        return {f"{prefix}_{arm}": [] for arm in FINDER_ARMS}
    n = len(scores)
    tail = list(range(line_range(ranges, first_line)[0], n))
    trace = sorted({i for line in [first_line, *trace_lines] for i in line_range(ranges, line)})

    def entropy(count):
        return np.flatnonzero(fixed_count(scores, count, "topk", None)).tolist()

    return {f"{prefix}_tail": tail, f"{prefix}_tail_entropy": entropy(len(tail)),
            f"{prefix}_trace": trace, f"{prefix}_trace_entropy": entropy(len(trace))}


def fixed_suffix(n_tokens: int, fraction: float) -> list[int]:
    """The last ceil(fraction * n) tokens of every draft, with no finder."""
    if not 0 < fraction < 1:
        raise ValueError("Suffix fraction must be between 0 and 1")
    return list(range(n_tokens - math.ceil(fraction * n_tokens), n_tokens))


def checked(arms: dict, n_tokens: int) -> dict[str, tuple[int, ...]]:
    masks = {name: tuple(tokens) for name, tokens in arms.items()}
    for mask in masks.values():
        if any(type(i) is not int or not 0 <= i < n_tokens for i in mask) or tuple(sorted(set(mask))) != mask:
            raise ValueError("Masks must contain unique, ordered draft token indices")
    for name, mask in masks.items():
        if name.endswith("_entropy") and len(mask) != len(masks[name.removesuffix("_entropy")]):
            raise ValueError(f"{name} must match its finder arm's token count")
    return masks


def refine_arms(records, drafts, model, tokenizer, ref):
    """Refine each distinct nonempty mask once per draft. Empty masks keep the draft."""
    if ref != {"steps": 64, "temperature": 0.0, "seeds": [0]}:
        raise ValueError("T5 refinement uses the frozen greedy S=64 settings")
    for record in records:
        ident = record["id"]
        draft = drafts[ident]
        question, text = draft["question"], draft["draft"]
        if hashlib.sha256(text.encode()).hexdigest() != record["draft_sha256"]:
            raise ValueError(f"Frozen draft differs for {ident}")
        gold = normalize_number(draft["gold"])
        before_value, _ = extract_with_method(text)
        before = int(before_value is not None and before_value == gold)
        _, tokens, _ = tokenize_draft(tokenizer, question, text)
        if len(tokens) != record["draft_tokens"]:
            raise ValueError(f"Token count differs from the plan for {ident}")
        masks = checked(record["arms"], len(tokens))
        by_mask = {(): {"masked_share": 0.0, "forward_passes": 0, "seconds": 0.0, "edited": None,
                        "extracted_answer": None if before_value is None else str(before_value),
                        "correct": before}}
        for indices in dict.fromkeys(m for m in masks.values() if m):
            hide = np.zeros(len(tokens), dtype=bool)
            hide[list(indices)] = True
            stats = {"check_visible": True}
            started = time.monotonic()
            edited = infill(model, tokenizer, question, text, hide, ref["steps"], temperature=ref["temperature"],
                            seed=problem_seed(ref["seeds"][0], ident), stats=stats)
            value, _ = extract_with_method(edited)
            by_mask[indices] = {"masked_share": len(indices) / len(tokens), "forward_passes": stats["passes"],
                                "seconds": time.monotonic() - started, "edited": edited,
                                "extracted_answer": None if value is None else str(value),
                                "correct": int(value is not None and value == gold)}
        yield {"id": ident, "draft_sha256": record["draft_sha256"], "before": before, "draft_tokens": len(tokens),
               "distinct_masks": len(by_mask) - 1,
               "arms": {name: {"edited_draft": bool(mask), **by_mask[mask]} for name, mask in masks.items()}}


def write_atomic_json(path, data):
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        json.dump(data, stream, allow_nan=False)
    Path(stream.name).replace(path)


def checkpoint_rows(directory, plan_sha256, records, worker, persist, batch_size=64):
    """Commit complete batches for one frozen plan and replay them in plan order after interruption."""
    directory.mkdir(parents=True, exist_ok=True)
    rows, reused = [], 0
    for start in range(0, len(records), batch_size):
        batch = records[start:start + batch_size]
        checkpoint = directory / f"{start:04d}.json"
        identity = {"plan_sha256": plan_sha256, "start": start,
                    "ids": [[record["id"], record["draft_sha256"]] for record in batch]}
        existing = checkpoint.exists()
        result = json.loads(checkpoint.read_bytes()) if existing else {**identity, "rows": list(worker(batch))}
        output_rows = result["rows"]
        if (any(result.get(key) != value for key, value in identity.items())
                or [[row["id"], row["draft_sha256"]] for row in output_rows] != identity["ids"]):
            raise ValueError("T5 batch checkpoint does not match the frozen plan")
        if existing:
            reused += len(output_rows)
        else:
            write_atomic_json(checkpoint, result)
            persist()
        rows.extend(output_rows)
    return rows, reused


def _paired(after_a, after_b, before):
    change = after_a - after_b
    return {"n": len(before), "correct_a": int(after_a.sum()), "correct_b": int(after_b.sum()),
            "delta_accuracy": float(change.mean()), "paired_ci95": bootstrap_ci(change),
            "mcnemar": mcnemar_exact(after_a, after_b),
            "fixes_a": int(((before == 0) & (after_a == 1)).sum()), "fixes_b": int(((before == 0) & (after_b == 1)).sum()),
            "breaks_a": int(((before == 1) & (after_a == 0)).sum()), "breaks_b": int(((before == 1) & (after_b == 0)).sum())}


def summarize(rows, references: dict[str, dict[str, int]], pairs: list[tuple[str, str]]) -> dict:
    """F, B, A, masked share, edit rate and cost per arm, then paired accuracy contrasts."""
    rows = sorted(rows, key=lambda row: row["id"])
    before = np.array([row["before"] for row in rows], dtype=int)
    after = {name: np.array([row["arms"][name]["correct"] for row in rows], dtype=int) for name in rows[0]["arms"]}
    for name, by_id in references.items():
        after[name] = np.array([by_id[row["id"]] for row in rows], dtype=int)
    wrong, right = before == 0, before == 1
    arms = {}
    for name, values in after.items():
        entry = {"n": len(rows), "accuracy": float(values.mean()),
                 "fixes": int((wrong & (values == 1)).sum()), "initially_wrong": int(wrong.sum()),
                 "breaks": int((right & (values == 0)).sum()), "initially_right": int(right.sum())}
        entry["fix_rate"] = entry["fixes"] / entry["initially_wrong"] if entry["initially_wrong"] else None
        entry["break_rate"] = entry["breaks"] / entry["initially_right"] if entry["initially_right"] else None
        if name in rows[0]["arms"]:
            cells = [row["arms"][name] for row in rows]
            entry.update(masked_share_mean=float(np.mean([c["masked_share"] for c in cells])),
                         edit_rate=float(np.mean([c["edited_draft"] for c in cells])),
                         forward_passes=int(sum(c["forward_passes"] for c in cells)),
                         seconds=float(sum(c["seconds"] for c in cells)))
        arms[name] = entry
    return {"n": len(rows), "initial_accuracy": float(before.mean()), "arms": arms,
            "paired": {f"{a}__vs__{b}": _paired(after[a], after[b], before) for a, b in pairs},
            "distinct_masks": int(sum(row["distinct_masks"] for row in rows))}
