"""Repository mining primitives (Git access and history parsing)."""

from __future__ import annotations

from .gitrepo import GitError, GitRepository, NotARepositoryError
from .history import load_commits, parse_metadata, parse_numstat

__all__ = [
    "GitError",
    "GitRepository",
    "NotARepositoryError",
    "load_commits",
    "parse_metadata",
    "parse_numstat",
]
