"""Reuse the draft entropy readback for code continuations."""
from __future__ import annotations

from .code_prompt import code_prompt, trim_code_stop
from .draft import _decode, _token_spans, generate_features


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


def draft_code_and_features(model, tokenizer, problem, max_new_tokens):
    """Retain the same code prefix for entropy, infilling and subsequent grading."""
    return generate_features(model, tokenizer, code_prompt(problem), max_new_tokens, retain_code_generation)
