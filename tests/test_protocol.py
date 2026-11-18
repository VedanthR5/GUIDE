"""Guards for the experimental protocol (docs/protocol.md)."""
from pathlib import Path

import pytest
import yaml

from guide.config import load_config
from guide.data import load_split_ids

ROOT = Path(__file__).resolve().parents[1]


def test_splits_fixed_and_disjoint():
    s = load_split_ids()
    assert len(s["dev"]) == 500 and len(s["train"]) == 6973
    assert not set(s["dev"]) & set(s["train"])


@pytest.mark.parametrize("cfg", sorted((ROOT / "configs").glob("*.yaml")))
def test_no_config_tunes_on_test(cfg):
    if cfg.name in {"base.yaml", "compute_prices.yaml"}:
        return
    c = load_config(cfg)
    assert c["tune_on"] != "test"


def test_tuning_on_test_is_rejected(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text(yaml.safe_dump({"tune_on": "test"}))
    with pytest.raises(ValueError):
        load_config(p)


def test_legacy_draft_cache_is_read_only_and_tied_to_current_prompt(tmp_path, monkeypatch):
    import json

    import numpy as np

    from guide import draft, pipeline

    cfg = {"data": {"dataset": "gsm8k", "split": "dev", "limit": 1},
           "draft": {"quant_4bit": True, "max_new_tokens": 256}, "paths": {"cache": tmp_path}}
    monkeypatch.setattr(pipeline, "run_ids", lambda cfg: ["p1"] if cfg["data"]["limit"] == 1 else ["p1", "p2"])
    cache = pipeline.cache_dir(cfg)
    cache.mkdir()
    path = cache / "drafts.jsonl"
    raw = json.dumps({"id": "p1"}, separators=(",", ":")) + "\n"
    path.write_text(raw)
    draft.save_hidden(cache / "line_hidden.npz", {"p1": np.zeros((1, 4))})
    assert pipeline.run_draft(cfg) == cache
    assert path.read_text() == raw and not (cache / "draft_settings.json").exists()
    cfg["draft"]["prompt"] = "boxed"
    with pytest.raises(ValueError, match="unversioned"):
        pipeline.run_draft(cfg)
    cfg["draft"]["prompt"] = "current"
    cfg["data"]["limit"] = 2
    with pytest.raises(ValueError, match="unversioned"):
        pipeline.run_draft(cfg)
    assert path.read_text() == raw


def test_new_draft_cache_records_settings_before_generation(tmp_path, monkeypatch):
    import json

    from guide import data, draft, pipeline

    cfg = {"data": {"dataset": "gsm8k", "split": "dev", "limit": 1}, "run_name": "pilot",
           "draft": {"prompt": "boxed", "max_new_tokens": 256, "quant_4bit": True}, "paths": {"cache": tmp_path}}
    monkeypatch.setattr(data, "load_gsm8k", lambda *args, **kwargs: [{"id": "p1"}])

    def check_run(problems, out_dir, *, prompt_name, **kwargs):
        settings = json.loads((out_dir / "draft_settings.json").read_text())
        assert prompt_name == settings["prompt"] == "boxed"
        assert settings["template"] == draft.PROMPTS["boxed"]
        return out_dir

    monkeypatch.setattr(draft, "run", check_run)
    pipeline.run_draft(cfg)
    cfg["draft"]["max_new_tokens"] = 255
    with pytest.raises(ValueError, match="different draft settings"):
        pipeline.run_draft(cfg)


def test_every_seed_scored_from_its_own_text_with_legacy_draft(tmp_path, monkeypatch):
    import json

    from guide import pipeline, refine

    cfg = {"data": {"dataset": "gsm8k", "split": "dev", "limit": 1}, "run_name": "multi",
           "mask": {"name": "topk", "k": 1.0}, "refine": {"seeds": [4, 8], "steps": 1},
           "paths": {"cache": tmp_path / "cache", "results": tmp_path / "results"}}
    cache = pipeline.cache_dir(cfg)
    cache.mkdir(parents=True)
    text = "The answer is 3.\nFollow-up Question: What is 15 + 6?"
    row = {"id": "p", "question": "How many?", "draft": text, "gold": "3", "draft_correct": 0,
           "token_spans": [[0, len(text)]], "entropy_norm": [0.5]}
    path = cache / "drafts.jsonl"
    path.write_text(json.dumps(row) + "\n")
    original = path.read_bytes()
    monkeypatch.setattr(pipeline, "run_ids", lambda cfg: ["p"])
    monkeypatch.setattr(refine, "load_llada", lambda: (None, None))
    monkeypatch.setattr(refine, "tokenize_draft", lambda *a: ([], [0], row["token_spans"]))
    outputs = iter([r"The answer is \boxed{3}.", "Nothing concluded."])
    monkeypatch.setattr(refine, "infill", lambda *a, **kw: next(outputs))
    result = json.loads((pipeline.run_refine(cfg) / "per_problem.jsonl").read_text())
    assert result["before"] == 1 and result["after"] == 0.5
    assert result["draft_extract_method"] == "phrase" and result["draft_extracted_answer"] == "3"
    assert result["seed_edits"] == [
        {"scorer_version": pipeline.SCORER_VERSION, "seed": 4, "edited": r"The answer is \boxed{3}.", "extract_method": "boxed", "extracted_answer": "3", "correct": 1},
        {"scorer_version": pipeline.SCORER_VERSION, "seed": 8, "edited": "Nothing concluded.", "extract_method": "none", "extracted_answer": None, "correct": 0},
    ]
    assert result["extract_method"] == "boxed" and result["extracted_answer"] == "3"
    assert result["edited"] == result["seed_edits"][0]["edited"] and path.read_bytes() == original


def test_versioned_cache_with_all_ids_recovers_truncated_tail(tmp_path, monkeypatch):
    import json

    import numpy as np

    from guide import draft, pipeline

    cfg = {"data": {"dataset": "gsm8k", "split": "dev"}, "paths": {"cache": tmp_path}}
    cache = pipeline.cache_dir(cfg)
    cache.mkdir()
    monkeypatch.setattr(pipeline, "run_ids", lambda _: ["p1"])
    (cache / "draft_settings.json").write_text(json.dumps(pipeline._draft_settings(cfg)))
    path = cache / "drafts.jsonl"
    path.write_text('{"id":"p1"}\n{"id":')
    draft.save_hidden(cache / "line_hidden.npz", {"p1": np.ones((1, 1))})
    assert pipeline.run_draft(cfg) == cache
    assert [json.loads(line) for line in path.read_text().splitlines()] == [{"id": "p1"}]


def test_explicit_draft_ids_are_restricted_to_selected_split():
    from guide.data import problem_ids
    from guide.pipeline import run_ids

    dev = problem_ids('dev', 50)
    cfg = {'data': {'dataset': 'gsm8k', 'split': 'dev', 'limit': 50, 'ids': dev[:2]}}
    assert run_ids(cfg) == dev[:2]
    cfg['data']['ids'] = ['gsm8k-test-0']
    with pytest.raises(ValueError, match='selected split'):
        run_ids(cfg)
    cfg['data']['ids'] = [dev[0], dev[0]]
    with pytest.raises(ValueError, match='unique'):
        run_ids(cfg)


def test_generation_only_writes_features_without_scoring(tmp_path, monkeypatch):
    import json

    import numpy as np

    from guide import draft

    monkeypatch.setattr(draft, "load_phi2", lambda quant: (None, None))
    monkeypatch.setattr(draft, "draft_and_features", lambda *args: {
        "draft": "A saved draft", "token_ids": [1], "_line_hidden": np.ones((1, 2)),
    })
    monkeypatch.setattr(draft, "extract_with_method", lambda text: pytest.fail("Test drafting invoked the scorer"))
    draft.run([dict(id="example", question="Example?", answer="#### 1")], tmp_path, score_drafts=False)
    row = json.loads((tmp_path / "drafts.jsonl").read_text())
    assert row["draft"] == "A saved draft" and row["token_ids"] == [1]
    assert {"draft_correct", "scorer_version", "extract_method", "extracted_answer"}.isdisjoint(row)
    with np.load(tmp_path / "line_hidden.npz") as hidden:
        np.testing.assert_array_equal(hidden["example"], np.ones((1, 2)))
