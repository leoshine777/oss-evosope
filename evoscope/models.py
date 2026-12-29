"""Domain models shared by every stage of the pipeline.

The models intentionally contain no I/O and no third-party imports so that
they can be used from tests, scripts and the web layer alike.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Iterator


def _ts_to_datetime(value: float | int | str) -> datetime:
    """Convert a Unix timestamp (as emitted by ``git log --date=unix``)."""
    return datetime.fromtimestamp(float(value), tz=timezone.utc)


def _name_key(name: str) -> str:
    """Normalise a display name so that aliases of one person collapse.

    A single contributor frequently commits with several e-mail addresses
    (work/personal, old/new).  Grouping on the normalised *name* merges those
    aliases while keeping the original spelling for display.
    """
    key = re.sub(r"[^\w\u4e00-\u9fff]+", " ", (name or "").lower()).strip()
    return re.sub(r"\s+", " ", key)


@dataclass
class FileChange:
    """One line of ``git log --numstat`` output."""

    path: str
    insertions: int = 0
    deletions: int = 0

    @property
    def churn(self) -> int:
        return self.insertions + self.deletions

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "insertions": self.insertions,
            "deletions": self.deletions,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "FileChange":
        return cls(
            path=data["path"],
            insertions=int(data.get("insertions", 0)),
            deletions=int(data.get("deletions", 0)),
        )


@dataclass
class Commit:
    """A single commit, optionally enriched with its diff statistics."""

    sha: str
    author_name: str
    author_email: str
    author_time: datetime
    commit_time: datetime
    parents: tuple[str, ...] = ()
    subject: str = ""
    body: str = ""
    files: list[FileChange] = field(default_factory=list)

    @property
    def is_merge(self) -> bool:
        return len(self.parents) > 1

    @property
    def author_key(self) -> str:
        """Stable identity used for aggregation.

        Display names are normalised first so that one person committing with
        multiple e-mail aliases is counted once; the e-mail is only a fallback
        for unnamed commits.
        """
        name = _name_key(self.author_name)
        if name:
            return name
        return (self.author_email or "").strip().lower()

    @property
    def insertions(self) -> int:
        return sum(f.insertions for f in self.files)

    @property
    def deletions(self) -> int:
        return sum(f.deletions for f in self.files)

    @property
    def churn(self) -> int:
        return self.insertions + self.deletions

    @property
    def files_changed(self) -> int:
        return len(self.files)

    def to_record(self) -> dict[str, Any]:
        return {
            "sha": self.sha,
            "an": self.author_name,
            "ae": self.author_email,
            "at": self.author_time.timestamp(),
            "ct": self.commit_time.timestamp(),
            "p": list(self.parents),
            "s": self.subject,
            "b": self.body,
            "f": [[f.path, f.insertions, f.deletions] for f in self.files],
        }

    @classmethod
    def from_record(cls, data: dict[str, Any]) -> "Commit":
        return cls(
            sha=data["sha"],
            author_name=data.get("an", ""),
            author_email=data.get("ae", ""),
            author_time=_ts_to_datetime(data["at"]),
            commit_time=_ts_to_datetime(data["ct"]),
            parents=tuple(data.get("p") or ()),
            subject=data.get("s", ""),
            body=data.get("b", ""),
            files=[FileChange(p, int(i), int(d)) for p, i, d in data.get("f", [])],
        )


@dataclass
class RepoInfo:
    """Cheap metadata that does not require walking the whole history."""

    name: str
    path: str
    head: str
    branch: str
    commit_count: int
    first_commit_time: datetime | None
    last_commit_time: datetime | None
    tags: int
    tracked_files: int
    is_shallow: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "path": self.path,
            "head": self.head,
            "branch": self.branch,
            "commit_count": self.commit_count,
            "first_commit_time": self.first_commit_time.isoformat()
            if self.first_commit_time
            else None,
            "last_commit_time": self.last_commit_time.isoformat()
            if self.last_commit_time
            else None,
            "tags": self.tags,
            "tracked_files": self.tracked_files,
            "is_shallow": self.is_shallow,
        }


@dataclass
class AuthorStats:
    key: str
    name: str
    commits: int
    insertions: int
    deletions: int
    first_commit: datetime
    last_commit: datetime

    @property
    def churn(self) -> int:
        return self.insertions + self.deletions

    @property
    def active_days(self) -> int:
        return max(1, (self.last_commit.date() - self.first_commit.date()).days + 1)


@dataclass
class FileStats:
    path: str
    commits: int
    insertions: int
    deletions: int
    authors: int

    @property
    def churn(self) -> int:
        return self.insertions + self.deletions


@dataclass
class MonthlyPoint:
    month: str  # YYYY-MM
    commits: int = 0
    insertions: int = 0
    deletions: int = 0
    authors: int = 0
    fix_commits: int = 0


def iter_non_merge(commits: Iterable[Commit]) -> Iterator[Commit]:
    """Yield commits that are not merges (the analysis population)."""
    for commit in commits:
        if not commit.is_merge:
            yield commit

