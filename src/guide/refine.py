"""LLaDA infilling of a masked draft (proposal §4 Baseline, Main method).

Hidden positions start as [M]. At each of S steps LLaDA predicts every hidden
position and commits its |M|/S most confident guesses (low-confidence
remasking, as in the official LLaDA code). Visible tokens never change.
Soft mode feeds (1 - p) e(d_i) + p e([M]) for still-uncommitted positions.

T0 smoke evidence and timings: docs/tasks/T0-smoke.md.
"""
from __future__ import annotations

import math

import numpy as np

MODEL_ID = "GSAI-ML/LLaDA-8B-Instruct"
MASK_ID = 126336  # LLaDA's <|mdm_mask|> token (ML-GSAI/LLaDA generate.py)


def load_llada():
    import torch
    from transformers import AutoModel, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True)
    model = AutoModel.from_pretrained(MODEL_ID, trust_remote_code=True, torch_dtype=torch.bfloat16, device_map="auto")
    model.eval()
    return model, tok


def tokenize_draft(tok, question: str, draft: str):
    """Return prompt ids, draft ids, and draft token char spans (LLaDA tokenizer)."""
    prompt = tok.apply_chat_template([{"role": "user", "content": question}], add_generation_prompt=True, tokenize=False)
    p_ids = tok(prompt, add_special_tokens=False).input_ids
    enc = tok(draft, add_special_tokens=False, return_offsets_mapping=True)
    return p_ids, enc.input_ids, [tuple(s) for s in enc.offset_mapping]


def infill(model, tok, question: str, draft: str, hide: np.ndarray, steps: int,
           strength: np.ndarray | None = None, temperature: float = 0.0, seed: int = 0,
           stats: dict | None = None) -> str:
    """hide: bool per LLaDA draft token. strength: Soft blend p_i (None = hard mask).
    temperature > 0 samples (needed for K > 1 with deterministic rules like TopK).
    stats, if given, gets "passes": the number of LLaDA forward passes actually run (min(S, |M|))."""
    import torch

    p_ids, d_ids, _ = tokenize_draft(tok, question, draft)
    assert len(hide) == len(d_ids), "mask length must match LLaDA draft tokens"
    P = len(p_ids)
    x = torch.tensor([p_ids + d_ids], device=model.device)
    pending = torch.zeros_like(x, dtype=torch.bool)
    pending[0, P:] = torch.tensor(hide, device=x.device)
    if strength is None:
        x[pending] = MASK_ID
    gen = torch.Generator(device=x.device).manual_seed(seed)
    emb = model.get_input_embeddings()
    blend = None
    if strength is not None:
        blend = torch.zeros(x.shape, device=x.device, dtype=torch.float32)
        blend[0, P:] = torch.tensor(strength, device=x.device, dtype=torch.float32)

    n_left = int(pending.sum())
    passes = 0
    for step in range(steps):
        if n_left == 0:
            break
        passes += 1
        with torch.no_grad():
            if blend is None:
                logits = model(x).logits
            else:
                e = emb(x).float()
                e_mask = emb(torch.tensor([MASK_ID], device=x.device)).float()[0]
                w = (blend * pending).unsqueeze(-1)
                e = (1 - w) * e + w * e_mask
                logits = model(inputs_embeds=e.to(emb.weight.dtype)).logits
        logits = logits.float()
        if temperature > 0:
            g = -torch.log(-torch.log(torch.rand(logits.shape, generator=gen, device=logits.device) + 1e-9) + 1e-9)
            x0 = (logits / temperature + g).argmax(-1)
        else:
            x0 = logits.argmax(-1)
        conf = torch.softmax(logits, -1).gather(-1, x0.unsqueeze(-1)).squeeze(-1)
        conf = torch.where(pending, conf, torch.full_like(conf, -1.0))
        k = math.ceil(n_left / (steps - step))
        idx = conf[0].topk(k).indices
        x[0, idx] = x0[0, idx]
        pending[0, idx] = False
        n_left = int(pending.sum())
    if stats is not None:
        stats["passes"] = passes
    edited_ids = x[0, P:].tolist()
    if stats is not None and stats.get("check_visible"):
        visible = np.flatnonzero(~hide)
        assert all(edited_ids[i] == d_ids[i] for i in visible), "A visible draft token changed"
        stats["visible_verified"] = len(visible)
        if "changed_tokens" in stats:
            stats["changed_tokens"] = sum(before != after for before, after in zip(d_ids, edited_ids))
    return tok.decode(edited_ids, skip_special_tokens=True)
