"""Candidate Phi-2 code prompt and deterministic completion extraction."""
from __future__ import annotations

import ast
import io
import re
import tokenize
from dataclasses import dataclass

from .code_data import FUNCTIONS, CodeProblem

PROMPT_VERSION = "python-continuation-v1"
EXTRACTION_VERSION = "python-continuation-extract-v2"
CODE_STOP_MARKERS = ("# Test the function", "# Write a function",
                     "Question:", "Exercise:", "Follow-up:", "Instruct:", "<|endoftext|>")
_STOP = re.compile(r"(?m)^(" + "|".join(map(re.escape, CODE_STOP_MARKERS)) + r")")
_FENCE = re.compile(r"^```(?:python|py)?[ \t]*\n(.*?)(?:^\s*```[ \t]*$|\Z)", re.M | re.S | re.I)
MAX_COMPLETION_CHARS = 32_768


@dataclass(frozen=True)
class Extraction:
    source: str | None
    shape: str


def code_prompt(problem: CodeProblem) -> str:
    """A Python comment/signature for MBPP or the original HumanEval prompt."""
    return problem.prefix


def trim_code_stop(text: str) -> tuple[str, str | None]:
    """Stop at the first explicit new-task marker at the start of a line."""
    matches = list(_STOP.finditer(text))
    if not matches:
        return text, None

    string_lines = set()
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.STRING and token.start[0] < token.end[0]:
                string_lines.update(range(token.start[0] + 1, token.end[0] + 1))
    except (tokenize.TokenError, IndentationError):
        # A capped or fenced continuation can have an incomplete tail.
        pass
    for match in matches:
        start = match.start()
        line = text.count("\n", 0, start) + 1
        if line not in string_lines:
            return text[: start - int(start > 0 and text[start - 1] == "\n")], match[0]
    return text, None


def _contains_entry(source: str, entry_point: str) -> bool | None:
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None
    return any(isinstance(node, FUNCTIONS) and node.name == entry_point for node in tree.body)


def extract_completion(problem: CodeProblem, completion: str) -> Extraction:
    """Accept a complete named function module or an indented prompt continuation."""
    if len(completion) > MAX_COMPLETION_CHARS:
        return Extraction(None, "too_long")
    text, _ = trim_code_stop(completion.replace("\r\n", "\n").replace("\r", "\n"))
    if not text.strip():
        return Extraction(None, "empty")

    fenced = _FENCE.search(text)
    code = (fenced[1] if fenced else text).lstrip("\n")
    shape_prefix = "fenced_" if fenced else ""
    has_entry = _contains_entry(code, problem.entry_point)
    if has_entry:
        return Extraction(code, f"{shape_prefix}module")
    if code[:1] in (" ", "\t"):
        combined = problem.prefix + code
        if _contains_entry(combined, problem.entry_point):
            return Extraction(combined, f"{shape_prefix}body")
    return Extraction(None, "missing_entry_point" if has_entry is False else "syntax_error")
