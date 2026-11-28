import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import t5_refine
import t5_test_confirmation as confirmation
import t5_test_results as results
from t5_judge_requests import request_row


@pytest.mark.parametrize("platform", ["modal", "delta"])
def test_collection_replays_scores_pairs_and_catches_changed_csv(tmp_path, monkeypatch, platform):
    ids = ["gsm8k-test-2", "gsm8k-test-10", "gsm8k-test-0"]
    before = [0, 1, 0]
    after = [1, 0, 0]

    def text(correct):
        return f"The answer is {2 if correct else 9}."

    drafts = {pid: {"id": pid, "draft": text(score), "line_spans": [[0, len(text(score))]],
                    "question": "What is one plus one?", "gold": "2"}
              for pid, score in zip(ids, before)}
    old = {pid: {"before": b, "after": float(a), "edited": text(a), "masked_share": 0.5,
                 "forward_passes": 2, "seconds": 0.1}
           for pid, b, a in zip(ids, before, after)}
    monkeypatch.setattr(confirmation, "historical", lambda ids: old)
    monkeypatch.setattr(results, "historical", lambda ids: old)
    monkeypatch.setattr(results, "frozen_drafts", lambda _: (ids, drafts))
    monkeypatch.setattr(t5_refine, "log_once", lambda *args: None)
    monkeypatch.setattr(t5_refine, "ids_sha256", lambda ids: confirmation.ID_SHA)

    private = tmp_path / "predictions"
    private.mkdir()
    requests = [request_row(drafts[pid]) for pid in ids]
    for row in requests:
        (private / f"{row['id']}.attempt").touch()
        confirmation.judge_record(None, row, private, {})
    sealed = confirmation.receipt(requests, private)
    seal_path = tmp_path / "judge_seal.json"
    confirmation.write_json(seal_path, sealed)

    rows = []
    planned = []
    for pid, score in zip(ids, before):
        arms = {"judge_tail": [], "judge_tail_entropy": [], "fixed_suffix": [3]}
        cells = {name: {"correct": score, "edited": text(score) if mask else None, "edited_draft": bool(mask),
                        "masked_share": len(mask) / 4, "forward_passes": len(mask), "seconds": 0.1 if mask else 0.0}
                 for name, mask in arms.items()}
        planned.append({"id": pid, "arms": arms, "draft_tokens": 4, "judge_disposition": "interrupted"})
        rows.append({"id": pid, "before": score, "arms": cells, "distinct_masks": 1})
    plan_path = tmp_path / "masks.json"
    plan = {"freeze_commit": confirmation.FREEZE_COMMIT, "judge_seal_sha256": confirmation.digest(seal_path),
            "judge_receipt": sealed, "records": planned, "pairs": confirmation.PAIRS, "primary": confirmation.PAIRS[0],
            "suffix_fraction": 0.2726393857407805, "abstentions": len(rows)}
    confirmation.write_json(plan_path, plan)
    run = tmp_path / "fixture"
    run.mkdir()
    versions = {"gpu": "NVIDIA L40S", "torch": "2.4.1+cu121", "transformers": "4.46.3"}
    launch = {"run_name": "fixture", "plan_sha256": confirmation.digest(plan_path),
              "llada_revision": confirmation.LLADA_REVISION, "config": {"data": {"split": "test"}},
              "drafts": confirmation.DRAFT_SHA, "budget_check_seconds": 100, "reserve_usd": 1,
              "reference_runtime": versions}
    worker = {"run_name": "fixture", "plan_sha256": launch["plan_sha256"], "llada_revision": launch["llada_revision"],
              "seconds": 2, "rows": rows, **versions}
    if platform == "delta":
        launch.update(platform=platform, charge_factor=0.5, partition="gpuA100x4-preempt", reserve_su=2)
        worker["allocated_seconds"] = 3600
    t5_refine.save_run(run, launch, plan, worker, "fixture")
    receipt = results.verify(run, tmp_path / "unused_drafts.jsonl", plan_path)
    assert receipt["arm_scores_replayed"] == 18
    assert receipt["paired_inferences_replayed"] == 18
    metrics = json.loads((run / "metrics.json").read_bytes())
    report = results.report(metrics)
    if platform == "delta":
        assert metrics["cost"]["delta_allocation_su"] == 0.5
        assert metrics["cost"]["delta_a100_hours"] == 1
        assert "comparisons involving that reference span GPU types" in report
    assert "was unavailable" in report
    assert "unreported token usage from 3 attempted requests" in report
    csv = run / "outcomes.csv"
    csv.write_text(csv.read_text().replace("gsm8k-test-2,0,0", "gsm8k-test-2,0,1"))
    with pytest.raises(ValueError, match="csv score"):
        results.verify(run, tmp_path / "unused_drafts.jsonl", plan_path)
