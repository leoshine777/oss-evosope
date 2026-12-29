"""Commit classification and quality indicators."""

from __future__ import annotations

import re
from collections import Counter
from typing import Iterable

from ..models import Commit, iter_non_merge
from .statistics import clamp, median

CONVENTIONAL_RE = re.compile(
    r"^(?P<type>feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)"
    r"(?:\([^)]*\))?!?:\s*",
    re.IGNORECASE,
)

# Keyword fallbacks are intentionally conservative: only the commit subject is
# inspected, and ambiguous words are matched with word boundaries.
PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("revert", re.compile(r"\brevert\b|\brollback\b|回滚|撤销", re.I)),
    (
        "fix",
        re.compile(
            r"\b(fix|fixes|fixed|fixing|bug|bugs|bugfix|hotfix|patch|defect|crash|"
            r"regression|broken|failure|fails|wrong|issue)\b"
            r"|修复|修正|解决(?!方案)|缺陷|故障|报错",
            re.I,
        ),
    ),
    (
        "docs",
        re.compile(
            r"\b(doc|docs|documentation|document|documented|readme|comment|comments|"
            r"docstring|typo|example|examples|tutorial|mention|mentions|describe|"
            r"description|clarify|wording|grammar|spell|spelling|footnote|changelog)\b"
            r"|文档|注释|说明|教程|示例|错别字",
            re.I,
        ),
    ),
    (
        "test",
        re.compile(
            r"\b(test|tests|testing|pytest|unittest|coverage|coveralls|mypy|flake8|"
            r"lint|tox|travis|check)\b|测试|用例|覆盖率",
            re.I,
        ),
    ),
    (
        "refactor",
        re.compile(
            r"\b(refactor|refactoring|restructure|reorganize|cleanup|clean-up|simplify|"
            r"tidy|rename|renamed|move|moved|extract|split|rewrite|replace|remove|"
            r"removed|delete|deleted|drop|dropped|switch|convert|update|updated|"
            r"improve|improved|better|use|using)\b"
            r"|重构|整理|优化结构|重命名|移除|删除|替换|更新|改进",
            re.I,
        ),
    ),
    (
        "feat",
        re.compile(
            r"\b(add|adds|added|adding|implement|implements|support|supports|"
            r"introduce|introduces|new|allow|allows|enable|initial)\b|新增|添加|实现|支持|增加",
            re.I,
        ),
    ),
    ("perf", re.compile(r"\b(perf|performance|speed|optimize|optimise|faster)\b|性能|提速", re.I)),
    (
        "build",
        re.compile(
            r"\b(build|deps|dependency|dependencies|bump|release|version|wheel|"
            r"package|setup|twine|tag)\b|构建|依赖|版本",
            re.I,
        ),
    ),
    ("ci", re.compile(r"\b(ci|workflow|pipeline|github actions|travis|tox)\b|持续集成|流水线", re.I)),
    (
        "chore",
        re.compile(r"\b(chore|cleanup|typo|format|lint|style|ignore|gitignore|license)\b|杂项|格式|忽略", re.I),
    ),
]

TEST_PATH_RE = re.compile(
    r"(^|/)(tests?|testing|spec|specs)(/|$)|(^|/)test_[^/]+$|_test\.[a-z0-9]+$|\.test\.[a-z0-9]+$",
    re.I,
)

DOC_PATH_RE = re.compile(r"(^|/)(docs?|documentation)(/|$)|\.(md|rst|adoc)$|readme", re.I)


def classify_commit(commit: Commit) -> str:
    """Return one of feat/fix/docs/test/refactor/perf/build/ci/chore/style/revert/other."""
    subject = (commit.subject or "").strip()
    match = CONVENTIONAL_RE.match(subject)
    if match:
        return match.group("type").lower()
    for category, pattern in PATTERNS:
        if pattern.search(subject):
            return category
    if subject.lower().startswith(("style", "format", "lint")):
        return "style"
    return "other"


def _is_test_path(path: str) -> bool:
    return bool(TEST_PATH_RE.search(path))


def _is_doc_path(path: str) -> bool:
    return bool(DOC_PATH_RE.search(path))


def is_fix_commit(commit: Commit) -> bool:
    return classify_commit(commit) == "fix"


