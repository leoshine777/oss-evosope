"""Analysis pipeline: turn a Git repository into one JSON document."""

from __future__ import annotations

import json
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .. import __version__
from ..metrics import (
    activity_summary,
    churn_summary,
    contributor_retention,
    contributor_summary,
    health_score,
    monthly_series,
    quality_summary,
    tags_in_window,
)
from ..mining import GitRepository, load_commits

SCHEMA_VERSION = 1

EXTENSIONS = {
    ".py": "Python",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".jsx": "JavaScript",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".c": "C",
    ".h": "C/C++ Header",
    ".cc": "C++",
    ".cpp": "C++",
    ".hpp": "C++",
    ".rb": "Ruby",
    ".php": "PHP",
    ".swift": "Swift",
    ".scala": "Scala",
    ".m": "Objective-C",
    ".sh": "Shell",
    ".ps1": "PowerShell",
    ".md": "Markdown",
    ".rst": "reStructuredText",
    ".adoc": "AsciiDoc",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".yml": "YAML",
    ".yaml": "YAML",
    ".toml": "TOML",
    ".json": "JSON",
    ".sql": "SQL",
}


def language_breakdown(repo: GitRepository, top_n: int = 8) -> dict:
    """Rough language composition by tracked file count (not by code lines)."""
    out = repo.run_optional("ls-files")
    counts: Counter[str] = Counter()
    for line in (out or "").splitlines():
        path = line.strip()
        if not path:
            continue
        suffix = Path(path).suffix.lower()
        counts[EXTENSIONS.get(suffix, "其他")] += 1
    total = sum(counts.values())
    if total == 0:
        return {"total": 0, "languages": []}
    languages = [
        {"name": name, "files": count, "share": round(count / total, 4)}
        for name, count in counts.most_common(top_n)
    ]
    return {"total": total, "languages": languages}


def analyze_repository(
    path: str | Path,
    *,
    name: str | None = None,
    cache_dir: str | Path | None = None,
    with_stats: bool = True,
    use_cache: bool = True,
) -> dict[str, Any]:
    """Analyse one repository and return a JSON-serialisable dictionary."""
    started = time.perf_counter()
    repo = GitRepository(path)
    info = repo.info(name=name)
    commits = load_commits(
        repo,
        with_stats=with_stats,
        cache_dir=cache_dir,
        use_cache=use_cache,
    )
    tags = repo.list_tags()
    last_moment = info.last_commit_time or datetime.now(tz=timezone.utc)
    recent_tags = tags_in_window(tags, last_moment, months=24)

    monthly = monthly_series(commits)
    activity = activity_summary(commits)
    contributors = contributor_summary(commits)
    contributors["retention"] = contributor_retention(commits)
    churn = churn_summary(commits)
    quality = quality_summary(commits)
    health = health_score(
        activity=activity,
        contributors=contributors,
        quality=quality,
        tags_recent=recent_tags,
    )

    non_merge = sum(1 for c in commits if not c.is_merge)
    span_years = round(activity["span_days"] / 365.25, 2) if activity["span_days"] else 0.0
    overview = {
        "commits_total": len(commits),
        "commits_non_merge": non_merge,
        "merge_commits": len(commits) - non_merge,
        "authors": contributors["authors"],
        "files_tracked": info.tracked_files,
        "files_touched": churn["total_files_touched"],
        "first_commit": info.first_commit_time.isoformat() if info.first_commit_time else None,
        "last_commit": info.last_commit_time.isoformat() if info.last_commit_time else None,
        "span_years": span_years,
        "tags": info.tags,
        "recent_tags_24m": recent_tags,
        "avg_commits_per_year": round(non_merge / span_years, 1) if span_years else 0.0,
        "head": info.head,
        "branch": info.branch,
        "is_shallow": info.is_shallow,
        "with_stats": with_stats,
        "languages": language_breakdown(repo),
    }

    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "tool_version": __version__,
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "repo": info.to_dict(),
        "overview": overview,
        "activity": activity,
        "monthly": [
            {
                "month": point.month,
                "commits": point.commits,
                "insertions": point.insertions,
                "deletions": point.deletions,
                "authors": point.authors,
                "fix_commits": point.fix_commits,
            }
            for point in monthly
        ],
        "contributors": contributors,
        "churn": churn,
        "quality": quality,
        "health": health,
    }
    return result


def save_analysis(result: dict[str, Any], out_dir: str | Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{result['repo']['name']}.json"
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(target)
    return target


def load_analysis(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_analysis_dir(data_dir: str | Path) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for file in sorted(Path(data_dir).glob("*.json")):
        try:
            data = load_analysis(file)
        except (OSError, ValueError):
            continue
        if data.get("schema_version") == SCHEMA_VERSION and "repo" in data:
            results.append(data)
    results.sort(key=lambda r: r["repo"]["name"].lower())
    return results


def compare_analyses(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flatten the key indicators of several analyses into comparison rows."""
    rows: list[dict[str, Any]] = []
    for data in results:
        overview = data["overview"]
        rows.append(
            {
                "name": data["repo"]["name"],
                "commits": overview["commits_non_merge"],
                "authors": overview["authors"],
                "span_years": overview["span_years"],
                "bus_factor": data["contributors"]["bus_factor_50"],
                "gini": data["contributors"]["gini"],
                "fix_ratio": data["quality"]["fix_ratio"],
                "test_touch_ratio": data["quality"]["test_touch_ratio"],
                "recent_12m_commits": data["activity"]["recent_12m_commits"],
                "health": data["health"]["score"],
                "grade": data["health"]["grade"],
            }
        )
    return rows
