"""Contributor concentration, diversity and bus-factor metrics."""

from __future__ import annotations

from collections import Counter
from typing import Iterable

from ..models import AuthorStats, Commit, iter_non_merge
from .statistics import bus_factor, gini, lorenz_points, shares


def author_stats(commits: Iterable[Commit]) -> list[AuthorStats]:
    """Aggregate commits and churn per author identity (e-mail based)."""
    buckets: dict[str, dict] = {}
    for commit in iter_non_merge(commits):
        key = commit.author_key
        entry = buckets.get(key)
        if entry is None:
            entry = {
                "names": Counter(),
                "commits": 0,
                "insertions": 0,
                "deletions": 0,
                "first": commit.author_time,
                "last": commit.author_time,
            }
            buckets[key] = entry
        entry["names"][commit.author_name or key] += 1
        entry["commits"] += 1
        entry["insertions"] += commit.insertions
        entry["deletions"] += commit.deletions
        entry["first"] = min(entry["first"], commit.author_time)
        entry["last"] = max(entry["last"], commit.author_time)

    stats: list[AuthorStats] = []
    for key, entry in buckets.items():
        name = entry["names"].most_common(1)[0][0]
        stats.append(
            AuthorStats(
                key=key,
                name=name,
                commits=entry["commits"],
                insertions=entry["insertions"],
                deletions=entry["deletions"],
                first_commit=entry["first"],
                last_commit=entry["last"],
            )
        )
    stats.sort(key=lambda s: (-s.commits, s.name.lower()))
    return stats


def contributor_summary(commits: Iterable[Commit], top_n: int = 15) -> dict:
    population = list(iter_non_merge(commits))
    stats = author_stats(population)
    counts = [s.commits for s in stats]
    total = sum(counts)

    top_authors = [
        {
            "name": s.name,
            "key": s.key,
            "commits": s.commits,
            "insertions": s.insertions,
            "deletions": s.deletions,
            "share": round(s.commits / total, 4) if total else 0.0,
            "first_commit": s.first_commit.date().isoformat(),
            "last_commit": s.last_commit.date().isoformat(),
            "active_days": s.active_days,
        }
        for s in stats[:top_n]
    ]

    # "New" contributors are authors whose first commit happened in that year.
    new_by_year = Counter(s.first_commit.year for s in stats)
    active_by_year: dict[int, set[str]] = {}
    for commit in population:
        active_by_year.setdefault(commit.author_time.year, set()).add(commit.author_key)

    return {
        "authors": len(stats),
        "gini": round(gini(counts), 4),
        "bus_factor_50": bus_factor(counts, 0.5),
        "bus_factor_80": bus_factor(counts, 0.8),
        "top1_share": shares(counts, 1),
        "top5_share": shares(counts, 5),
        "top10_share": shares(counts, 10),
        "lorenz": lorenz_points(counts),
        "top_authors": top_authors,
        "new_by_year": {str(y): c for y, c in sorted(new_by_year.items())},
        "active_by_year": {str(y): len(v) for y, v in sorted(active_by_year.items())},
    }


def contributor_retention(commits: Iterable[Commit]) -> dict:
    """Share of contributors active in the last two calendar years."""
    population = list(iter_non_merge(commits))
    if not population:
        return {"recent_share": 0.0, "one_shot_share": 0.0}
    stats = author_stats(population)
    last_year = max(c.author_time.year for c in population)
    recent = [s for s in stats if s.last_commit.year >= last_year - 1]
    one_shot = [s for s in stats if s.commits == 1]
    return {
        "recent_share": round(len(recent) / len(stats), 4) if stats else 0.0,
        "one_shot_share": round(len(one_shot) / len(stats), 4) if stats else 0.0,
    }
