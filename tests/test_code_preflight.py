from dataclasses import dataclass

import pytest

from guide import code_pairs
from guide.code_data import CodeProblem
from guide.code_draft import retain_code_generation


class CharacterTokenizer:
    eos_token_id = 0

    def encode(self, text, **kwargs):
        return [ord(c) for c in text]

    def decode(self, ids, **kwargs):
        return "".join(chr(i) for i in ids if i != self.eos_token_id)


def test_code_retention_removes_heading_before_entropy_readback():
    tokenizer = CharacterTokenizer()
    body = "    return x + 1"
    generated = tokenizer.encode(body + "\n# Test the function\nassert f(2) == 3") + [0]
    ids, text, spans, reason = retain_code_generation(tokenizer, generated, len(generated), "def f(x):\n")
    assert ids == tokenizer.encode(body)
    assert text == body
    assert spans == [(i, i + 1) for i in range(len(text))]
    assert reason == "code_stop"


def test_paired_grading_preserves_parse_failures_in_denominators(monkeypatch):
    @dataclass
    class Outcome:
        correct: bool

    monkeypatch.setattr(code_pairs, "evaluate_code", lambda _p, source: Outcome("return x + 1" in source))
    problems = [CodeProblem(ident, "mbpp", "f", "def f(x):\n", "", ()) for ident in ("p", "q")]
    good, invalid = "    return x + 1", "plain text that cannot be parsed"
    result = code_pairs.evaluate_code_pairs(problems, {"p": invalid, "q": good}, {"p": good, "q": invalid})
    assert (result["fixes"], result["breaks"]) == (1, 1)
    assert result["metrics"]["n"] == 2
    assert result["per_problem"][0]["draft"]["status"] == "extraction_failed"
    with pytest.raises(ValueError, match="same nonempty cohort"):
        code_pairs.evaluate_code_pairs(problems, {"p": good}, {"p": good, "q": invalid})
