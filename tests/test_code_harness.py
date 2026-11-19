import sys

import pytest

from guide.code_data import humaneval_problem, mbpp_problem
from guide.code_execution import evaluate_code
from guide.code_prompt import code_prompt, extract_completion, trim_code_stop


@pytest.fixture
def mbpp():
    return mbpp_problem({
        "task_id": 901,
        "text": "Write a function to double an integer.",
        "code": "def double(x):\n    return x * 2\n",
        "test_setup_code": "",
        "test_list": ["assert double(2) == 4", "assert double(-1) == -2", "assert double(0) == 0"],
        "challenge_test_list": [],
    })


@pytest.fixture
def humaneval():
    return humaneval_problem({
        "task_id": "HumanEval/fixture",
        "entry_point": "double",
        "prompt": 'def double(x):\n    """Double a number."""\n',
        "canonical_solution": "    return 2 * x\n",
        "test": "def check(candidate):\n    for i in (1, 2):\n        assert candidate(i) == 2 * i\n",
    })


def test_mbpp_test_names_select_the_entry_point(mbpp):
    assert mbpp.id == "Mbpp/901"
    assert mbpp.entry_point == "double"
    assert code_prompt(mbpp) == "# Write a function to double an integer.\ndef double(x):\n"
    assert "assert" not in code_prompt(mbpp)


def test_mbpp_separate_challenge_tests():
    problem = mbpp_problem({
        "task_id": 902,
        "text": "Increment x",
        "code": "def helper(x):\n    return x + 1\ndef target(x):\n    return helper(x)\n",
        "test_setup_code": "from itertools import repeat",
        "test_list": ["assert target(2) == 3"],
        "challenge_test_list": ["assert target(10**12) == 10**12 + 1"],
    })
    assert problem.entry_point == "target"
    assert problem.tests == ("assert target(2) == 3",)
    assert problem.challenge_tests == ("assert target(10**12) == 10**12 + 1",)
    assert problem.setup == "from itertools import repeat"


def test_humaneval_prompt_reuses_the_upstream_prefix(humaneval):
    assert code_prompt(humaneval) == humaneval.prefix
    assert humaneval.canonical == humaneval.prefix + "    return 2 * x\n"


@pytest.mark.parametrize("output,shape", [
    ("    return x * 2\n", "body"),
    ("def double(x):\n    return x * 2\n", "module"),
    ("Here is the function:\n```python\ndef double(x):\n    return x * 2\n```\nDone.", "fenced_module"),
    ("```\n    return x * 2\n```", "fenced_body"),
    ("    return x * 2\n\nQuestion: Another task\n    unrelated", "body"),
    ("def other(x):\n    return 3\n", "missing_entry_point"),
    ("    return (x *\n", "syntax_error"),
    ("", "empty"),
])
def test_extraction_distinguishes_shapes(mbpp, output, shape):
    result = extract_completion(mbpp, output)
    assert result.shape == shape
    assert (result.source is not None) == (shape in {"body", "module", "fenced_body", "fenced_module"})


@pytest.mark.parametrize("tail", [
    "\n\n\ndef double_2(x):\n    \"\"\"\n    Same task again, cut off mid-docst",  # Phi-2 repeats the task to the cap
    "\n\nA:\n\nYou can multiply by two.\ndef double(x):\n    return x * 2\n",   # forum-style answer
    "\n\nprint(double(3))\n",
    "\n\n# Test the function\nassert double(1) == 2\n",
])
def test_body_stops_at_first_top_level_line(mbpp, tail):
    body = "    return x * 2"
    kept, marker = trim_code_stop(body + tail)
    assert kept.rstrip("\n") == body and marker is not None
    assert trim_code_stop(kept) == (kept, None)
    assert extract_completion(mbpp, body + tail).shape == "body"


def test_body_stop_ignores_column_zero_lines_inside_strings():
    text = '    s = """\nline at column zero\n"""\n    return s\n\ndef extra():\n    pass\n'
    kept, marker = trim_code_stop(text)
    assert kept == text.split("\ndef extra")[0] and marker == "top-level line"


def test_module_continuations_keep_later_top_level_code():
    text = "def helper(x):\n    return x\n\ndef double(x):\n    return helper(x) * 2\n"
    assert trim_code_stop(text) == (text, None)


def test_early_stopping_preserves_indented_strings():
    text = '    return """\n    Question: part of this string\n    """\n\nQuestion: another task'
    kept, marker = trim_code_stop(text)
    assert kept == text.split("\nQuestion:")[0]
    assert marker == "Question:"


@pytest.mark.skipif(sys.platform != "darwin", reason="Requires the macOS Seatbelt sandbox")
@pytest.mark.parametrize("body,expected,tests", [
    ("    return 2 * x", "pass", ("pass", "pass", "pass")),
    ("    return 0", "assertion_failure", ("assertion_failure", "assertion_failure", "pass")),
    ("    raise ValueError('fixture')", "exception", ("exception", "exception", "exception")),
    ("    if x > 0:\n        while True:\n            pass\n    return x * 2", "timeout", ("timeout", "not_run", "not_run")),
])
def test_each_mbpp_case_gets_an_outcome(mbpp, body, expected, tests):
    outcome = evaluate_code(mbpp, mbpp.prefix + body, timeout_seconds=0.2)
    assert outcome.status == expected
    assert tuple(test.status for test in outcome.tests) == tests


