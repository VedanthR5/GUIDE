"""Run the pinned EvalPlus evaluator on controlled fixtures in an offline Modal sandbox."""
import json
import tempfile
import time
from pathlib import Path

import modal

from guide.code_data import CodeProblem
from guide.code_evalplus import EVALPLUS_PACKAGE_VERSION, write_evalplus_bundle

FUNCTION = "def increment(x):\n"
BODY = "    return x + 1\n"
SAMPLES = [FUNCTION + BODY, FUNCTION + "    return 1\n", FUNCTION + "    return 0\n"]
NETWORK_CHECK = """
import socket
try:
    with socket.create_connection(("1.1.1.1", 443), timeout=2):
        raise AssertionError("Outbound connection unexpectedly succeeded")
except OSError as exc:
    print(type(exc).__name__)
"""


def execute(sandbox, *args):
    process = sandbox.exec(*args, timeout=70)
    out, err = process.stdout.read(), process.stderr.read()
    code = process.wait()
    if code != 0:
        raise RuntimeError(f"{args[0]} exited {code}\n{out}\n{err}")
    return out


def main():
    with tempfile.TemporaryDirectory(prefix="guide-evalplus-fixture-") as temp:
        tmp = Path(temp)
        expected = {}
        suffix = "90001"
        for benchmark, prefix in (("humaneval", "HumanEval"), ("mbpp", "Mbpp")):
            task_id = f"{prefix}/{suffix}"
            problem = CodeProblem(task_id, benchmark, "increment", FUNCTION, FUNCTION + BODY, ())
            task = {"task_id": task_id, "entry_point": "increment", "prompt": FUNCTION, "contract": "",
                    "canonical_solution": BODY, "base_input": [[0]], "plus_input": [[2]], "atol": 0}
            folder = tmp / benchmark
            metadata = write_evalplus_bundle(folder, [problem], {task_id: task}, {task_id: SAMPLES[0]})
            with (folder / "samples.jsonl").open("a", encoding="utf-8") as data:
                for solution in SAMPLES[1:]:
                    data.write(json.dumps({"task_id": task_id, "solution": solution}) + "\n")
            expected[benchmark] = (task_id, metadata)
        image = (
            modal.Image.debian_slim(python_version="3.11")
            .pip_install(f"evalplus=={EVALPLUS_PACKAGE_VERSION}", "datasets==3.1.0", "transformers==4.46.3", "numpy==2.0.2")
            .add_local_dir(tmp, "/fixtures", copy=True)
        )
        app = modal.App("guide-t3a-evalplus-fixtures")
        started = time.monotonic()
        with app.run():
            sandbox = modal.Sandbox.create(
                app=app, image=image, runtime="gvisor", block_network=True, timeout=180,
                cpu=(0.5, 1.0), memory=(512, 1536), env={
                    "HUMANEVAL_OVERRIDE_PATH": "/fixtures/humaneval/cases.jsonl",
                    "MBPP_OVERRIDE_PATH": "/fixtures/mbpp/cases.jsonl",
                    "HF_HUB_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1",
                },
            )
            try:
                proof = execute(sandbox, "python", "-c", NETWORK_CHECK).strip()
                print(f"Outbound network fixture: {proof}", flush=True)
                suites = {}
                for benchmark, (task_id, metadata) in expected.items():
                    path = f"/fixtures/{benchmark}/samples"
                    out = execute(sandbox, "python", "-m", "evalplus.evaluate", "--dataset", benchmark,
                                  "--samples", f"{path}.jsonl", "--parallel", "1", "--test-details")
                    print(out[-1200:], flush=True)
                    result = json.loads(execute(sandbox, "cat", f"{path}_eval_results.json"))
                    statuses = [{key: row[key] for key in
                                 ("base_status", "plus_status", "base_fail_tests", "plus_fail_tests")}
                                for row in result["eval"][task_id]]
                    assert [(row["base_status"], row["plus_status"]) for row in statuses] == [
                        ("pass", "pass"), ("pass", "fail"), ("fail", "fail"),
                    ], statuses
                    suites[benchmark] = {"fixture_task_id": task_id, "suite_metadata": metadata,
                                         "outcomes": statuses}
                metadata = {"evaluator_version": EVALPLUS_PACKAGE_VERSION, "runtime": "gvisor",
                            "network_disabled": True, "outbound_check": proof, "sandbox_id": sandbox.object_id,
                            "suites": suites, "elapsed_seconds_including_image": time.monotonic() - started}
            finally:
                sandbox.terminate()
        destination = Path("results/t3_harness_validation/evalplus_fixture_smoke.json")
        destination.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
