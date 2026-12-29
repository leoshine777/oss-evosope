"""Tests for the command line interface."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from evoscope.cli import build_parser, main

from .support import build_sample_repo


class CliTests(unittest.TestCase):
    def test_parser_requires_command(self):
        parser = build_parser()
        with self.assertRaises(SystemExit):
            parser.parse_args([])

    def test_scan_and_compare(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = build_sample_repo(Path(tmp) / "sample")
            out = Path(tmp) / "analysis"
            with contextlib.redirect_stdout(io.StringIO()):
                code = main(["scan", "--repo", str(repo), "--out", str(out)])
            self.assertEqual(code, 0)
            self.assertTrue((out / "sample.json").exists())

            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = main(["compare", "--data", str(out), "--format", "json"])
            self.assertEqual(code, 0)
            rows = json.loads(buffer.getvalue())
            self.assertEqual(rows[0]["name"], "sample")

    def test_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repos"
            root.mkdir()
            build_sample_repo(root / "one")
            build_sample_repo(root / "two")
            out = Path(tmp) / "analysis"
            with contextlib.redirect_stdout(io.StringIO()):
                code = main(["batch", "--repos-dir", str(root), "--out", str(out)])
            self.assertEqual(code, 0)
            self.assertEqual(len(list(out.glob("*.json"))), 2)

    def test_compare_missing_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
                code = main(["compare", "--data", str(Path(tmp) / "none")])
            self.assertEqual(code, 1)
            self.assertIn("没有可用分析结果", stderr.getvalue())

    def test_scan_bad_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
                code = main(["scan", "--repo", str(Path(tmp) / "nope")])
            self.assertEqual(code, 1)
            self.assertIn("错误", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
