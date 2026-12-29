"""Low-level Git access.

Only the Git CLI is used on purpose: it keeps the dependency footprint small,
works on every platform, and lets the project analyse repositories that are
already cloned on disk (no network access required at analysis time).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from ..models import RepoInfo


class GitError(RuntimeError):
    """Raised when a Git command fails."""


class NotARepositoryError(GitError):
    """Raised when the given path is not a Git working copy."""


def _decode(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")


def find_git() -> str:
    """Return the path of the ``git`` executable or raise a helpful error."""
    git = shutil.which("git")
    if not git:
        raise GitError(
            "未找到 git 命令。请先安装 Git 并将其加入 PATH（https://git-scm.com）。"
        )
    return git


class GitRepository:
    """A thin, read-only wrapper around a local Git repository."""

    def __init__(self, path: str | os.PathLike[str]) -> None:
        self.path = Path(path).expanduser().resolve()
        if not self.path.exists():
            raise NotARepositoryError(f"路径不存在: {self.path}")
        if not (self.path / ".git").exists() and not self._looks_like_bare():
            raise NotARepositoryError(f"不是 Git 仓库（缺少 .git）: {self.path}")
        self._git = find_git()

    # ------------------------------------------------------------------ basics
    def _looks_like_bare(self) -> bool:
        return (self.path / "HEAD").is_file() and (self.path / "objects").is_dir()

    def run(self, *args: str, check: bool = True) -> str:
        """Run a Git command and return decoded stdout."""
        cmd = [self._git, "-c", "core.quotepath=false", *args]
        proc = subprocess.run(
            cmd,
            cwd=str(self.path),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        if check and proc.returncode != 0:
            raise GitError(
                f"git {' '.join(args)} 执行失败（{proc.returncode}）: "
                f"{_decode(proc.stderr).strip()}"
            )
        return _decode(proc.stdout)

    def run_optional(self, *args: str) -> str | None:
        """Run Git and return ``None`` instead of raising on failure."""
        try:
            return self.run(*args)
        except GitError:
            return None

    # ------------------------------------------------------------------- info
    def head_sha(self) -> str:
        out = self.run_optional("rev-parse", "--verify", "HEAD")
        return out.strip() if out else ""

    def is_empty(self) -> bool:
        return not self.head_sha()

    def is_shallow(self) -> bool:
        out = self.run_optional("rev-parse", "--is-shallow-repository")
        return (out or "").strip().lower() == "true"

    def branch(self) -> str:
        out = self.run_optional("rev-parse", "--abbrev-ref", "HEAD")
        branch = (out or "").strip()
        if branch == "HEAD":  # detached HEAD
            return "detached"
        return branch or "unknown"

    def commit_count(self) -> int:
        out = self.run_optional("rev-list", "--count", "HEAD")
        try:
            return int((out or "0").strip())
        except ValueError:
            return 0

    def tag_count(self) -> int:
        out = self.run_optional("tag")
        return len([line for line in (out or "").splitlines() if line.strip()])

    def tracked_file_count(self) -> int:
        out = self.run_optional("ls-files")
        return len([line for line in (out or "").splitlines() if line.strip()])

    def first_commit_time(self) -> datetime | None:
        roots = self.run_optional("rev-list", "--max-parents=0", "HEAD")
        if not roots:
            return None
        root = roots.splitlines()[0].strip()
        out = self.run_optional("show", "-s", "--format=%ct", root)
        return _parse_unix(out) if out else None

    def last_commit_time(self) -> datetime | None:
        out = self.run_optional("log", "-1", "--format=%ct", "HEAD")
        return _parse_unix(out) if out else None

    def info(self, name: str | None = None) -> RepoInfo:
        return RepoInfo(
            name=name or self.path.name,
            path=str(self.path),
            head=self.head_sha(),
            branch=self.branch(),
            commit_count=self.commit_count(),
            first_commit_time=self.first_commit_time(),
            last_commit_time=self.last_commit_time(),
            tags=self.tag_count(),
            tracked_files=self.tracked_file_count(),
            is_shallow=self.is_shallow(),
        )

    def list_tags(self) -> list[tuple[str, datetime]]:
        """Return ``(tag, commit_time)`` pairs, oldest first."""
        # ``for-each-ref`` does not expand %xNN escapes, so a literal tab is
        # used as the field separator (tabs are illegal in Git ref names).
        out = self.run_optional(
            "for-each-ref",
            "--sort=creatordate",
            "--format=%(refname:short)\t%(creatordate:unix)",
            "refs/tags",
        )
        tags: list[tuple[str, datetime]] = []
        for line in (out or "").split("\n"):
            if not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) != 2:
                continue
            ts = _parse_unix(parts[1])
            if ts is not None:
                tags.append((parts[0], ts))
        return tags


def _parse_unix(value: str) -> datetime | None:
    try:
        return datetime.fromtimestamp(float(value.strip()), tz=timezone.utc)
    except (TypeError, ValueError):
        return None
