"""Activity metrics: volume, cadence, bursts and recent momentum."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from typing import Iterable

from ..models import Commit, MonthlyPoint, iter_non_merge
from .quality import is_fix_commit
from .statistics import linear_slope, median, robust_z_scores


def month_key(moment: datetime | date) -> str:
    return f"{moment.year:04d}-{moment.month:02d}"


def _month_index(key: str) -> int:
    year, month = key.split("-")
    return int(year) * 12 + int(month) - 1


def month_range(start_key: str, end_key: str) -> list[str]:
    start, end = _month_index(start_key), _month_index(end_key)
    return [f"{idx // 12:04d}-{idx % 12 + 1:02d}" for idx in range(start, end + 1)]


def monthly_series(
    commits: Iterable[Commit],
    *,
    start: str | None = None,
    end: str | None = None,
) -> list[MonthlyPoint]:
    """Build a gap-free monthly series (non-merge commits only)."""
    population = list(iter_non_merge(commits))
    buckets: dict[str, MonthlyPoint] = {}
    authors: dict[str, set[str]] = defaultdict(set)

    for commit in population:
        key = month_key(commit.author_time)
        point = buckets.get(key)
        if point is None:
            point = MonthlyPoint(month=key)
            buckets[key] = point
        point.commits += 1
        point.insertions += commit.insertions
        point.deletions += commit.deletions
        authors[key].add(commit.author_key)
        if is_fix_commit(commit):
            point.fix_commits += 1

    if not buckets:
        return []
    start = start or min(buckets)
    end = end or max(buckets)
    series: list[MonthlyPoint] = []
    for key in month_range(start, end):
        point = buckets.get(key) or MonthlyPoint(month=key)
        point.authors = len(authors.get(key, ()))
        series.append(point)
    return series


def activity_summary(commits: Iterable[Commit]) -> dict:
    population = list(iter_non_merge(commits))
    if not population:
        return {
            "population": 0,
            "first_commit": None,
            "last_commit": None,
            "span_days": 0,
            "active_days": 0,
            "months": 0,
            "commits_per_month": 0.0,
            "median_commits_per_month": 0.0,
            "recent_12m_commits": 0,
            "previous_12m_commits": 0,
            "growth_ratio": 0.0,
            "peak_month": None,
            "bursts": [],
            "slope_per_month": 0.0,
            "by_weekday": {},
            "yearly": {},
        }

    first = min(c.author_time for c in population)
    last = max(c.author_time for c in population)
    span_days = max(1, (last.date() - first.date()).days + 1)
    active_days = len({c.author_time.date() for c in population})
    series = monthly_series(population, start=month_key(first), end=month_key(last))
    counts = [p.commits for p in series]
    peak = max(series, key=lambda p: (p.commits, p.month))

    last_index = _month_index(month_key(last))
    recent = sum(p.commits for p in series if _month_index(p.month) > last_index - 12)
    previous = sum(p.commits for p in series if last_index - 24 < _month_index(p.month) <= last_index - 12)

    zs = robust_z_scores(counts)
    med = median(counts)
    bursts = [
        {"month": point.month, "commits": point.commits, "z": round(z, 2)}
        for point, z in zip(series, zs)
        if z >= 3.5 and point.commits >= max(3.0, med * 2)
    ]
    bursts.sort(key=lambda item: -item["z"])

    weekdays = Counter(c.author_time.weekday() for c in population)
    yearly = Counter(c.author_time.year for c in population)

    return {
        "population": len(population),
        "first_commit": first.isoformat(),
        "last_commit": last.isoformat(),
        "span_days": span_days,
        "active_days": active_days,
        "months": len(series),
        "commits_per_month": round(len(population) / len(series), 2) if series else 0.0,
        "median_commits_per_month": round(med, 2),
        "recent_12m_commits": recent,
        "previous_12m_commits": previous,
        "growth_ratio": round((recent - previous) / previous, 4) if previous else 0.0,
        "peak_month": {"month": peak.month, "commits": peak.commits} if series else None,
        "bursts": bursts[:8],
        "slope_per_month": round(linear_slope(list(range(len(counts))), counts), 4),
        "by_weekday": {str(day): weekdays.get(day, 0) for day in range(7)},
        "yearly": {str(year): count for year, count in sorted(yearly.items())},
    }


def tags_in_window(
    tags: list[tuple[str, datetime]], reference: datetime, months: int = 24
) -> int:
    """Count tags created within ``months`` before ``reference``."""
    if not tags:
        return 0
    cutoff = reference.timestamp() - months * 30.44 * 86400
    return sum(1 for _, moment in tags if moment.timestamp() >= cutoff)
