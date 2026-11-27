import hashlib

import pytest

from guide.t7_oracle import budget_gate, refine_oracle, summarize_oracle


def test_approval_binds_plan_cost_and_monthly_budget():
    approval = {"approver": "Reviewer", "approved_at": "2026-11-27", "plan_sha256": "p", "cost_sha256": "c",
                "max_usd": 2}
    assert budget_gate(approval, "p", "c", 1.5, spent=28, ceiling=30) == 1.5
    for args in (
        ("different plan", "c", 1.5, 28, 30),
        ("p", "different cost", 1.5, 28, 30),
        ("p", "c", 2.1, 20, 30),
        ("p", "c", 1.5, 29, 30),
        ("p", "c", float("nan"), 28, 30),
    ):
        with pytest.raises(ValueError):
            budget_gate(approval, *args)


def test_same_draft_and_mask_share_inference_and_scores(monkeypatch):
    import guide.t7_oracle as oracle

    seen = []
    row = {"id": "case", "question": "q", "draft": "The answer is 1.", "gold": "2"}
    record = {"id": "case", "draft_sha256": hashlib.sha256(row["draft"].encode()).hexdigest(),
              "masks": {"first_error": [0], "first_error_entropy": [1],
                        "first_error_and_dependencies": [0], "expanded_entropy": [1]}}
    monkeypatch.setattr(oracle, "tokenize_draft", lambda *args: ([], [1, 2], [(0, 1), (1, 2)]))

    def infill(model, tok, question, draft, hide, steps, **kwargs):
        del model, tok, question, draft, steps
        seen.append(hide.tolist())
        kwargs["stats"]["passes"] = 1
        return "The answer is 2." if hide[0] else "The answer is 1."

    monkeypatch.setattr(oracle, "infill", infill)
    results = list(refine_oracle([record], {"case": row}, None, None, {"steps": 64, "temperature": 0.0, "seeds": [0]}))
    assert seen == [[True, False], [False, True]]
    assert results[0]["arms"]["first_error"] == results[0]["arms"]["first_error_and_dependencies"]
    assert results[0]["arms"]["first_error"]["correct"] == 1
    assert results[0]["arms"]["expanded_entropy"]["correct"] == 0
    metrics = summarize_oracle(results)
    assert metrics["first_error_vs_entropy"]["delta_fix_rate"] == 1
    assert metrics["incremental_dependency_effect"]["delta_fix_rate"] == 0

    record["masks"]["expanded_entropy"] = [0, 1]
    with pytest.raises(ValueError, match="count"):
        list(refine_oracle([record], {"case": row}, None, None, {"steps": 64, "temperature": 0.0, "seeds": [0]}))


def test_t7_config_preserves_the_frozen_cohort_and_refiner():
    import json
    from pathlib import Path

    from guide.config import load_config

    root = Path(__file__).resolve().parents[1]
    frozen = json.loads((root / "results/decomp_specref_dev/manifest.json").read_text())["config"]
    cfg = load_config(root / "configs/t7_oracle_dev.yaml")
    assert cfg["data"] == frozen["data"]
    assert cfg["refine"] == frozen["refine"]
    assert cfg["tune_on"] == "dev"
    assert cfg["mask"]["choose_from"] == "all"
    assert not cfg["mask"]["specref_expand"]
    assert not cfg["final"]


def test_collector_rejects_changed_masks_before_writing_results(tmp_path):
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from t7_oracle_launch import save_result

    from guide.t7_oracle import records_sha256

    reviewed = [{"id": "case", "draft_sha256": "draft", "masks": {"first_error": [0], "first_error_entropy": [1]}}]
    launch = {"run_name": "test", "plan_sha256": "plan", "llada_revision": "llada",
              "records_sha256": records_sha256(reviewed), "budget_check_seconds": 12,
              "scorer": "gsm8k-v3", "drafts": "cache"}
    row = {"id": "case", "draft_sha256": "draft", "distinct_masks": 2,
           "arms": {"first_error": {"masked_tokens": [0], "correct": 0},
                    "first_error_entropy": {"masked_tokens": [2], "correct": 1}}}
    result = {"run_name": "test", "plan_sha256": "plan", "llada_revision": "llada", "seconds": 1,
              "gpu": "NVIDIA L40S", "rows": [row]}
    with pytest.raises(ValueError, match="recorded launch"):
        save_result(tmp_path, launch, result)
    assert not list(tmp_path.iterdir())


def test_launch_rejects_changed_plan_before_submission(tmp_path, monkeypatch):
    import json
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import t7_oracle_launch as launcher

    plan, cost, approval = (tmp_path / name for name in ("plan.json", "cost.json", "approval.json"))
    for path in (plan, cost, approval):
        path.write_text(json.dumps({"records": []}))
    monkeypatch.setattr(launcher, "prepare", lambda *args: {"records": [{"id": "reviewed case"}]})

    def never_spawn(*args):
        pytest.fail("An altered preflight must not submit compute")

    with pytest.raises(ValueError, match="fresh replay"):
        launcher.launch_job(never_spawn, "packet", "drafts", "labels", "review", plan, cost, approval)
