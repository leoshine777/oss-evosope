"""Tests for Git access and history parsing."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from evoscope.mining import GitRepository, NotARepositoryError, load_commits
from evoscope.mining.history import parse_metadata, parse_numstat

from .support import build_sample_repo, init_repo


class ParseMetadataTests(unittest.TestCase):
    def test_single_commit(self):
        text = (
            "\x1e" + "a" * 40 + "\x1fAlice\x1falice@example.com"
            "\x1f1700000000\x1f1700000100\x1f" + "b" * 40 + "\x1ffeat: add\x1fBody line"
        )
        commits = parse_metadata(text)
        self.assertEqual(len(commits), 1)
        commit = commits[0]
        self.assertEqual(commit.author_name, "Alice")
        self.assertEqual(commit.author_email, "alice@example.com")
        self.assertEqual(commit.parents, ("b" * 40,))
        self.assertEqual(commit.subject, "feat: add")
        self.assertEqual(commit.body, "Body line")
        self.assertFalse(commit.is_merge)

    def test_multiple_and_merge(self):
        text = (
            "\x1e" + "a" * 40 + "\x1fA\x1fa@x\x1f1700000000\x1f1700000000\x1fone two\x1fmerge\x1f"
            "\x1e" + "b" * 40 + "\x1fB\x1fb@x\x1f1700000200\x1f1700000200\x1fone\x1fchange\x1f"
        )
        commits = parse_metadata(text)
        self.assertEqual(len(commits), 2)
        self.assertTrue(commits[0].is_merge)
        self.assertEqual(commits[0].parents, ("one", "two"))

    def test_invalid_chunk_is_skipped(self):
        self.assertEqual(parse_metadata("\x1egarbage"), [])


class ParseNumstatTests(unittest.TestCase):
    def test_files_and_binary(self):
        text = (
            "\x1e" + "a" * 40 + "\n\n"
            "10\t2\tsrc/app.py\n"
            "-\t-\tassets/logo.png\n"
            "\x1e" + "b" * 40 + "\n\n"
            "0\t5\tdocs/readme.md\n"
        )
        stats = parse_numstat(text)
        self.assertEqual(len(stats["a" * 40]), 2)
        self.assertEqual(stats["a" * 40][0].insertions, 10)
        self.assertEqual(stats["a" * 40][1].insertions, 0)
        self.assertEqual(stats["b" * 40][0].deletions, 5)

    def test_empty(self):
        self.assertEqual(parse_numstat(""), {})


class GitRepositoryTests(unittest.TestCase):
    def test_info_and_tags(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_path = build_sample_repo(Path(tmp) / "sample")
            repo = GitRepository(repo_path)
            info = repo.info()
            self.assertEqual(info.name, "sample")
            self.assertEqual(info.commit_count, 5)
            self.assertEqual(info.tags, 1)
            self.assertEqual(info.branch, "main")
            self.assertFalse(info.is_shallow)
            self.assertGreaterEqual(info.tracked_files, 4)
            tags = repo.list_tags()
            self.assertEqual(len(tags), 1)
            self.assertEqual(tags[0][0], "v1.0.0")

    def test_not_a_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(NotARepositoryError):
                GitRepository(Path(tmp) / "missing")

    def test_empty_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = init_repo(Path(tmp) / "empty")
            repo = GitRepository(path)
            self.assertTrue(repo.is_empty())
            self.assertEqual(repo.commit_count(), 0)
            self.assertEqual(load_commits(repo), [])
            info = repo.info()
            self.assertEqual(info.commit_count, 0)
            self.assertIsNone(info.first_commit_time)


class LoadCommitsTests(unittest.TestCase):
    def test_sample_history_and_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = build_sample_repo(Path(tmp) / "sample")
            repo = GitRepository(path)
            commits = load_commits(repo, use_cache=False)
            self.assertEqual(len(commits), 5)
            self.assertEqual(commits[0].subject, "feat: bootstrap application")
            self.assertEqual(commits[-1].subject, "feat: add helper")
            self.assertTrue(any(f.path == "src/app.py" for f in commits[0].files))
            self.assertGreater(commits[0].insertions, 0)

    def test_cache_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = build_sample_repo(Path(tmp) / "sample")
            cache = Path(tmp) / "cache"
            repo = GitRepository(path)
            first = load_commits(repo, cache_dir=cache)
            second = load_commits(repo, cache_dir=cache)
            self.assertEqual([c.sha for c in first], [c.sha for c in second])
            self.assertEqual([c.churn for c in first], [c.churn for c in second])
            cached_files = list(cache.glob("*.jsonl"))
            self.assertEqual(len(cached_files), 1)

    def test_refresh_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = build_sample_repo(Path(tmp) / "sample")
            cache = Path(tmp) / "cache"
            repo = GitRepository(path)
            load_commits(repo, cache_dir=cache)
            refreshed = load_commits(repo, cache_dir=cache, refresh=True)
            self.assertEqual(len(refreshed), 5)


if __name__ == "__main__":
    unittest.main()
