"""Run MBPP validation draft readback and SpecRef inference."""
from __future__ import annotations

import time

from .code_draft import retain_code_generation
from .draft import generate_features
from .pipeline import _make_mask
from .refine import infill, tokenize_draft


def draft_rows(model, tokenizer, prompts, max_new_tokens):
    rows = []
    for prompt in prompts:
        started = time.monotonic()
        features = generate_features(model, tokenizer, prompt["prompt"], max_new_tokens, retain_code_generation)
        features.pop("_line_hidden")
        rows.append({**prompt, **features, "draft_seconds": time.monotonic() - started})
    return rows


def refine_rows(model, tokenizer, rows, mask, steps):
    edits = []
    for row in rows:
        started = time.monotonic()
        draft, prompt = row["draft"], row["prompt"]
        _, _, offsets = tokenize_draft(tokenizer, prompt, draft)
        mask_tokens = [draft[a:b] for a, b in offsets]
        hide, strength, counts = _make_mask(mask, row["token_spans"], row["entropy_norm"], offsets, mask_tokens, None)
        stats = {"check_visible": True}
        edited = infill(model, tokenizer, prompt, draft, hide, steps, strength, stats=stats) if len(hide) else draft
        if stats.get("visible_verified", 0) + counts["hidden"] != counts["tokens"]:
            raise ValueError(f"Visible-token verification failed on {row['id']}")
        edits.append({"id": row["id"], "edit": edited, "counts": counts, "forward_passes": stats.get("passes", 0),
                      "refine_seconds": time.monotonic() - started})
    return edits
