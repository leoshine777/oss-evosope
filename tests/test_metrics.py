"""Tests for the metric layer."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone

from evoscope.metrics.activity import activity_summary, monthly_series, tags_in_window
from evoscope.metrics.churn import change_coupling, change_entropy, churn_summary, hotspot_score
from evoscope.metrics.contributors import author_stats, contributor_summary
from evoscope.metrics.quality import classify_commit, health_score, quality_summary
from evoscope.models import Commit, FileChange

BASE = datetime(2024, 1, 15, 10, 0, tzinfo=timezone.utc)


def make_commit(
    sha: str,
    *,
    author: str = "alice",
    month: int = 1,
    year: int = 2024,
    subject: str = "feat: change",
    files: list[tuple[str, int, int]] | None = None,
    parents: tuple[str, ...] = (),
) -> Commit:
    return Commit(
        sha=sha,
        author_name=author.title(),
        author_email=f"{author}@example.com",
        author_time=datetime(year, month, 10, 12, 0, tzinfo=timezone.utc),
        commit_time=datetime(year, month, 10, 12, 0, tzinfo=timezone.utc),
        parents=parents,
        subject=subject,
        files=[FileChange(path, ins, dele) for path, ins, dele in (files or [("src/a.py", 10, 2)])],
    )


class ActivityTests(unittest.TestCase):
    def test_monthly_gap_filling(self):
        commits = [make_commit("a", month=1), make_commit("b", month=3)]
        series = monthly_series(commits)
        self.assertEqual([p.month for p in series], ["2024-01", "2024-02", "2024-03"])
        self.assertEqual([p.commits for p in series], [1, 0, 1])

    def test_summary(self):
        commits = [make_commit("a", month=1), make_commit("b", month=1, author="bob"), make_commit("c", month=2)]
        summary = activity_summary(commits)
        self.assertEqual(summary["population"], 3)
        self.assertEqual(summary["months"], 2)
        self.assertEqual(summary["active_days"], 2)
        self.assertGreater(summary["span_days"], 0)

    def test_merges_are_excluded(self):
        merge = make_commit("m", parents=("a", "b"))
        summary = activity_summary([make_commit("a"), merge])
        self.assertEqual(summary["population"], 1)

    def test_empty(self):
        summary = activity_summary([])
        self.assertEqual(summary["population"], 0)
        self.assertEqual(summary["bursts"], [])

    def test_tags_window(self):
        tags = [
            ("v1", datetime(2024, 1, 1, tzinfo=timezone.utc)),
            ("v2", datetime(2020, 1, 1, tzinfo=timezone.utc)),
        ]
        self.assertEqual(tags_in_window(tags, datetime(2024, 6, 1, tzinfo=timezone.utc), 24), 1)


class ContributorTests(unittest.TestCase):
    def test_author_aggregation(self):
        commits = [
            make_commit("a", author="alice"),
            make_commit("b", author="alice"),
            make_commit("c", author="bob"),
        ]
        stats = author_stats(commits)
        self.assertEqual(stats[0].name, "Alice")
        self.assertEqual(stats[0].commits, 2)
        self.assertEqual(len(stats), 2)

    def test_summary(self):
        commits = [
            make_commit("a", author="alice"),
            make_commit("b", author="alice"),
            make_commit("c", author="bob"),
            make_commit("d", author="carol"),
        ]
        summary = contributor_summary(commits)
        self.assertEqual(summary["authors"], 3)
        self.assertAlmostEqual(summary["top1_share"], 0.5)
        self.assertEqual(summary["bus_factor_50"], 1)
        self.assertGreater(summary["gini"], 0)

    def test_empty(self):
        summary = contributor_summary([])
        self.assertEqual(summary["authors"], 0)
        self.assertEqual(summary["gini"], 0.0)


class ChurnTests(unittest.TestCase):
    def test_coupling(self):
        commits = [
            make_commit("a", files=[("x.py", 1, 0), ("y.py", 1, 0)]),
            make_commit("b", files=[("x.py", 1, 0), ("y.py", 1, 0)]),
            make_commit("c", files=[("x.py", 1, 0), ("y.py", 1, 0)]),
            make_commit("d", files=[("z.py", 1, 0)]),
        ]
        pairs = change_coupling(commits, min_support=3)
        self.assertEqual(len(pairs), 1)
        self.assertEqual({pairs[0]["a"], pairs[0]["b"]}, {"x.py", "y.py"})
        self.assertAlmostEqual(pairs[0]["confidence"], 1.0)

    def test_hotspot_score_monotonic(self):
        self.assertGreater(hotspot_score(10, 100), hotspot_score(5, 100))
        self.assertGreater(hotspot_score(10, 100), hotspot_score(10, 10))

    def test_entropy(self):
        commits = [make_commit("a", files=[("x.py", 5, 0), ("y.py", 5, 0)])]
        entropy = change_entropy(commits)
        self.assertAlmostEqual(entropy["mean"], 1.0, places=3)

    def test_summary(self):
        commits = [make_commit("a", files=[("x.py", 10, 0)]), make_commit("b", files=[("x.py", 5, 5)])]
        summary = churn_summary(commits)
        self.assertEqual(summary["total_files_touched"], 1)
        self.assertEqual(summary["top_files"][0]["path"], "x.py")
        self.assertEqual(summary["top_files"][0]["churn"], 20)


class QualityTests(unittest.TestCase):
    def test_classification(self):
        cases = {
            "feat: add dashboard": "feat",
            "fix(core): handle empty input": "fix",
            "修复登录失败的问题": "fix",
            "docs: update readme": "docs",
            "test: add fixtures": "test",
            "refactor: split module": "refactor",
            "perf: reduce allocations": "perf",
            "chore: bump deps": "chore",
            "revert: revert feat": "revert",
            "random words here": "other",
        }
        for subject, expected in cases.items():
            commit = make_commit("x", subject=subject)
            self.assertEqual(classify_commit(commit), expected, subject)

    def test_quality_summary(self):
        commits = [
            make_commit("a", subject="feat: a", files=[("src/a.py", 10, 0)]),
            make_commit("b", subject="fix: b", files=[("tests/test_b.py", 2, 1)]),
            make_commit("c", subject="docs: c", files=[("README.md", 3, 0)]),
        ]
        summary = quality_summary(commits)
        self.assertEqual(summary["population"], 3)
        self.assertAlmostEqual(summary["fix_ratio"], 1 / 3, places=4)
        self.assertAlmostEqual(summary["test_touch_ratio"], 1 / 3, places=4)
        self.assertAlmostEqual(summary["conventional_ratio"], 1.0, places=4)

    def test_health_score_bounds(self):
        health = health_score(
            activity={"recent_12m_commits": 120},
            contributors={"gini": 0.2, "bus_factor_50": 3},
            quality={"conventional_ratio": 0.8, "test_touch_ratio": 0.5, "revert_ratio": 0.0, "large_commit_ratio": 0.0},
            tags_recent=8,
        )
        self.assertGreaterEqual(health["score"], 0)
        self.assertLessEqual(health["score"], 100)
        self.assertEqual(len(health["dimensions"]), 5)
        self.assertIn(health["grade"], {"A", "B", "C", "D"})

    def test_health_score_floor(self):
        health = health_score(
            activity={"recent_12m_commits": 0},
            contributors={"gini": 1.0, "bus_factor_50": 0},
            quality={"conventional_ratio": 0.0, "test_touch_ratio": 0.0, "revert_ratio": 1.0, "large_commit_ratio": 1.0},
            tags_recent=0,
        )
        self.assertEqual(health["score"], 0.0)
        self.assertEqual(health["grade"], "D")


if __name__ == "__main__":
    unittest.main()
