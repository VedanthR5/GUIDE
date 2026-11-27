"""Phi-2 drafting and the teacher-forced feature pass (proposal §4 Baseline).

For each problem: generate a greedy draft, then reread prompt+draft once to get,
per draft token: normalized entropy s_i = H_i / log|V|, log-prob of the chosen
token, top-2 probability gap, and (per line) the mean middle-layer hidden state.
Everything is cached so later stages never rerun Phi-2.

T0 smoke evidence and answer-extraction caveats: docs/tasks/T0-smoke.md.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

import numpy as np

from .answers import SCORER_VERSION, STOP_STRINGS, extract_with_method, gold_answer, trim_at_stop
from .checker import split_lines

PROMPT = "Question: {question}\nAnswer: Let's think step by step.\n"
PROMPTS = {
    "current": PROMPT,
    "boxed": "Question: {question}\nPut your final numeric answer in \\boxed{{...}}.\nAnswer: Let's think step by step.\n",
}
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
    text = _decode(tok, ids)
    spans, start = [], 0
    for i in range(len(ids)):
        prefix = _decode(tok, ids[:i + 1])
        # Byte-level BPE may split a Unicode character across several tokens.
        # Each contributing token overlaps that character until it decodes in full.
        stable = prefix
        while stable and not text.startswith(stable):
            stable = stable[:-1]
        end = len(stable)
        partial = len(stable) < len(prefix)
        spans.append((start, min(len(text), end + int(partial))))
        start = end
    return text, spans


def _decode(tok, ids):
    return tok.decode(ids, skip_special_tokens=True, clean_up_tokenization_spaces=False)


def kept_generation(tok, ids, max_new_tokens, prompt=""):
    eos = tok.eos_token_id in ids
    generated = ids[:ids.index(tok.eos_token_id)] if eos else ids
    text, spans = _token_spans(tok, generated)
    kept, marker = trim_at_stop(text)
    # Transformers sees the prompt as well. A heading at generated character
    # zero can complete a stop whose newline was the last prompt character.
    if prompt.endswith("\n") and any(("\n" + text).startswith(s) for s in STOP_STRINGS):
        return [], "", [], "stop_string"
    if marker is not None:
        size = sum(end <= len(kept) for _, end in spans)
        generated = generated[:size]
        # A multi-character token may straddle the boundary. Retokenize only
        # its retained characters, then teacher-force those exact IDs.
        prefix = _decode(tok, generated)
        if not kept.startswith(prefix):
            raise ValueError("Stop boundary splits an undecodable token prefix")
        generated += tok.encode(kept[len(prefix):], add_special_tokens=False)
        text, spans = _token_spans(tok, generated)
        if text != kept:
            raise ValueError("Retained IDs do not decode to the stopped draft")
        reason = "stop_string"
    elif eos:
        reason = "eos"
    elif len(generated) == max_new_tokens:
        reason = "max_tokens"
    else:
        raise ValueError("Generation ended without EOS, a stop string, or the token limit")
    return generated, text, spans, reason


def _line_spans(text: str) -> list[tuple[int, int]]:
    spans, pos = [], 0
    for line in split_lines(text):
        start = text.find(line, pos)
        if start < 0:
            start = pos
        spans.append((start, start + len(line)))
        pos = start + len(line)
    return spans


def draft_and_features(model, tok, question: str, max_new_tokens: int = 256, prompt_name: str = "current") -> dict:
    prompt = PROMPTS[prompt_name].format(question=question)
    return generate_features(model, tok, prompt, max_new_tokens, kept_generation, STOP_STRINGS)


def generate_features(model, tok, prompt, max_new_tokens, retain, stop_strings=()):
    """Generate a continuation, retain the requested IDs, and reread only those IDs."""
    import torch

    p_ids = tok(prompt, return_tensors="pt").input_ids.to(model.device)
    with torch.no_grad():
        gen = model.generate(p_ids, max_new_tokens=max_new_tokens, do_sample=False,
                             pad_token_id=tok.eos_token_id, **(
                                 {"stop_strings": list(stop_strings), "tokenizer": tok} if stop_strings else {}
                             ))
    d_ids, text, spans, stop_reason = retain(tok, gen[0, p_ids.shape[1]:].tolist(), max_new_tokens, prompt)

    full = torch.tensor([p_ids[0].tolist() + d_ids], device=model.device)
    with torch.no_grad():
        out = model(full, output_hidden_states=True)
    P = p_ids.shape[1]
    logits = out.logits[0, P - 1: P - 1 + len(d_ids)].float()
    logp = torch.log_softmax(logits, dim=-1)
    probs = logp.exp()
    ent = -(probs * logp).sum(-1)
    V = logits.shape[-1]
    chosen = torch.tensor(d_ids, dtype=torch.long, device=logits.device)
    top2 = probs.topk(2, dim=-1).values
    mid = out.hidden_states[len(out.hidden_states) // 2][0, P: P + len(d_ids)].float()

    lines = _line_spans(text)
    line_hidden = []
    for (ls, le) in lines:
        idx = [i for i, (s, e) in enumerate(spans) if s < le and e > ls]
        line_hidden.append(mid[idx].mean(0).cpu().numpy() if idx else np.zeros(mid.shape[-1], dtype=np.float32))

    features = {
        "stop_reason": stop_reason,
        "draft": text,
        "token_ids": d_ids,
        "token_spans": spans,
        "line_spans": lines,
        "entropy_norm": (ent / math.log(V)).cpu().numpy().tolist(),
        "logprob": logp.gather(-1, chosen[:, None])[:, 0].cpu().numpy().tolist(),
        "top2_gap": (top2[:, 0] - top2[:, 1]).cpu().numpy().tolist(),
        "_line_hidden": np.stack(line_hidden).astype(np.float16) if line_hidden else np.zeros((0, mid.shape[-1]), np.float16),
    }


    validate_alignment(features, tok)
    return features


def validate_alignment(features, tok):
    ids, text = features["token_ids"], features["draft"]
    if any(len(features[key]) != len(ids) for key in ("token_spans", "entropy_norm", "logprob", "top2_gap")):
        raise ValueError("Draft token and feature counts differ")
    spans = features["token_spans"]
    if _decode(tok, ids) != text or any(not 0 <= a <= b <= len(text) for a, b in spans):
        raise ValueError("Draft token offsets or decoded text differ")
    if features["line_spans"] != _line_spans(text) or len(features["_line_hidden"]) != len(features["line_spans"]):
        raise ValueError("Draft line offsets and hidden states differ")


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
        append: bool = False, prompt_name: str = "current", score_drafts: bool = True) -> Path:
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
            started = time.perf_counter()
            feats = draft_and_features(model, tok, p["question"], max_new_tokens, prompt_name)
            feats["draft_seconds"] = time.perf_counter() - started
            hidden[p["id"]] = feats.pop("_line_hidden")
            gold = gold_answer(p["answer"])
            row = {**p, **feats, "gold": str(gold)}
            if score_drafts:
                value, method = extract_with_method(feats["draft"])
                row.update(draft_correct=int(value is not None and value == gold),
                           scorer_version=SCORER_VERSION, extract_method=method,
                           extracted_answer=str(value) if value is not None else None)
            f.write(json.dumps(row) + "\n")
            f.flush()
            if k % 50 == 0:
                save_hidden(npz, hidden)
    save_hidden(npz, hidden)
    return out_dir