def quality_summary(commits: Iterable[Commit]) -> dict:
    """Aggregate commit-message and change-size quality indicators."""
    population = list(iter_non_merge(commits))
    total = len(population)
    categories: Counter[str] = Counter()
    conventional = 0
    revert = 0
    test_touch = 0
    doc_touch = 0
    sizes: list[int] = []
    subjects: list[int] = []

    for commit in population:
        category = classify_commit(commit)
        categories[category] += 1
        if CONVENTIONAL_RE.match((commit.subject or "").strip()):
            conventional += 1
        if category == "revert":
            revert += 1
        if any(_is_test_path(f.path) for f in commit.files):
            test_touch += 1
        if any(_is_doc_path(f.path) for f in commit.files):
            doc_touch += 1
        sizes.append(commit.churn)
        subjects.append(len(commit.subject or ""))

    def ratio(value: int) -> float:
        return round(value / total, 4) if total else 0.0

    large = sum(1 for size in sizes if size > 500)
    return {
        "population": total,
        "category_counts": dict(sorted(categories.items(), key=lambda kv: -kv[1])),
        "category_ratios": {k: ratio(v) for k, v in categories.items()},
        "fix_commits": categories.get("fix", 0),
        "fix_ratio": ratio(categories.get("fix", 0)),
        "feat_ratio": ratio(categories.get("feat", 0)),
        "revert_ratio": ratio(categories.get("revert", 0)),
        "conventional_ratio": ratio(conventional),
        "test_touch_ratio": ratio(test_touch),
        "doc_touch_ratio": ratio(doc_touch),
        "avg_churn": round(sum(sizes) / total, 2) if total else 0.0,
        "median_churn": median(sizes),
        "large_commit_ratio": ratio(large),
        "avg_subject_length": round(sum(subjects) / total, 2) if total else 0.0,
    }


def health_score(
    *,
    activity: dict,
    contributors: dict,
    quality: dict,
    tags_recent: int,
) -> dict:
    """Compute a transparent 0--100 health score from five dimensions.

    The score is a heuristic for *relative* comparison between repositories,
    not an absolute judgement.  Every dimension is normalised to 0--100 and
    the weights are documented in the project report.
    """
    recent_commits = int(activity.get("recent_12m_commits", 0))
    # 200 commits in the last year is treated as a fully active project; the
    # scale is deliberately generous because mature projects release in bursts.
    activity_score = clamp(100.0 * recent_commits / 200.0)

    gini = float(contributors.get("gini", 0.0))
    bf = int(contributors.get("bus_factor_50", 0))
    contributor_score = clamp(50.0 * (1.0 - gini) + 50.0 * min(1.0, bf / 4.0))

    # "Maintenance discipline" is measured by testing and documentation
    # culture rather than commit-message conventions (which vary by project).
    test_touch = float(quality.get("test_touch_ratio", 0.0))
    doc_touch = float(quality.get("doc_touch_ratio", 0.0))
    maintenance_score = clamp(
        60.0 * min(1.0, test_touch / 0.40) + 40.0 * min(1.0, doc_touch / 0.20)
    )

    revert = float(quality.get("revert_ratio", 0.0))
    large = float(quality.get("large_commit_ratio", 0.0))
    stability_score = clamp(100.0 - 100.0 * (3.0 * revert + large))

    release_score = clamp(100.0 * tags_recent / 8.0)

    dimensions = [
        {"key": "activity", "name": "活跃度", "score": round(activity_score, 1), "weight": 0.30},
        {
            "key": "contributors",
            "name": "贡献者健康",
            "score": round(contributor_score, 1),
            "weight": 0.25,
        },
        {
            "key": "maintenance",
            "name": "维护规范性",
            "score": round(maintenance_score, 1),
            "weight": 0.15,
        },
        {"key": "stability", "name": "代码稳定性", "score": round(stability_score, 1), "weight": 0.15},
        {"key": "release", "name": "迭代节奏", "score": round(release_score, 1), "weight": 0.15},
    ]
    total = sum(d["score"] * d["weight"] for d in dimensions)
    if total >= 80:
        grade = "A"
    elif total >= 65:
        grade = "B"
    elif total >= 50:
        grade = "C"
    else:
        grade = "D"
    return {
        "score": round(total, 1),
        "grade": grade,
        "dimensions": dimensions,
        "weights": {d["key"]: d["weight"] for d in dimensions},
    }
