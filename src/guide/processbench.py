"""ProcessBench GSM8K as an external RQ6 test: one line per step, Phi-2 features by teacher forcing.

ProcessBench (Zheng et al., 2024, Qwen/ProcessBench, Apache-2.0) labels the index of the first wrong
step, or -1 when every step is right. A finder's decision is the first step that holds a line it flags.
The solutions were written by other models, so Phi-2 reads them as text and does not generate them.
"""

from __future__ import annotations

import math

import numpy as np

from .checker import split_lines
from .draft import PROMPTS, _line_spans, _token_spans, validate_alignment


def solution_text(steps: list[str]) -> str:
    """Join steps one per line. Newlines inside a step become spaces so that a line is a step."""
    lines = [" ".join(step.split()) for step in steps]
    if any(not line for line in lines):
        raise ValueError("ProcessBench step is empty")
    return "\n".join(lines)


def to_row(item: dict) -> dict:
    """A draft-shaped row (id, question, draft, label, step character starts) without Phi-2 features."""
    text = solution_text(item["steps"])
    starts, position = [], 0
    for line in text.split("\n"):
        starts.append(position)
        position += len(line) + 1
    label = item["label"]
    if not -1 <= label < len(item["steps"]):
        raise ValueError(f"Label outside the steps for {item['id']}")
    return {"id": f"processbench-{item['id']}", "question": item["problem"], "draft": text,
            "label": label, "step_starts": starts, "final_answer_correct": item["final_answer_correct"], "generator": item["generator"]}


def teacher_forced_features(model, tok, question: str, text: str, prompt_name: str = "current") -> dict:
    """The frozen T1 feature pass on a given solution: per-token entropy, log-prob, top-2 gap, line hidden."""
    import torch

    prompt = PROMPTS[prompt_name].format(question=question)
    p_ids = tok(prompt, return_tensors="pt").input_ids.to(model.device)
    d_ids = tok.encode(text, add_special_tokens=False)
    decoded, spans = _token_spans(tok, d_ids)
    if decoded != text:
        raise ValueError("Solution text does not round-trip through the Phi-2 tokenizer")
    full = torch.tensor([p_ids[0].tolist() + d_ids], device=model.device)
    with torch.no_grad():
        out = model(full, output_hidden_states=True)
    P = p_ids.shape[1]
    logits = out.logits[0, P - 1: P - 1 + len(d_ids)].float()
    logp = torch.log_softmax(logits, dim=-1)
    probs = logp.exp()
    ent = -(probs * logp).sum(-1)
    chosen = torch.tensor(d_ids, dtype=torch.long, device=logits.device)
    top2 = probs.topk(2, dim=-1).values
    mid = out.hidden_states[len(out.hidden_states) // 2][0, P: P + len(d_ids)].float()
    lines = _line_spans(text)
    line_hidden = []
    for ls, le in lines:
        idx = [i for i, (s, e) in enumerate(spans) if s < le and e > ls]
        line_hidden.append(mid[idx].mean(0).cpu().numpy() if idx else np.zeros(mid.shape[-1], dtype=np.float32))
    features = {
        "draft": text, "token_ids": d_ids, "token_spans": spans, "line_spans": lines,
        "entropy_norm": (ent / math.log(logits.shape[-1])).cpu().numpy().tolist(),
        "logprob": logp.gather(-1, chosen[:, None])[:, 0].cpu().numpy().tolist(),
        "top2_gap": (top2[:, 0] - top2[:, 1]).cpu().numpy().tolist(),
        "_line_hidden": np.stack(line_hidden).astype(np.float16),
    }
    validate_alignment(features, tok)
    return features


def line_steps(row: dict) -> dict[str, int]:
    """Step index of every checker line. The checker can split one step into sentences."""
    from bisect import bisect_right

    from .finding import line_id

    spans = _line_spans(row["draft"])
    if len(spans) != len(split_lines(row["draft"])):
        raise ValueError(f"Line spans differ from the checker for {row['id']}")
    return {line_id(i): bisect_right(row["step_starts"], start) - 1 for i, (start, _) in enumerate(spans)}


def first_flagged_step(flagged_line_ids: list[str], steps: dict[str, int]) -> int:
    """Step index of the earliest flagged line, or -1 when nothing is flagged."""
    flagged = [steps[lid] for lid in flagged_line_ids if lid in steps]
    return min(flagged) if flagged else -1


def processbench_scores(rows: list[dict], predicted: dict[str, int]) -> dict:
    """ProcessBench's metric: exact step on erroneous solutions, no flag on correct ones, and their F1."""
    wrong = [r for r in rows if r["label"] >= 0]
    right = [r for r in rows if r["label"] < 0]
    hit_wrong = sum(predicted[r["id"]] == r["label"] for r in wrong)
    hit_right = sum(predicted[r["id"]] == -1 for r in right)
    early = sum(0 <= predicted[r["id"]] < r["label"] for r in wrong)
    acc_wrong = hit_wrong / len(wrong) if wrong else None
    acc_right = hit_right / len(right) if right else None
    f1 = (2 * acc_wrong * acc_right / (acc_wrong + acc_right)
          if acc_wrong is not None and acc_right is not None and acc_wrong + acc_right > 0 else 0.0)
    return {"erroneous": {"k": hit_wrong, "n": len(wrong)}, "correct": {"k": hit_right, "n": len(right)},
            "early_on_erroneous": {"k": early, "n": len(wrong)}, "f1": f1}
