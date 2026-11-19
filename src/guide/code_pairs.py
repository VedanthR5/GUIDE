"""Grade draft and edited code on identical problems with the frozen base harness."""
from __future__ import annotations

from dataclasses import asdict

import numpy as np

from .code_execution import evaluate_code
from .code_prompt import extract_completion
from .evaluate import check_eq1, fix_break, mcnemar_exact


def evaluate_code_pairs(problems, drafts, edits):
    ids = {problem.id for problem in problems}
    if not ids or len(ids) != len(problems) or drafts.keys() != ids or edits.keys() != ids:
        raise ValueError("Paired code grading requires the same nonempty cohort exactly once per arm")

    def grade(problem, text):
        extracted = extract_completion(problem, text)
        if extracted.source is None:
            return {"shape": extracted.shape, "correct": False, "status": "extraction_failed"}
        result = evaluate_code(problem, extracted.source)
        return {"shape": extracted.shape, "correct": result.correct, **asdict(result)}

    rows = [{"id": problem.id, "draft": grade(problem, drafts[problem.id]),
             "edit": grade(problem, edits[problem.id])} for problem in problems]
    draft_pass, edited_pass = (np.array([row[key]["correct"] for row in rows], dtype=int) for key in ("draft", "edit"))
    b = fix_break(draft_pass, edited_pass)
    if not check_eq1(b):
        raise ValueError("Paired code outcomes violate the fix/break identity")
    return {"metrics": {key: value if np.isfinite(value) else None for key, value in b.as_dict().items()},
            "fixes": int(((draft_pass == 0) & (edited_pass == 1)).sum()),
            "breaks": int(((draft_pass == 1) & (edited_pass == 0)).sum()),
            "mcnemar": mcnemar_exact(draft_pass, edited_pass),
            "per_problem": rows}
