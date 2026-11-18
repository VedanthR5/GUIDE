import numpy as np
import pytest

from guide.draft import _token_spans, kept_generation, validate_alignment


class Tokenizer:
    eos_token_id = 0
    pieces = {1: "3 hours.", 2: "\nFollow-up Question", 3: "after the marker", 4: " hours.\nQuestion:", 5: "3", 6: " hours.", 7: "Question:"}

    def decode(self, ids, **kwargs):
        return "".join(self.pieces[i] for i in ids)

    def encode(self, text, **kwargs):
        return [6] if text == " hours." else []


def test_only_kept_tokens_are_teacher_forced():
    tok = Tokenizer()
    assert kept_generation(tok, [1, 2, 3], 9) == ([1], "3 hours.", [(0, 8)], "stop_string")
    assert kept_generation(tok, [5, 4], 2) == ([5, 6], "3 hours.", [(0, 1), (1, 8)], "stop_string")
    assert kept_generation(tok, [2], 1) == ([], "", [], "stop_string")
    assert kept_generation(tok, [7], 256, "prompt\n") == ([], "", [], "stop_string")
    assert kept_generation(tok, [0], 1) == ([], "", [], "eos")
    assert kept_generation(tok, [1], 1)[-1] == "max_tokens"


def test_byte_fragments_share_the_unicode_character():
    class ByteTokenizer:
        def decode(self, ids, **kwargs):
            return bytes(ids).decode(errors="replace")

    text, spans = _token_spans(ByteTokenizer(), list("3€".encode()))
    assert text == "3€"
    assert spans == [(0, 1), (1, 2), (1, 2), (1, 2)]


def test_reject_features_for_trimmed_tokens_or_lines():
    row = dict(draft="3", token_ids=[5], token_spans=[(0, 1)], entropy_norm=[0.3], logprob=[-1],
               top2_gap=[0.5], line_spans=[(0, 1)], _line_hidden=np.ones((1, 2)))
    validate_alignment(row, Tokenizer())
    for key in ("entropy_norm", "logprob", "top2_gap", "token_spans", "_line_hidden"):
        with pytest.raises(ValueError):
            validate_alignment({**row, key: []}, Tokenizer())
