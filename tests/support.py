"""Shared helpers for the unit-test suite (stdlib only)."""

from __future__ import annotations

import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

AUTHORS = {
    "alice": ("Alice Chen", "alice@example.com"),
    "bob": ("Bob Li", "bob@example.com"),
    "carol": ("Carol Wang", "carol@example.com"),
}


def run_git(path: Path, *args: str, env: dict | None = None) -> str:
    proc = subprocess.run(
        ["git", "-C", str(path), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", errors="replace"))
    return proc.stdout.decode("utf-8", errors="replace")


def init_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    run_git(path, "init", "-q", "-b", "main")
    run_git(path, "config", "user.name", "Test Bot")
    run_git(path, "config", "user.email", "bot@example.com")
    run_git(path, "config", "commit.gpgsign", "false")
    return path


def commit_file(
    path: Path,
    relative: str,
    content: str,
    *,
    message: str,
    author: str = "alice",
    when: datetime | None = None,
) -> str:
    name, email = AUTHORS[author]
    target = path / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    when = when or datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc)
    env = dict(os.environ)
    env.update(
        {
            "GIT_AUTHOR_NAME": name,
            "GIT_AUTHOR_EMAIL": email,
            "GIT_AUTHOR_DATE": when.isoformat(),
            "GIT_COMMITTER_NAME": name,
            "GIT_COMMITTER_EMAIL": email,
            "GIT_COMMITTER_DATE": when.isoformat(),
        }
    )
    run_git(path, "add", "-A")
    run_git(path, "commit", "-q", "-m", message, env=env)
    return run_git(path, "rev-parse", "HEAD").strip()


def build_sample_repo(path: Path) -> Path:
    """Three authors, three months, tests/docs and a tag."""
    init_repo(path)
    base = datetime(2024, 1, 5, 9, 0, tzinfo=timezone.utc)
    commit_file(
        path,
        "src/app.py",
        "def main():\n    return 1\n",
        message="feat: bootstrap application",
        when=base,
    )
    commit_file(
        path,
        "tests/test_app.py",
        "def test_main():\n    assert True\n",
        message="test: add smoke test",
        author="bob",
        when=base + timedelta(days=10),
    )
    commit_file(
        path,
        "README.md",
        "# Sample\n",
        message="docs: add readme",
        author="carol",
        when=base + timedelta(days=20),
    )
    commit_file(
        path,
        "src/app.py",
        "def main():\n    value = 2\n    return value\n",
        message="fix: return the computed value",
        author="alice",
        when=base + timedelta(days=40),
    )
    commit_file(
        path,
        "src/util.py",
        "def add(a, b):\n    return a + b\n",
        message="feat: add helper",
        author="bob",
        when=base + timedelta(days=70),
    )
    run_git(path, "tag", "v1.0.0")
    return path


def build_single_commit_repo(path: Path) -> Path:
    init_repo(path)
    commit_file(path, "a.txt", "hello\n", message="initial commit")
    return path
