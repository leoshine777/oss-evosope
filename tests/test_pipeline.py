"""Tests for the end-to-end analysis pipeline."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from evoscope.analysis import (
    analyze_repository,
    compare_analyses,
    load_analysis,
    load_analysis_dir,
    save_analysis,
)

from .support import build_sample_repo, init_repo


class PipelineTests(unittest.TestCase):
    def test_analyze_sample_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = build_sample_repo(Path(tmp) / "sample")
            result = analyze_repository(path, cache_dir=Path(tmp) / "cache")
            self.assertEqual(result["schema_version"], 1)
            self.assertEqual(result["repo"]["name"], "sample")
            self.assertEqual(result["overview"]["commits_non_merge"], 5)
            self.assertEqual(result["overview"]["authors"], 3)
            self.assertGreater(result["overview"]["tags"], 0)
            self.assertGreater(result["churn"]["total_churn"], 0)
            self.assertEqual(
                sorted(result["quality"]["category_counts"]),
                ["docs", "feat", "fix", "test"],
            )
            self.assertIn(result["health"]["grade"], {"A", "B", "C", "D"})
            self.assertGreater(len(result["monthly"]), 0)

    def test_empty_repository_does_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = init_repo(Path(tmp) / "empty")
            result = analyze_repository(path)
            self.assertEqual(result["overview"]["commits_non_merge"], 0)
            self.assertEqual(result["contributors"]["authors"], 0)
            self.assertEqual(result["health"]["grade"], "D")
            self.assertEqual(result["monthly"], [])

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = build_sample_repo(Path(tmp) / "sample")
            result = analyze_repository(path, cache_dir=Path(tmp) / "cache")
            out = Path(tmp) / "out"
            target = save_analysis(result, out)
            self.assertTrue(target.exists())
            loaded = load_analysis(target)
            self.assertEqual(loaded["repo"]["name"], "sample")
            self.assertEqual(load_analysis_dir(out)[0]["repo"]["name"], "sample")
            json.dumps(loaded)  # must stay JSON-serialisable

    def test_compare(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = analyze_repository(build_sample_repo(Path(tmp) / "sample"))
            other = analyze_repository(build_sample_repo(Path(tmp) / "other"))
            rows = compare_analyses([sample, other])
            self.assertEqual(len(rows), 2)
            self.assertEqual(set(rows[0]), {
                "name", "commits", "authors", "span_years", "bus_factor", "gini",
                "fix_ratio", "test_touch_ratio", "recent_12m_commits", "health", "grade",
            })

    def test_meta_only_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = build_sample_repo(Path(tmp) / "sample")
            result = analyze_repository(path, with_stats=False, use_cache=False)
            self.assertFalse(result["overview"]["with_stats"])
            self.assertEqual(result["churn"]["total_churn"], 0)


if __name__ == "__main__":
    unittest.main()
