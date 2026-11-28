"""Check approval gating and rendering against the frozen report-safe artifacts."""
import json
import shutil
from pathlib import Path

from guide import final_tables

RESULTS = Path(__file__).resolve().parents[1] / "results"


def test_final_tables_gate_frozen_results(tmp_path):
    artifacts = (
        final_tables.ORACLE, final_tables.TEST, "rq6_finders_dev", "rq6_router_dev", "rq6_processbench",
    )
    for name in artifacts:
        shutil.copytree(RESULTS / name, tmp_path / name, ignore=shutil.ignore_patterns("*.pdf", "*.jsonl", "*.csv"))

    def render():
        return (
            final_tables.oracle(tmp_path), *final_tables.held_out(tmp_path).values(), final_tables.finders(tmp_path),
            final_tables.router_dev(tmp_path), final_tables.processbench(tmp_path),
        )

    # Exercise both states in scratch copies, independent of the current approval status.
    def mark_approved(approved):
        for name in artifacts[:2]:
            path = tmp_path / name / "manifest.json"
            manifest = json.loads(path.read_text())
            manifest["config"]["final"] = approved
            path.write_text(json.dumps(manifest))
        for name in artifacts[2:]:
            for path in (tmp_path / name).glob("summary*.json"):
                summary = json.loads(path.read_text())
                if approved:
                    summary["final"] = True
                else:
                    summary.pop("final", None)
                path.write_text(json.dumps(summary))

    mark_approved(False)
    for table in render():
        assert "Pending team approval" in table
        assert r"\begin{tabular}" not in table
    mark_approved(True)

    oracle, test, paired, finders, router, processbench = render()
    assert "11/31" in oracle and "2/8" in oracle
    assert "62.3 & 225/696 & 26/623" in test
    assert "+10.7 & [+8.6, +12.9]" in paired
    assert "33/34" in finders
    assert router.count("7/34") == 2
    assert "9/34" in router
    assert "/43" not in router
    assert "ProcessBench F1" in processbench
    assert " & 0.89 " in processbench
