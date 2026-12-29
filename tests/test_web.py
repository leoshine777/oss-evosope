"""Tests for the Flask dashboard and JSON API."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from evoscope.analysis import analyze_repository, save_analysis
from evoscope.web import create_app

from .support import build_sample_repo


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        base = Path(cls._tmp.name)
        cls.data_dir = base / "analysis"
        cls.repo = build_sample_repo(base / "sample")
        cls.result = analyze_repository(cls.repo, cache_dir=base / "cache")
        save_analysis(cls.result, cls.data_dir)
        cls.app = create_app(cls.data_dir)
        cls.app.config.update(TESTING=True)
        cls.client = cls.app.test_client()

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_index(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("OSS-EvoScope", body)
        self.assertIn("sample", body)

    def test_repo_page(self):
        response = self.client.get("/repo/sample")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("综合健康度", body)
        self.assertIn("贡献者集中度", body)

    def test_compare_page(self):
        response = self.client.get("/compare")
        self.assertEqual(response.status_code, 200)
        self.assertIn("横向对比", response.get_data(as_text=True))

    def test_api_repos(self):
        response = self.client.get("/api/repos")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["repos"][0]["name"], "sample")

    def test_api_repo(self):
        response = self.client.get("/api/repo/sample")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        for key in ("overview", "activity", "contributors", "churn", "quality", "health", "monthly"):
            self.assertIn(key, payload)

    def test_api_section(self):
        response = self.client.get("/api/repo/sample/contributors")
        self.assertEqual(response.status_code, 200)
        self.assertIn("bus_factor_50", response.get_json())

    def test_api_unknown_section(self):
        response = self.client.get("/api/repo/sample/unknown")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["error"], "unknown_section")

    def test_api_unknown_repo(self):
        response = self.client.get("/api/repo/nope")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["error"], "not_found")

    def test_html_404(self):
        response = self.client.get("/repo/nope")
        self.assertEqual(response.status_code, 404)
        self.assertIn("页面不存在", response.get_data(as_text=True))

    def test_healthz(self):
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")

    def test_store_picks_up_new_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            data_dir = base / "analysis"
            save_analysis(self.result, data_dir)
            repo = build_sample_repo(base / "second")
            save_analysis(analyze_repository(repo, cache_dir=base / "cache"), data_dir)
            app = create_app(data_dir)
            client = app.test_client()
            payload = client.get("/api/repos").get_json()
            self.assertEqual(payload["count"], 2)


if __name__ == "__main__":
    unittest.main()