@pytest.mark.skipif(sys.platform != "darwin", reason="Requires the macOS Seatbelt sandbox")
def test_humaneval_assertions_get_separate_outcomes(humaneval):
    outcome = evaluate_code(humaneval, humaneval.prefix + "    return 2", timeout_seconds=0.2)
    assert outcome.status == "assertion_failure"
    assert tuple(test.status for test in outcome.tests) == ("pass", "assertion_failure")


@pytest.mark.skipif(sys.platform != "darwin", reason="Requires the macOS Seatbelt sandbox")
def test_sandbox_denies_host_io_and_subprocesses(mbpp, tmp_path, monkeypatch):
    from dataclasses import replace

    monkeypatch.setenv("GUIDE_TEST_SECRET", "host-only fixture")
    sentinel = tmp_path / "outside.txt"
    sentinel.write_text("sandbox test fixture")
    problem = replace(mbpp, entry_point="check_isolation", tests=("assert check_isolation()",))
    source = f"""
import os
import socket
import subprocess
import sys

def check_isolation():
    def bind():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))

    checks = (
        lambda: open({str(sentinel)!r}).close(),
        lambda: open("inside.txt", "w").close(),
        bind,
        lambda: subprocess.run(["/usr/bin/true"], check=True),
    )
    denied = 0
    for check in checks:
        try:
            check()
        except PermissionError:
            denied += 1
    return denied == len(checks) and not os.environ.get("GUIDE_TEST_SECRET") and sys.stdin.read() == ""
"""
    outcome = evaluate_code(problem, source)
    assert outcome.status == "pass", outcome
    assert sentinel.read_text() == "sandbox test fixture"


def test_unsupported_platform_fails_closed(mbpp, monkeypatch):
    from guide import code_execution

    monkeypatch.setattr(code_execution.sys, "platform", "linux")
    with pytest.raises(code_execution.SandboxUnavailable):
        evaluate_code(mbpp, mbpp.canonical)


@pytest.mark.skipif(sys.platform != "darwin", reason="Requires the macOS Seatbelt sandbox")
def test_parent_stops_worker_at_resident_memory_limit(mbpp, monkeypatch):
    from guide import code_execution

    monkeypatch.setattr(code_execution, "_MAX_RESIDENT_BYTES", 1)
    source = mbpp.prefix + "    import time\n    time.sleep(0.2)\n    return x * 2"
    outcome = evaluate_code(mbpp, source)
    assert outcome.status == "memory_limit"


@pytest.mark.skipif(sys.platform != "darwin", reason="Requires the macOS Seatbelt sandbox")
def test_missing_expected_result_fails_closed(mbpp, tmp_path, monkeypatch):
    from guide import code_execution

    worker = tmp_path / "worker.py"
    worker.write_text('print(\'["ready"]\')\nprint(\'["done"]\')\n')
    monkeypatch.setattr(code_execution, "_WORKER", worker)
    outcome = evaluate_code(mbpp, mbpp.canonical)
    assert not outcome.correct
    assert [test.status for test in outcome.tests] == ["not_run"] * 3


@pytest.mark.parametrize("marker", ["# Test the function with some examples", "# Write a function to find a new number"])
def test_mbpp_pilot_boundary_keeps_the_function_before_examples(mbpp, marker):
    text = f"    return x * 2\n\n{marker}\nprint(double(2))\n```"
    extracted = extract_completion(mbpp, text)
    assert extracted.shape == "body"
    assert "print(double(2))" not in extracted.source


def test_markers_inside_multiline_python_strings_are_kept(mbpp):
    completion = '    return """\n# Test the function with a comment-looking string\n"""'
    assert extract_completion(mbpp, completion).source == mbpp.prefix + completion


class _CharTokenizer:
    """One token per character, enough to test token-boundary cuts."""

    def decode(self, ids, **_):
        return "".join(map(chr, ids))


def _cached(text):
    return {"id": "fixture", "draft": text, "token_ids": [ord(c) for c in text],
            "token_spans": [[i, i + 1] for i in range(len(text))], "line_spans": [],
            "entropy_norm": [0.5] * len(text), "logprob": [-1.0] * len(text), "top2_gap": [0.1] * len(text)}


def test_cut_cached_draft_keeps_the_body_and_its_features():
    from guide.code_draft import cut_cached_draft

    body = "    return x * 2"
    row = cut_cached_draft(_cached(body + "\n\n\ndef double_2(x):\n    \"\"\"\n    cut off"), _CharTokenizer())
    assert row["draft"].rstrip("\n") == body and trim_code_stop(row["draft"]) == (row["draft"], None)
    assert len(row["token_ids"]) == len(row["entropy_norm"]) == len(row["token_spans"]) == len(row["draft"])
    assert row["stop_reason"] == "code_stop" and row["cut_from_tokens"] > len(row["token_ids"])
    unchanged = cut_cached_draft(_cached(body + "\n"), _CharTokenizer())
    assert unchanged["draft"] == body + "\n" and unchanged["cut_from_tokens"] == len(unchanged["token_ids"])
