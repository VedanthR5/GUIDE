"""Arithmetic checker with dependency tracking and Python repair.

Proposal §4 "Arithmetic checker":
- split a draft into lines (one line = one solution step),
- recompute every equation and flag lines whose stated result is wrong,
- mark later numbers as *dependent* only if they reuse a wrong value or are
  the result of an equation that uses one (numbers copied from the question
  are never marked),
- optionally repair the draft in Python (no LLaDA).

Known limits (by design, see docs/protocol.md):
- Only catches arithmetic slips. An equation can be arithmetically right but
  the wrong reasoning step; such lines are NOT labeled correct by this module.
- Dependence written only in words ("half of that") is not traced.
"""
from __future__ import annotations

import ast
import operator
import re
from dataclasses import dataclass, field
from fractions import Fraction

from .answers import normalize_number

# An equation: an arithmetic expression, '=', then a number.
_EXPR_CHARS = r"[\d\.\,\$\s\+\-\*/×x÷\(\)%]"
_EQ_RE = re.compile(
    r"(?P<lhs>(?:\(?\s*\$?\d[\d,]*(?:\.\d+)?\s*%?\s*\)?\s*[\+\-\*/×x÷]\s*)+\(?\s*\$?\d[\d,]*(?:\.\d+)?\s*%?\s*\)?)"
    r"\s*=\s*(?P<rhs>-?\$?\d[\d,]*(?:\.\d+)?)"
)
_NUM_RE = re.compile(r"-?\$?\d[\d,]*(?:\.\d+)?")
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def split_lines(draft: str) -> list[str]:
    """One line per solution step: split on newlines, then on sentence ends."""
    lines: list[str] = []
    for raw in draft.split("\n"):
        raw = raw.strip()
        if not raw:
            continue
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z])", raw)
        lines.extend(p.strip() for p in parts if p.strip())
    return lines


def _safe_eval(expr: str) -> Fraction | None:
    e = expr.strip().replace("×", "*").replace("÷", "/").replace("$", "").replace(",", "")
    e = re.sub(r"(?<=\d)\s*x\s*(?=[\d(])", "*", e)
    e = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", e)
    try:
        tree = ast.parse(e, mode="eval")
    except SyntaxError:
        return None

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return Fraction(str(node.value))
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Div) and right == 0:
                raise ZeroDivisionError
            return _OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -ev(node.operand)
        raise ValueError("unsupported")

    try:
        return Fraction(ev(tree))
    except (ValueError, ZeroDivisionError, TypeError):
        return None


@dataclass
class Equation:
    text: str
    lhs: str
    stated: Fraction
    computed: Fraction | None
    operands: list[Fraction]

    @property
    def ok(self) -> bool | None:
        if self.computed is None:
            return None  # could not parse; never counts as evidence
        return abs(float(self.computed - self.stated)) <= 1e-6 * max(1.0, abs(float(self.stated)))


@dataclass
class LineReport:
    index: int
    text: str
    equations: list[Equation] = field(default_factory=list)
    status: str = "no_equation"  # wrong | ok | dependent | no_equation | unparsed
    dependent_values: list[Fraction] = field(default_factory=list)


@dataclass
class CheckReport:
    lines: list[LineReport]
    first_wrong_line: int | None
    tainted: dict[Fraction, Fraction | None]  # wrong value -> corrected value (if known)

    @property
    def flagged_lines(self) -> list[int]:
        return [l.index for l in self.lines if l.status == "wrong"]

    @property
    def dependent_lines(self) -> list[int]:
        return [l.index for l in self.lines if l.status == "dependent"]


def parse_equations(line: str) -> list[Equation]:
    eqs = []
    for m in _EQ_RE.finditer(line):
        stated = normalize_number(m.group("rhs"))
        if stated is None:
            continue
        operands = [v for v in (normalize_number(x) for x in _NUM_RE.findall(m.group("lhs"))) if v is not None]
        eqs.append(Equation(m.group(0).strip(), m.group("lhs").strip(), stated, _safe_eval(m.group("lhs")), operands))
    return eqs


def check(draft: str, question: str = "") -> CheckReport:
    """Flag wrong equations and trace values that depend on them."""
    question_values = set(v for v in (normalize_number(x) for x in _NUM_RE.findall(question)) if v is not None)
    reports: list[LineReport] = []
    tainted: dict[Fraction, Fraction | None] = {}
    first_wrong = None

    for i, text in enumerate(split_lines(draft)):
        rep = LineReport(i, text, parse_equations(text))
        if rep.equations:
            uses_taint = False
            for eq in rep.equations:
                if any(o in tainted for o in eq.operands):
                    uses_taint = True
                    # result built on a wrong value is wrong too, even if this step's arithmetic is fine
                    tainted.setdefault(eq.stated, None)
                    rep.dependent_values.append(eq.stated)
            wrong_here = [eq for eq in rep.equations if eq.ok is False]
            if wrong_here:
                rep.status = "wrong"
                for eq in wrong_here:
                    tainted[eq.stated] = eq.computed
                if first_wrong is None:
                    first_wrong = i
            elif uses_taint:
                rep.status = "dependent"
            elif all(eq.ok is None for eq in rep.equations):
                rep.status = "unparsed"
            else:
                rep.status = "ok"
        else:
            # restated tainted values (e.g. "The answer is 44"), unless ambiguous with the question
            vals = [v for v in (normalize_number(x) for x in _NUM_RE.findall(text)) if v is not None]
            restated = [v for v in vals if v in tainted and v not in question_values]
            if restated:
                rep.status = "dependent"
                rep.dependent_values.extend(restated)
        reports.append(rep)
    return CheckReport(reports, first_wrong, tainted)


def _fmt(v: Fraction) -> str:
    return str(v.numerator) if v.denominator == 1 else f"{float(v):g}"


def python_repair(draft: str, question: str = "") -> str:
    """Fix wrong results and recompute their dependents, with no LLaDA.

    Walks equations in order with a value map old->new. Each equation's operands
    are rewritten through the map and recomputed; if the result changes, the
    stated value is mapped to the new one. Plain-text restatements are rewritten
    too (except numbers that also appear in the question).
    """
    question_values = set(v for v in (normalize_number(x) for x in _NUM_RE.findall(question)) if v is not None)
    mapping: dict[Fraction, Fraction] = {}
    out_lines = []
    for text in split_lines(draft):
        new_text = text
        eqs = parse_equations(text)
        for eq in eqs:
            new_ops_expr = eq.lhs
            for o in eq.operands:
                if o in mapping:
                    new_ops_expr = re.sub(rf"(?<![\d.]){re.escape(_fmt(o))}(?!\d|\.\d)", _fmt(mapping[o]), new_ops_expr, count=1)
            value = _safe_eval(new_ops_expr)
            if value is None:
                continue
            if value != eq.stated:
                mapping[eq.stated] = value
            new_eq = f"{new_ops_expr.strip()} = {_fmt(value)}"
            new_text = new_text.replace(eq.text, new_eq, 1)
        if not eqs:
            for old, new in mapping.items():
                if old in question_values:
                    continue
                new_text = re.sub(rf"(?<![\d.]){re.escape(_fmt(old))}(?!\d|\.\d)", _fmt(new), new_text)
        out_lines.append(new_text)
    return "\n".join(out_lines)
