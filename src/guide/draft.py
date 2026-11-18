"""Phi-2 drafting and the teacher-forced feature pass (proposal §4 Baseline).

For each problem: generate a greedy draft, then reread prompt+draft once to get,
per draft token: normalized entropy s_i = H_i / log|V|, log-prob of the chosen
token, top-2 probability gap, and (per line) the mean middle-layer hidden state.
Everything is cached so later stages never rerun Phi-2.

STATUS: written against the transformers API, not yet run on a GPU.
First run on Colab/Modal with `limit: 8` and fix anything that breaks.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import numpy as np

from .answers import gold_answer, is_correct
from .checker import split_lines

PROMPT = "Question: {question}\nAnswer: Let's think step by step.\n"
MODEL_ID = "microsoft/phi-2"


def load_phi2(quant_4bit: bool = True):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(MODEL_ID)
    kwargs = {"torch_dtype": torch.float16, "device_map": "auto"}
    if quant_4bit:
        from transformers import BitsAndBytesConfig
        kwargs["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16)
    model = AutoModelForCausalLM.from_pretrained(MODEL_ID, **kwargs)
    model.eval()
    return model, tok


def _token_spans(tok, ids: list[int]) -> tuple[str, list[tuple[int, int]]]:
    """Decode token by token so each draft token gets [start, end) char offsets."""
    spans, text = [], ""
    for k in range(len(ids)):
        new = tok.decode(ids[: k + 1], skip_special_tokens=True)
        spans.append((len(text), len(new)))
        text = new
    return text, spans


def _line_spans(text: str) -> list[tuple[int, int]]:
    spans, pos = [], 0
    for line in split_lines(text):
        start = text.find(line, pos)
        if start < 0:
            start = pos
        spans.append((start, start + len(line)))
        pos = start + len(line)
    return spans


def draft_and_features(model, tok, question: str, max_new_tokens: int = 256) -> dict:
    import torch

    prompt = PROMPT.format(question=question)
    p_ids = tok(prompt, return_tensors="pt").input_ids.to(model.device)
    with torch.no_grad():
        gen = model.generate(p_ids, max_new_tokens=max_new_tokens, do_sample=False,
                             pad_token_id=tok.eos_token_id)
    d_ids = gen[0, p_ids.shape[1]:].tolist()
    if tok.eos_token_id in d_ids:
        d_ids = d_ids[: d_ids.index(tok.eos_token_id)]
    # Phi-2 often keeps going with a new "Question:"; cut there.
    text, spans = _token_spans(tok, d_ids)
    cut = text.find("\nQuestion:")
    if cut > 0:
        keep = [i for i, (s, _) in enumerate(spans) if s < cut]
        d_ids, spans = d_ids[: len(keep)], spans[: len(keep)]
        text = text[:cut]

    full = torch.tensor([p_ids[0].tolist() + d_ids], device=model.device)
    with torch.no_grad():
        out = model(full, output_hidden_states=True)
    P = p_ids.shape[1]
    logits = out.logits[0, P - 1: P - 1 + len(d_ids)].float()
    logp = torch.log_softmax(logits, dim=-1)
    probs = logp.exp()
    ent = -(probs * logp).sum(-1)
    V = logits.shape[-1]
    chosen = torch.tensor(d_ids, device=logits.device)
    top2 = probs.topk(2, dim=-1).values
    mid = out.hidden_states[len(out.hidden_states) // 2][0, P: P + len(d_ids)].float()

    lines = _line_spans(text)
    line_hidden = []
    for (ls, le) in lines:
        idx = [i for i, (s, e) in enumerate(spans) if s < le and e > ls]
        line_hidden.append(mid[idx].mean(0).cpu().numpy() if idx else np.zeros(mid.shape[-1], dtype=np.float32))

    return {
        "draft": text,
        "token_ids": d_ids,
        "token_spans": spans,
        "line_spans": lines,
        "entropy_norm": (ent / math.log(V)).cpu().numpy().tolist(),
        "logprob": logp.gather(-1, chosen[:, None])[:, 0].cpu().numpy().tolist(),
        "top2_gap": (top2[:, 0] - top2[:, 1]).cpu().numpy().tolist(),
        "_line_hidden": np.stack(line_hidden).astype(np.float16) if line_hidden else np.zeros((0, mid.shape[-1]), np.float16),
    }


def load_hidden(npz: Path) -> dict[str, np.ndarray]:
    """Line hidden states saved so far, or {} if the file is missing or unreadable."""
    if not npz.exists():
        return {}
    try:
        with np.load(npz) as f:
            return {k: f[k] for k in f.files}
    except Exception as exc:  # e.g. a save cut off by an older version of this code
        print(f"warning: could not read {npz} ({exc}); treating it as empty")
        return {}


def save_hidden(npz: Path, hidden: dict[str, np.ndarray]) -> None:
    """Write to a temporary file and then rename it, so a crash mid-save never leaves a broken archive."""
    tmp = npz.with_name(npz.stem + ".partial.npz")
    np.savez_compressed(tmp, **hidden)
    os.replace(tmp, npz)


def run(problems: list[dict], out_dir: Path, quant_4bit: bool = True, max_new_tokens: int = 256,
        append: bool = False) -> Path:
    """Write drafts.jsonl (one row per problem, flushed as it goes) and line_hidden.npz to out_dir.
    append=True adds to an existing cache (resuming an interrupted run) instead of replacing it.
    Line hidden states are saved every 50 problems. On resume, pipeline.run_draft keeps only drafts
    whose hidden states were saved and redrafts the rest, so the cache never has drafts without features."""
    out_dir.mkdir(parents=True, exist_ok=True)
    npz = out_dir / "line_hidden.npz"
    hidden = load_hidden(npz) if append else {}
    if not problems:
        return out_dir
    model, tok = load_phi2(quant_4bit)
    with (out_dir / "drafts.jsonl").open("a" if append else "w") as f:
        for k, p in enumerate(problems, 1):
            feats = draft_and_features(model, tok, p["question"], max_new_tokens)
            hidden[p["id"]] = feats.pop("_line_hidden")
            gold = gold_answer(p["answer"])
            row = {**p, **feats, "gold": str(gold), "draft_correct": int(is_correct(feats["draft"], gold))}
            f.write(json.dumps(row) + "\n")
            f.flush()
            if k % 50 == 0:
                save_hidden(npz, hidden)
    save_hidden(npz, hidden)
    return out_dir
