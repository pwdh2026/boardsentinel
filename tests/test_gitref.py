import shutil
import subprocess
from pathlib import Path

from boardsentinel.gitref import cleanup_worktree, resolve_base_ref
from boardsentinel.project import load_project

FIXTURES = Path(__file__).parent / "fixtures"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def test_resolve_base_ref_checks_out_previous_revision(tmp_path):
    repo = tmp_path / "repo"
    shutil.copytree(FIXTURES / "blink-clean", repo)
    _git(repo, "init")
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-m", "clean")

    shutil.copytree(FIXTURES / "blink-padnet-drift", repo, dirs_exist_ok=True)
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-m", "drift")

    project_path, worktree, root = resolve_base_ref(repo, "HEAD~1")
    try:
        base = load_project(project_path)
        assert base.pcb.pad_nets[("R1", "2")] == "LED_A"
    finally:
        cleanup_worktree(worktree, root)
    assert not worktree.exists()