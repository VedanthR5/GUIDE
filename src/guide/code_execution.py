"""Run one Python submission in a deny-by-default macOS Seatbelt sandbox."""
from __future__ import annotations

import ctypes
import json
import math
import os
import select
import subprocess
import sys
import sysconfig
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from .code_data import CodeProblem

SANDBOX_VERSION = "macos-seatbelt-v1"
DEFAULT_TEST_TIMEOUT = 1.0
_MAX_PROBLEM_SECONDS = 60
_MAX_SOURCE_CHARS = 128 * 1024
_MAX_RESIDENT_BYTES = 512 * 1024**2
_SANDBOX = Path("/usr/bin/sandbox-exec")
_WORKER = Path(__file__).with_name("_code_worker.py")


class SandboxUnavailable(RuntimeError):
    """The execution environment failed before running any candidate code."""


@dataclass(frozen=True)
class TestOutcome:
    id: str
    status: str
    reason: str = ""


@dataclass(frozen=True)
class CodeOutcome:
    status: str
    tests: tuple[TestOutcome, ...]
    reason: str = ""

    @property
    def correct(self) -> bool:
        return self.status == "pass"


def _sandbox_command(directory: Path, worker: Path) -> list[str]:
    if sys.platform != "darwin" or not _SANDBOX.is_file():
        raise SandboxUnavailable("Code execution requires a verified macOS Seatbelt sandbox")
    base = Path(sys.base_prefix).resolve()
    stdlib = Path(sysconfig.get_path("stdlib")).resolve()
    python = Path(sys.executable).resolve()
    # Framework builds provide a launcher that starts another process. Enter
    # the actual interpreter directly so the profile never needs to allow forks.
    framework_python = base / "Resources/Python.app/Contents/MacOS/Python"
    if framework_python.is_file():
        python = framework_python

    def quote(path: Path | str) -> str:
        return json.dumps(os.fspath(path), ensure_ascii=False)

    readable_files = ["/", "/dev/null", directory, worker, python, base / "Python"]
    runtime_dirs = ["/System/Library", "/usr/lib", stdlib]
    literals = " ".join(f"(literal {quote(path)})" for path in readable_files)
    subpaths = " ".join(f"(subpath {quote(path)})" for path in runtime_dirs)
    profile = f"""
(version 1)
(deny default)
(allow process-exec (literal {quote(python)}))
(allow file-read* {literals} {subpaths})
(deny file-read* (subpath {quote(stdlib / "site-packages")}))
(allow file-write-data (literal "/dev/null"))
(allow sysctl-read)
"""
    return [str(_SANDBOX), "-p", profile, str(python), "-I", "-S", "-B", str(worker)]


class _ProcessUsage(ctypes.Structure):
    # Darwin's struct rusage_info_v0 in sys/resource.h.
    _fields_ = [
        ("uuid", ctypes.c_uint8 * 16),
        *[(field, ctypes.c_uint64) for field in (
            "user_time", "system_time", "package_idle_wakeups", "interrupt_wakeups",
            "pageins", "wired_size", "resident_size", "physical_footprint", "start_time", "exit_time",
        )],
    ]


