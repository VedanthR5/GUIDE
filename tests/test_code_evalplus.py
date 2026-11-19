import pytest

from guide.code_data import mbpp_problem
from guide.code_evalplus import evalplus_samples, load_evalplus_tasks


def problem(number):
    return mbpp_problem({
        "task_id": number, "text": "Increment a number.",
        "code": "def inc(x):\n    return x + 1", "test_list": ["assert inc(1) == 2"],
        "test_setup_code": "", "challenge_test_list": [],
    })


def test_evalplus_uses_base_split_intersection_and_retains_failed_extractions():
    base = [problem(21), problem(22), problem(23)]
    tasks = {
        "Mbpp/21": {"entry_point": "inc"},
        "Mbpp/23": {"entry_point": "inc"},
        "Mbpp/99": {"entry_point": "other"},
    }
    source = "def inc(x):\n    return x + 1"
    samples = evalplus_samples(base, tasks, {"Mbpp/21": source, "Mbpp/22": source, "Mbpp/23": None})

    assert [x["task_id"] for x in samples] == ["Mbpp/21", "Mbpp/23"]
    assert samples[0]["solution"] == source
    assert "raise RuntimeError" in samples[1]["solution"]


def test_evalplus_rejects_a_missing_base_completion():
    with pytest.raises(ValueError, match="missing"):
        evalplus_samples([problem(21)], {"Mbpp/21": {"entry_point": "inc"}}, {})


def test_evalplus_rejects_mismatched_entry_point():
    with pytest.raises(ValueError, match="entry point"):
        evalplus_samples([problem(21)], {"Mbpp/21": {"entry_point": "wrong"}}, {"Mbpp/21": None})


def test_evalplus_heldout_data_requires_the_freeze():
    with pytest.raises(ValueError, match="freeze"):
        load_evalplus_tasks("mbpp")


def test_evalplus_bundle_keeps_release_and_overlap_denominators(tmp_path):
    import json

    from guide.code_evalplus import write_evalplus_bundle

    tasks = {"Mbpp/21": {"task_id": "Mbpp/21", "entry_point": "inc"},
             "Mbpp/99": {"task_id": "Mbpp/99", "entry_point": "other"}}
    out = tmp_path / "mbpp_test_plus"
    metadata = write_evalplus_bundle(out, [problem(21), problem(22)], tasks, {"Mbpp/21": None})
    case = json.loads((out / "cases.jsonl").read_text())
    assert case["task_id"] == "Mbpp/21"
    assert metadata["base_split_count"] == 2
    assert metadata["release_count"] == 2
    assert metadata["overlap_count"] == 1
    assert metadata["dataset_override_env"] == "MBPP_OVERRIDE_PATH"
