"""Reuse the draft entropy readback for code continuations."""
from __future__ import annotations

from .code_prompt import code_prompt, trim_code_stop
from .draft import _decode, _line_spans, _token_spans, generate_features


def retain_code_generation(tokenizer, generated, max_new_tokens, _prompt):
    eos = tokenizer.eos_token_id in generated
    ids = generated[:generated.index(tokenizer.eos_token_id)] if eos else generated
    raw, spans = _token_spans(tokenizer, ids)
    retained, marker = trim_code_stop(raw)
    if marker is not None:
        end = sum(stop <= len(retained) for _, stop in spans)
        prefix = _decode(tokenizer, ids[:end])
        if not retained.startswith(prefix):
            raise ValueError("Code stop boundary splits an undecodable token prefix")
        ids = ids[:end] + tokenizer.encode(retained[len(prefix):], add_special_tokens=False)
        text, spans = _token_spans(tokenizer, ids)
        if text != retained:
            raise ValueError("Retained IDs do not decode to the stopped code")
        return ids, text, spans, "code_stop"
    if not eos and len(ids) != max_new_tokens:
        raise ValueError("Code generation ended without EOS or the token limit")
    return ids, raw, spans, "eos" if eos else "max_tokens"


FEATURES = ("entropy_norm", "logprob", "top2_gap")


def cut_cached_draft(row, tokenizer):
    """Apply the current code stop to a cached draft at a Phi-2 token boundary.

    Phi-2 is causal, so the teacher-forced features of the kept tokens do not depend on the dropped tail.
    Only the tokens that end inside the stopped text are kept, so the cut can drop trailing whitespace
    but never code."""
    retained, marker = trim_code_stop(row["draft"])
    if marker is None:
        return {**row, "cut_from_tokens": len(row["token_ids"])}
    end = sum(stop <= len(retained) for _, stop in row["token_spans"])
    ids = row["token_ids"][:end]
    text, spans = _token_spans(tokenizer, ids)
    if (not retained.startswith(text) or retained[len(text):].strip()
            or list(map(list, spans)) != [list(s) for s in row["token_spans"][:end]]):
        raise ValueError(f"Cut on {row['id']} does not fall on a whitespace token boundary")
    if trim_code_stop(text)[0] != text:
        raise ValueError(f"Cut draft on {row['id']} is not stable under the code stop")
    return {**row, "draft": text, "token_ids": ids, "token_spans": [list(s) for s in spans],
            "line_spans": [list(s) for s in _line_spans(text)], **{key: row[key][:end] for key in FEATURES},
            "stop_reason": "code_stop", "cut_from_tokens": len(row["token_ids"])}


def draft_code_and_features(model, tokenizer, problem, max_new_tokens):
    """Retain the same code prefix for entropy, infilling and subsequent grading."""
    return generate_features(model, tokenizer, code_prompt(problem), max_new_tokens, retain_code_generation)