def _events(process: subprocess.Popen, timeout_seconds: float, outcomes: dict[str, TestOutcome]) -> None:
    """Keep the deadline in the trusted parent, independently of Python under test."""
    fd = process.stdout.fileno()
    get_usage = ctypes.CDLL("/usr/lib/libSystem.B.dylib").proc_pid_rusage
    get_usage.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.POINTER(_ProcessUsage))
    get_usage.restype = ctypes.c_int
    usage = _ProcessUsage()
    pending = bytearray()
    ready = False
    active = []
    started = time.monotonic()
    global_deadline = started + _MAX_PROBLEM_SECONDS
    deadline = started + 5
    while True:
        now = time.monotonic()
        if ready and now >= global_deadline:
            case = active[-1] if active else "suite"
            outcomes[case] = TestOutcome(case, "timeout", "Problem wall-clock limit exceeded")
            return
        wait = max(0, min(deadline, global_deadline) - now)
        if b"\n" not in pending:
            if not select.select([fd], [], [], min(wait, 0.02))[0]:
                case = active[-1] if active else "suite"
                if ready and get_usage(process.pid, 0, ctypes.byref(usage)) == 0:
                    if usage.resident_size > _MAX_RESIDENT_BYTES:
                        outcomes[case] = TestOutcome(case, "memory_limit", "Resident memory limit exceeded")
                        return
                if time.monotonic() < min(deadline, global_deadline):
                    continue
                if not ready:
                    raise SandboxUnavailable("Sandboxed Python failed to start before its deadline")
                outcomes[case] = TestOutcome(case, "timeout", "Wall-clock limit exceeded")
                return
            data = os.read(fd, 4096)
            if not data:
                if not ready:
                    raise SandboxUnavailable("Sandboxed Python exited before reporting readiness")
                case = active[-1] if active else "suite"
                outcomes[case] = TestOutcome(case, "exception", "Worker exited before reporting an outcome")
                return
            pending.extend(data)
            if len(pending) > 8192:
                raise RuntimeError("Invalid sandbox response")
            continue
        line, _, rest = pending.partition(b"\n")
        pending = bytearray(rest)
        event, *fields = json.loads(line)
        if event == "ready" and not ready:
            ready = True
        elif event == "start" and ready:
            active.append(fields[0])
        elif event == "result" and active and fields[0] == active[-1]:
            outcomes[active.pop()] = TestOutcome(*fields)
        elif event == "done" and ready and not active:
            return
        else:
            raise RuntimeError("Invalid sandbox response")
        deadline = time.monotonic() + timeout_seconds


def evaluate_code(problem: CodeProblem, source: str, *, timeout_seconds: float = DEFAULT_TEST_TIMEOUT) -> CodeOutcome:
    """Execute one problem, recording distinct tests and the first failure in execution order."""
    if not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= _MAX_PROBLEM_SECONDS:
        raise ValueError("The per-test wall-clock limit must be positive and at most 60 seconds")
    if len(source) > _MAX_SOURCE_CHARS:
        raise ValueError("Extracted source exceeds the execution input limit")
    if problem.dataset not in ("humaneval", "mbpp") or not problem.tests:
        raise ValueError("Unsupported or empty code test suite")
    tests = list(enumerate(problem.tests, 1))
    cases = [(f"test/{number}", test) for number, test in tests]
    payload = {
        "dataset": problem.dataset, "entry_point": problem.entry_point, "source": source,
        "setup": problem.setup, "tests": problem.tests if problem.dataset == "humaneval" else cases,
    }

    outcomes: dict[str, TestOutcome] = {}
    with tempfile.TemporaryDirectory(prefix="guide-code-") as temporary:
        directory = Path(temporary).resolve()
        worker = directory / "worker.py"
        worker.write_bytes(_WORKER.read_bytes())
        command = _sandbox_command(directory, worker)
        with tempfile.TemporaryFile(dir=directory) as inputs:
            inputs.write(json.dumps(payload).encode())
            inputs.seek(0)
            with subprocess.Popen(command, cwd=directory, env={"PATH": "", "LC_ALL": "C"},
                                  stdin=inputs, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
                try:
                    _events(process, timeout_seconds, outcomes)
                finally:
                    if process.poll() is None:
                        process.kill()

    first_failure = next((result for result in outcomes.values() if result.status != "pass"), None)
    if problem.dataset == "humaneval":
        results = tuple(result for case, result in outcomes.items() if case.startswith("assert/"))
    else:
        results = tuple(outcomes.get(case, TestOutcome(case, "not_run", "Worker stopped before this test"))
                        for case, _ in cases)
    if first_failure:
        return CodeOutcome(first_failure.status, results, f"{first_failure.id}: {first_failure.reason}")
    if not results:
        return CodeOutcome("exception", (), "Suite executed no assertions")
    if any(result.status != "pass" for result in results):
        return CodeOutcome("exception", results, "Worker did not report every expected test outcome")
    return CodeOutcome("pass", results)
