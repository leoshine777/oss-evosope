"""Commit history extraction with an on-disk cache.

Two Git passes are used:

1. ``git log --format=...`` for commit metadata (fast, works on partial
   clones because it never touches blobs);
2. ``git log --numstat --no-renames`` for per-file line statistics.

The second pass is the expensive one, so the parsed result is cached as
JSON Lines keyed by the repository HEAD.  Deleting the cache directory is
always safe; it is a pure performance optimisation.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from ..models import Commit, FileChange
from .gitrepo import GitRepository

RECORD_SEP = "\x1e"
FIELD_SEP = "\x1f"

META_FORMAT = (
    "%x1e%H%x1f%an%x1f%ae%x1f%at%x1f%ct%x1f%P%x1f%s%x1f%b"
)
STATS_FORMAT = "%x1e%H"


def parse_metadata(text: str) -> list[Commit]:
    """Parse the output of the metadata ``git log`` pass."""
    commits: list[Commit] = []
    for chunk in text.split(RECORD_SEP):
        if not chunk.strip():
            continue
        parts = chunk.split(FIELD_SEP, 7)
        if len(parts) < 8:
            continue
        sha, an, ae, at, ct, parents, subject, body = parts
        try:
            commits.append(
                Commit(
                    sha=sha.strip(),
                    author_name=an.strip(),
                    author_email=ae.strip(),
                    author_time=_from_unix(at),
                    commit_time=_from_unix(ct),
                    parents=tuple(p for p in parents.split() if p),
                    subject=subject.strip(),
                    body=body.strip(),
                )
            )
        except (TypeError, ValueError):
            continue
    return commits


def parse_numstat(text: str) -> dict[str, list[FileChange]]:
    """Parse ``git log --numstat --format=%x1e%H`` output."""
    stats: dict[str, list[FileChange]] = {}
    current: str | None = None
    # ``str.splitlines`` also splits on \x1e, which is our record separator,
    # so split on plain newlines only.
    for raw_line in text.split("\n"):
        if not raw_line:
            continue
        if raw_line.startswith(RECORD_SEP):
            current = raw_line[1:].strip()
            if current:
                stats[current] = []
            continue
        if current is None:
            continue
        parts = raw_line.split("\t")
        if len(parts) < 3:
            continue
        added, deleted, path = parts[0], parts[1], "\t".join(parts[2:])
        stats[current].append(
            FileChange(
                path=path,
                insertions=_to_int(added),
                deletions=_to_int(deleted),
            )
        )
    return stats


def _from_unix(value: str):
    from datetime import datetime, timezone

    return datetime.fromtimestamp(float(value), tz=timezone.utc)


def _to_int(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0  # binary files are reported as "-"


def default_cache_dir(repo: GitRepository) -> Path:
    """Cache inside ``.git`` so that it never pollutes the working tree."""
    return repo.path / ".git" / "evoscope-cache"


def cache_file(repo: GitRepository, cache_dir: Path | str | None, with_stats: bool) -> Path:
    base = Path(cache_dir) if cache_dir else default_cache_dir(repo)
    mode = "full" if with_stats else "meta"
    head = repo.head_sha()[:12] or "empty"
    return base / f"{repo.path.name}-{head}-{mode}.jsonl"


def load_commits(
    repo: GitRepository,
    *,
    with_stats: bool = True,
    cache_dir: Path | str | None = None,
    use_cache: bool = True,
    refresh: bool = False,
) -> list[Commit]:
    """Load the full commit history of ``repo`` (oldest commit first)."""
    if repo.is_empty():
        return []

    path = cache_file(repo, cache_dir, with_stats)
    if use_cache and path.exists() and not refresh:
        try:
            return _read_cache(path)
        except (OSError, ValueError):
            pass  # fall through and rebuild

    meta_text = repo.run(
        "log",
        "--no-color",
        "--no-decorate",
        f"--format={META_FORMAT}",
        "HEAD",
    )
    commits = parse_metadata(meta_text)
    if with_stats:
        stats_text = repo.run(
            "log",
            "--no-color",
            "--no-decorate",
            "--numstat",
            "--no-renames",
            f"--format={STATS_FORMAT}",
            "HEAD",
        )
        stats = parse_numstat(stats_text)
        for commit in commits:
            commit.files = stats.get(commit.sha, [])

    commits.sort(key=lambda c: (c.author_time, c.sha))
    if use_cache:
        try:
            _write_cache(path, commits)
        except OSError:
            pass  # a read-only checkout must still work
    return commits


def _read_cache(path: Path) -> list[Commit]:
    commits: list[Commit] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                commits.append(Commit.from_record(json.loads(line)))
    return commits


def _write_cache(path: Path, commits: list[Commit]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            for commit in commits:
                handle.write(json.dumps(commit.to_record(), ensure_ascii=False))
                handle.write("\n")
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
