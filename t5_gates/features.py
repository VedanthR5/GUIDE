"""Phi-2 features from each draft's generated token IDs, written as an upstream draft cache.

`guide.draft.generate_features` generates a continuation, keeps the retained IDs and rereads them once. Here the
draft is already generated, so a stand-in model returns the saved IDs from `generate` and passes every other call
to Phi-2. The reread, the feature arithmetic and the alignment checks are upstream's own code, unchanged.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from .common import DRAFT_OPTIONS, PHI2_REVISION


class GivenIds:
    """Wraps Phi-2 so `generate` returns the prompt followed by the saved draft IDs."""

    def __init__(self, model, draft_ids: list[int]):
        self._model = model
        self._draft_ids = list(draft_ids)

    @property
    def device(self):
        return self._model.device

    def generate(self, prompt_ids, **_):
        import torch
        tail = torch.tensor([self._draft_ids], dtype=prompt_ids.dtype, device=prompt_ids.device).reshape(1, -1)
        return torch.cat([prompt_ids, tail], dim=1)

    def __call__(self, *args, **kwargs):
        return self._model(*args, **kwargs)


def features_from_ids(model, tok, question: str, draft_ids: list[int], stop_reason: str, text: str,
                      prompt_name: str = DRAFT_OPTIONS["prompt"]) -> dict:
    """Upstream's feature pass on given IDs. Raises unless the IDs decode to exactly `text`."""
    from guide.draft import PROMPTS, _token_spans, generate_features

    def retain(tok_, ids, max_new_tokens, prompt=""):
        decoded, spans = _token_spans(tok_, ids)
        if decoded != text:
            raise ValueError("Saved token IDs do not decode to the frozen draft text")
        return list(ids), decoded, spans, stop_reason

    prompt = PROMPTS[prompt_name].format(question=question)
    return generate_features(GivenIds(model, draft_ids), tok, prompt, max(1, len(draft_ids)), retain)


def load_phi2(revision: str = PHI2_REVISION, quant_4bit: bool = DRAFT_OPTIONS["quant_4bit"]):
    """`guide.draft.load_phi2` with the model revision pinned."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    from guide.draft import MODEL_ID

    tok = AutoTokenizer.from_pretrained(MODEL_ID, revision=revision)
    kwargs = {"torch_dtype": torch.float16, "device_map": "auto", "revision": revision}
    if quant_4bit:
        from transformers import BitsAndBytesConfig
        kwargs["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16)
    model = AutoModelForCausalLM.from_pretrained(MODEL_ID, **kwargs)
    model.eval()
    return model, tok


def cache_row(problem: dict, feats: dict, seconds: float) -> dict:
    """The same row `guide.draft.run` writes, with answer scoring on."""
    from guide.answers import SCORER_VERSION, extract_with_method, gold_answer

    gold = gold_answer(problem["answer"])
    value, method = extract_with_method(feats["draft"])
    return {**problem, **feats, "draft_seconds": seconds, "gold": str(gold),
            "draft_correct": int(value is not None and value == gold), "scorer_version": SCORER_VERSION,
            "extract_method": method, "extracted_answer": str(value) if value is not None else None}


def build_cache(drafts: list[dict], problems: dict[str, dict], out_dir: Path, model, tok) -> dict:
    """Write drafts.jsonl, line_hidden.npz and draft_settings.json in the layout `guide.pipeline` reads."""
    from guide.draft import save_hidden
    from guide.pipeline import _draft_settings

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    settings = _draft_settings({"draft": DRAFT_OPTIONS})
    hidden, lines = {}, []
    t0 = time.time()
    for d in drafts:
        problem = problems[d["id"]]
        if problem["question"] != d["question"]:
            raise ValueError(f"{d['id']}: question differs from GSM8K")
        started = time.perf_counter()
        feats = features_from_ids(model, tok, d["question"], d["token_ids"], d["stop_reason"], d["draft"])
        hidden[d["id"]] = feats.pop("_line_hidden")
        lines.append(json.dumps(cache_row(problem, feats, time.perf_counter() - started)) + "\n")
    (out_dir / "drafts.partial.jsonl").write_text("".join(lines))
    save_hidden(out_dir / "line_hidden.npz", hidden)
    (out_dir / "drafts.partial.jsonl").replace(out_dir / "drafts.jsonl")
    (out_dir / "draft_settings.json").write_text(json.dumps(settings, indent=2))
    return {"drafts": len(drafts), "seconds": round(time.time() - t0, 1),
            "lines": int(sum(len(h) for h in hidden.values())), "hidden_dim": _dim(hidden)}


def _dim(hidden: dict[str, np.ndarray]) -> int | None:
    shapes = {h.shape[1] for h in hidden.values() if h.ndim == 2 and h.shape[0]}
    return shapes.pop() if len(shapes) == 1 else None
