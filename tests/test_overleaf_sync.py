"""Exercise the initial sync and its conflict behavior against local Git repos."""
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "overleaf_sync.sh"


def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()


@pytest.mark.parametrize("conflict", [False, True])
def test_initial_overleaf_merge(tmp_path, conflict):
    local, upstream, remote = (tmp_path / name for name in ("repo", "project", "remote"))
    for repo in (local, upstream):
        repo.mkdir()
        git(repo, "init", "-b", "main")
        git(repo, "config", "user.name", "Test")
        git(repo, "config", "user.email", "test@example.org")
    report = local / "reports/final"
    report.mkdir(parents=True)
    (report / "main.tex").write_text("Scaffold\n")
    git(local, "add", ".")
    git(local, "commit", "-m", "Report scaffold")
    (local / "unrelated.txt").write_text("Other staged work\n")
    git(local, "add", "unrelated.txt")

    name = "main.tex" if conflict else "overleaf.tex"
    (upstream / name).write_text("Overleaf content\n")
    git(upstream, "add", ".")
    git(upstream, "commit", "-m", "Existing Overleaf work")
    git(tmp_path, "clone", "--bare", str(upstream), str(remote))

    start = git(local, "rev-parse", "HEAD")
    original = git(remote, "rev-parse", "HEAD")
    base = local / "reports/.overleaf/final.base"
    env = {
        **os.environ, "PREFIX": "reports/final", "OVERLEAF_URL": str(remote), "OVERLEAF_TOKEN": "test",
        "OVERLEAF_FIRST_SYNC": "merge",
    }
    result = subprocess.run(["bash", str(SCRIPT), "sync"], cwd=local, env=env, text=True, capture_output=True)
    if conflict:
        assert result.returncode != 0
        assert "Merge conflict" in result.stderr and "main.tex" in result.stderr
        assert git(local, "rev-parse", "HEAD") == start
        assert git(remote, "rev-parse", "HEAD") == original
        assert not base.exists()

        pull = subprocess.run(["bash", str(SCRIPT), "pull"], cwd=local, env=env, text=True, capture_output=True)
        assert pull.returncode != 0
        assert base.read_text().strip() == original
        assert "<<<<<<<" in (report / name).read_text()
        assert git(remote, "rev-parse", "HEAD") == original
        (report / name).write_text("Reviewed source\n")
        git(local, "add", "reports")
        git(local, "commit", "-m", "Resolve first sync", "--", "reports")
        resolved = subprocess.run(["bash", str(SCRIPT), "sync"], cwd=local, env=env, text=True, capture_output=True)
        assert resolved.returncode == 0, resolved.stderr
        assert git(remote, "show", "HEAD:main.tex") == "Reviewed source"
    else:
        assert result.returncode == 0, result.stderr
        merged = git(remote, "rev-parse", "HEAD")
        assert base.read_text().strip() == merged
        assert git(remote, "show", "HEAD:main.tex") == "Scaffold"
        assert (report / name).read_text() == "Overleaf content\n"
        assert git(remote, "merge-base", original, merged) == original
        again = subprocess.run(["bash", str(SCRIPT), "sync"], cwd=local, env=env, text=True, capture_output=True)
        assert again.returncode == 0, again.stderr
        assert "Already in sync" in again.stdout
    assert git(local, "diff", "--cached", "--name-only") == "unrelated.txt"
