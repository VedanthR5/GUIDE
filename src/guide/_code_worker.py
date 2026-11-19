"""Trusted worker invoked only by the OS sandbox in code_execution."""
from __future__ import annotations

import ast
import json
import os
import resource
import sys
from collections.abc import Callable
from functools import partial


class _GuardAssertions(ast.NodeTransformer):
    """Keep each assertion in its original scope, including loops and helpers."""

    def visit_Assert(self, node: ast.Assert) -> ast.Expr:
        check = ast.Lambda(args=ast.arguments(posonlyargs=[], args=[], kwonlyargs=[], kw_defaults=[], defaults=[]),
                           body=node.test)
        guarded = ast.Expr(value=ast.Call(func=ast.Name(id="__guide_check__", ctx=ast.Load()),
                                         args=[check], keywords=[]))
        return ast.copy_location(guarded, node)


def main() -> None:
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    payload = json.load(sys.stdin)
    protocol = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
    with open(os.devnull, "r+b", buffering=0) as sink:
        os.dup2(sink.fileno(), 0)
        os.dup2(sink.fileno(), 1)
        os.dup2(sink.fileno(), 2)

    def emit(*event: str) -> None:
        protocol.write(json.dumps(event) + "\n")

    def run(case: str, action: Callable[[], None]) -> bool:
        emit("start", case)
        try:
            action()
        except AssertionError:
            emit("result", case, "assertion_failure", "AssertionError")
        except BaseException as exc:
            emit("result", case, "exception", type(exc).__name__[:120])
        else:
            emit("result", case, "pass", "")
            return True
        return False

    env = {"__name__": "__guide_submission__"}

    def execute(source: str, filename: str) -> None:
        exec(compile(source, filename, "exec", dont_inherit=True), env)

    emit("ready")
    if not run("setup", lambda: execute(payload["setup"], "<test setup>")):
        emit("done")
        return
    if not run("submission", lambda: execute(payload["source"], "<submission>")):
        emit("done")
        return

    if payload["dataset"] == "humaneval":
        index = 0

        def guarded_check(condition: Callable[[], bool]) -> None:
            nonlocal index
            index += 1

            def assert_true() -> None:
                if not condition():
                    raise AssertionError

            run(f"assert/{index}", assert_true)

        def run_suite() -> None:
            test = ast.parse(payload["tests"][0], "<HumanEval suite>")
            test = ast.fix_missing_locations(_GuardAssertions().visit(test))
            env["__guide_check__"] = guarded_check
            exec(compile(test, "<HumanEval suite>", "exec", dont_inherit=True), env)
            env["check"](env[payload["entry_point"]])

        run("suite", run_suite)
    else:
        for case, test in payload["tests"]:
            run(case, partial(execute, test, f"<{case}>"))
    emit("done")


if __name__ == "__main__":
    main()
