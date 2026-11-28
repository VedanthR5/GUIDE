import numpy as np
import pytest

from guide.t5_refine import checked, finder_arms, fixed_suffix, summarize


def test_finder_arms_cover_the_tail_and_match_entropy_counts():
    ranges = {"L001": [0, 3], "L002": [3, 6], "L003": [6, 10]}
    scores = np.array([0.9, 0.8, 0.1, 0.2, 0.3, 0.1, 0.1, 0.2, 0.1, 0.1])
    arms = finder_arms("judge", "L002", ["L003"], ranges, scores)
    assert arms["judge_tail"] == list(range(3, 10))
    assert arms["judge_trace"] == list(range(3, 10))
    assert len(arms["judge_tail_entropy"]) == 7 and set(arms["judge_tail_entropy"]) >= {0, 1}
    partial = finder_arms("judge", "L001", [], ranges, scores)
    assert partial["judge_trace"] == [0, 1, 2] and partial["judge_trace_entropy"] == [0, 1, 4]
    assert all(v == [] for v in finder_arms("judge", None, [], ranges, scores).values())


def test_fixed_suffix_hides_the_last_share_of_every_draft():
    assert fixed_suffix(10, 0.25) == [7, 8, 9]
    with pytest.raises(ValueError):
        fixed_suffix(10, 1.0)


def test_checked_rejects_entropy_controls_with_other_counts():
    with pytest.raises(ValueError, match="count"):
        checked({"judge_tail": [1, 2], "judge_tail_entropy": [0]}, 4)
    assert checked({"judge_tail": [], "judge_tail_entropy": []}, 4) == {"judge_tail": (), "judge_tail_entropy": ()}


def test_summarize_counts_fixes_breaks_and_abstentions():
    def row(ident, before, tail, entropy, edited):
        cell = lambda c: {"correct": c, "masked_share": 0.5 if edited else 0.0, "edited_draft": edited,  # noqa: E731
                          "forward_passes": 3 if edited else 0, "seconds": 1.0}
        return {"id": ident, "before": before, "distinct_masks": 2 if edited else 0,
                "arms": {"judge_tail": cell(tail), "judge_tail_entropy": cell(entropy)}}

    rows = [row("a", 0, 1, 0, True), row("b", 1, 1, 1, False), row("c", 1, 0, 1, True)]
    s = summarize(rows, {"specref": {"a": 1, "b": 0, "c": 1}}, [("judge_tail", "judge_tail_entropy")])
    tail = s["arms"]["judge_tail"]
    assert (tail["fixes"], tail["breaks"], tail["edit_rate"]) == (1, 1, pytest.approx(2 / 3))
    assert s["arms"]["specref"]["breaks"] == 1 and "edit_rate" not in s["arms"]["specref"]
    pair = s["paired"]["judge_tail__vs__judge_tail_entropy"]
    assert (pair["fixes_a"], pair["fixes_b"], pair["breaks_a"], pair["breaks_b"]) == (1, 0, 1, 0)


def test_checkpoints_keep_completed_batches_after_worker_failure(tmp_path):
    from guide.t5_refine import checkpoint_rows

    records = [{"id": str(i), "draft_sha256": f"digest-{i}", "arms": {}} for i in range(5)]
    completed = []
    commits = []

    def worker(batch):
        completed.append([r["id"] for r in batch])
        if completed == [["0", "1"], ["2", "3"]]:
            raise RuntimeError("container interrupted")
        return [dict(r) for r in batch]

    with pytest.raises(RuntimeError, match="interrupted"):
        checkpoint_rows(tmp_path, "plan", records, worker, lambda: commits.append(True), batch_size=2)
    assert len(commits) == 1
    result, reused = checkpoint_rows(tmp_path, "plan", records, worker, lambda: commits.append(True), batch_size=2)
    assert result == records
    assert reused == 2
    assert completed == [["0", "1"], ["2", "3"], ["2", "3"], ["4"]]
    with pytest.raises(ValueError, match="checkpoint"):
        checkpoint_rows(tmp_path, "different plan", records, worker, lambda: None, batch_size=2)
