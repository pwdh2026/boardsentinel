"""Resolve a Git ref to a read-only project copy for revision gates."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path


class GitRefError(RuntimeError):
    pass


def _git(args: list[str], cwd: Path) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise GitRefError(result.stderr.strip() or result.stdout.strip())
    return result.stdout.strip()


def repo_root(path: str | Path) -> Path:
    path = Path(path).resolve()
    if path.is_file():
        path = path.parent
    return Path(_git(["rev-parse", "--show-toplevel"], path))


def resolve_base_ref(project_root: str | Path, ref: str) -> tuple[Path, Path, Path]:
    """Check out ``ref`` into a temporary worktree and return the project path.

    Returns (project_path_in_worktree, worktree_dir, repo_root).
    Caller must call cleanup_worktree().
    """
    project_root = Path(project_root).resolve()
    root = repo_root(project_root)
    try:
        relative = project_root.relative_to(root)
    except ValueError as exc:
        raise GitRefError(f"{project_root} is not inside {root}") from exc
    worktree = Path(tempfile.mkdtemp(prefix="boardsentinel-base-"))
    # git worktree requires a non-existing or empty target in some versions;
    # mkdtemp creates it, which git accepts for --detach.
    _git(["worktree", "add", "--detach", str(worktree), ref], root)
    return worktree / relative, worktree, root


def cleanup_worktree(worktree: str | Path, root: str | Path) -> None:
    worktree = Path(worktree)
    try:
        _git(["worktree", "remove", "--force", str(worktree)], Path(root))
    except GitRefError:
        shutil.rmtree(worktree, ignore_errors=True)
    # Worktree metadata is cleaned by git; ensure the temp dir is gone.
    shutil.rmtree(worktree, ignore_errors=True)