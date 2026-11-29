"""Select complete Python statements at an exact-or-lower token budget."""
from __future__ import annotations

import ast
import io
import re
import tokenize
from math import fsum

import numpy as np

from .code_data import FUNCTIONS, CodeProblem
from .code_prompt import extract_completion

# Compound statements expose their suites but keep headers and decorators visible.
_COMPOUND = (ast.AsyncFor, ast.AsyncWith, ast.ClassDef, ast.For, ast.If, ast.Match,
             ast.Try, getattr(ast, "TryStar", ast.Try), ast.While, ast.With, *FUNCTIONS)


def _line_offsets(text):
    return [0, *(match.end() for match in re.finditer("\n", text))]


def _ast_spans(source):
    lines = source.split("\n")
    offsets = _line_offsets(source)

    def position(line, byte_column):
        column = len(lines[line - 1].encode("utf-8")[:byte_column].decode("utf-8"))
        return offsets[line - 1] + column

    def visit(node, in_function=False):
        if in_function and isinstance(node, ast.stmt) and not isinstance(node, _COMPOUND):
            yield position(node.lineno, node.col_offset), position(node.end_lineno, node.end_col_offset)
            return
        for child in ast.iter_child_nodes(node):
            yield from visit(child, in_function or isinstance(node, FUNCTIONS))

    return sorted(visit(ast.parse(source)))


def _fallback_spans(draft):
    """Use only complete logical lines recognized before a tokenizer error."""
    offsets = _line_offsets(draft)
    start = end = None
    header = False
    ignored = {tokenize.INDENT, tokenize.DEDENT, tokenize.NL, tokenize.COMMENT, tokenize.ENDMARKER}
    headers = {"if", "elif", "else", "for", "while", "with", "try", "except", "finally",
               "def", "class", "async", "match", "case", "@"}
    try:
        for token in tokenize.generate_tokens(io.StringIO(draft).readline):
            if token.type == tokenize.NEWLINE:
                if start is not None and not header:
                    yield start, end
                start = None
            elif token.type == tokenize.ERRORTOKEN:
                return
            elif token.type not in ignored:
                if start is None:
                    start = offsets[token.start[0] - 1] + token.start[1]
                    header = token.string in headers
                end = offsets[token.end[0] - 1] + token.end[1]
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return


def statement_units(problem: CodeProblem, draft: str, token_spans):
    """Map nonoverlapping statement spans to editable tokens and name the parse route."""
    extracted = extract_completion(problem, draft)
    if extracted.source is None:
        if not draft.strip():
            return [], "empty"
        spans, route = list(_fallback_spans(draft)), "fallback"
    else:
        source = extracted.source
        prefix = len(problem.prefix) if extracted.shape.endswith("body") else 0
        code = source[prefix:]
        normalized = draft.replace("\r\n", "\n").replace("\r", "\n")
        start = normalized.find(code)
        if start < 0:
            raise ValueError(f"Cannot locate extracted code in draft {problem.id}")
        original = [0, *(match.end() for match in re.finditer(r"\r\n|[\s\S]", draft))]
        spans = [(original[start + a - prefix], original[start + b - prefix])
                 for a, b in _ast_spans(source) if a >= prefix]
        route = "ast"
    indentation = [(m.start(), m.end()) for m in re.finditer(r"(?m)^[ \t]+", draft)]
    units = []
    for start, end in spans:
        unit = tuple(i for i, (a, b) in enumerate(token_spans)
                     if start <= a < b <= end
                     and all(b <= left or a >= right for left, right in indentation))
        if unit:
            units.append(unit)
    if len({i for unit in units for i in unit}) != sum(map(len, units)):
        raise ValueError(f"Statement units overlap for {problem.id}")
    return units, route


def select_statements(units, scores, target):
    """Maximize covered count, then summed mean entropy, then source order."""
    choices = {0: (0.0, ())}
    for index, unit in enumerate(units):
        weight = fsum(float(scores[i]) for i in unit) / len(unit)
        for count, (value, selected) in sorted(choices.items(), reverse=True):
            new_count = count + len(unit)
            if new_count > target:
                continue
            candidate = (value + weight, (*selected, index))
            old = choices.get(new_count)
            if old is None or candidate[0] > old[0] or (candidate[0] == old[0] and candidate[1] < old[1]):
                choices[new_count] = candidate

    mask = np.zeros(len(scores), dtype=bool)
    for index in choices[max(choices)][1]:
        mask[list(units[index])] = True
    return mask
