"""File churn, hotspot and change-coupling metrics."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from itertools import combinations
from typing import Iterable

from ..models import Commit, FileStats, iter_non_merge
from .statistics import median

MAX_COUPLING_FILES = 30  # ignore huge commits for pair mining (typically merges/refactors)


def file_stats(commits: Iterable[Commit]) -> list[FileStats]:
    buckets: dict[str, dict] = {}
    for commit in iter_non_merge(commits):
        for change in commit.files:
            entry = buckets.get(change.path)
            if entry is None:
                entry = {
                    "commits": 0,
                    "insertions": 0,
                    "deletions": 0,
                    "authors": set(),
                }
                buckets[change.path] = entry
            entry["commits"] += 1
            entry["insertions"] += change.insertions
            entry["deletions"] += change.deletions
            entry["authors"].add(commit.author_key)

    return [
        FileStats(
            path=path,
            commits=entry["commits"],
            insertions=entry["insertions"],
            deletions=entry["deletions"],
            authors=len(entry["authors"]),
        )
        for path, entry in buckets.items()
    ]


def hotspot_score(commits: int, churn: int) -> float:
    """Frequent + large changes rank highest, without letting size dominate."""
    return round(commits * math.log2(1 + max(0, churn)), 2)


def churn_summary(commits: Iterable[Commit], top_n: int = 20) -> dict:
    population = list(iter_non_merge(commits))
    files = file_stats(population)
    total_files = len(files)
    total_churn = sum(f.churn for f in files)
    sorted_files = sorted(files, key=lambda f: (hotspot_score(f.commits, f.churn), f.commits), reverse=True)
    top = sorted_files[:top_n]
    single_touch = sum(1 for f in files if f.commits == 1)

    return {
        "total_files_touched": total_files,
        "total_churn": total_churn,
        "single_touch_ratio": round(single_touch / total_files, 4) if total_files else 0.0,
        "top_files": [
            {
                "path": f.path,
                "commits": f.commits,
                "insertions": f.insertions,
                "deletions": f.deletions,
                "churn": f.churn,
                "authors": f.authors,
                "score": hotspot_score(f.commits, f.churn),
            }
            for f in top
        ],
        "top10_churn_share": round(sum(f.churn for f in sorted_files[:10]) / total_churn, 4)
        if total_churn
        else 0.0,
        "entropy": change_entropy(population),
        "coupling": change_coupling(population),
    }


def change_entropy(commits: Iterable[Commit]) -> dict:
    """Shannon entropy of the per-commit change distribution (Hassan, 2009)."""
    values: list[float] = []
    for commit in iter_non_merge(commits):
        churns = [c.churn for c in commit.files if c.churn > 0]
        total = sum(churns)
        if total <= 0 or len(churns) < 2:
            continue
        entropy = -sum((c / total) * math.log2(c / total) for c in churns)
        values.append(entropy)
    if not values:
        return {"mean": 0.0, "median": 0.0, "max": 0.0, "samples": 0}
    return {
        "mean": round(sum(values) / len(values), 3),
        "median": round(median(values), 3),
        "max": round(max(values), 3),
        "samples": len(values),
    }


def change_coupling(
    commits: Iterable[Commit],
    *,
    min_support: int = 3,
    min_confidence: float = 0.3,
    top_n: int = 15,
) -> list[dict]:
    """Mine pairs of files that are frequently modified in the same commit."""
    population = list(iter_non_merge(commits))
    total = len(population)
    if total == 0:
        return []

    file_commits: Counter[str] = Counter()
    pair_counts: Counter[tuple[str, str]] = Counter()

    for commit in population:
        paths = sorted({c.path for c in commit.files})
        if len(paths) < 2 or len(paths) > MAX_COUPLING_FILES:
            continue
        file_commits.update(paths)
        for a, b in combinations(paths, 2):
            pair_counts[(a, b)] += 1

    results: list[dict] = []
    for (a, b), support in pair_counts.items():
        if support < min_support:
            continue
        confidence = support / file_commits[a] if file_commits[a] else 0.0
        if confidence < min_confidence:
            continue
        expected = (file_commits[a] / total) * (file_commits[b] / total)
        lift = (support / total) / expected if expected > 0 else 0.0
        results.append(
            {
                "a": a,
                "b": b,
                "support": support,
                "confidence": round(confidence, 3),
                "lift": round(lift, 2),
            }
        )

    results.sort(key=lambda r: (r["lift"] * math.log1p(r["support"]), r["support"]), reverse=True)
    return results[:top_n]
