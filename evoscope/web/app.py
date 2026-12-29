"""Flask application serving the OSS-EvoScope dashboard and JSON API."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from flask import Flask, abort, jsonify, render_template, request

from ..analysis import compare_analyses, load_analysis_dir

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "analysis"


class AnalysisStore:
    """Lazy, mtime-aware cache over the analysis JSON directory."""

    def __init__(self, data_dir: str | Path) -> None:
        self.data_dir = Path(data_dir)
        self._signature: tuple[tuple[str, float], ...] = ()
        self._items: dict[str, dict[str, Any]] = {}

    def _scan_signature(self) -> tuple[tuple[str, float], ...]:
        if not self.data_dir.exists():
            return ()
        return tuple(
            sorted(
                (p.name, p.stat().st_mtime)
                for p in self.data_dir.glob("*.json")
                if p.is_file()
            )
        )

    def reload(self, force: bool = False) -> None:
        signature = self._scan_signature()
        if not force and signature == self._signature:
            return
        items = {}
        for data in load_analysis_dir(self.data_dir):
            items[data["repo"]["name"]] = data
        self._items = items
        self._signature = signature

    @property
    def items(self) -> dict[str, dict[str, Any]]:
        self.reload()
        return self._items

    def get(self, name: str) -> dict[str, Any] | None:
        return self.items.get(name)

    def summaries(self) -> list[dict[str, Any]]:
        cards = []
        for name, data in sorted(self.items.items(), key=lambda kv: kv[0].lower()):
            overview = data["overview"]
            languages = overview.get("languages", {}).get("languages", [])
            primary = next(
                (item["name"] for item in languages if item["name"] != "其他"),
                languages[0]["name"] if languages else "—",
            )
            cards.append(
                {
                    "name": name,
                    "health": data["health"]["score"],
                    "grade": data["health"]["grade"],
                    "commits": overview["commits_non_merge"],
                    "authors": overview["authors"],
                    "files": overview["files_tracked"],
                    "span_years": overview["span_years"],
                    "last_commit": (overview.get("last_commit") or "")[:10],
                    "language": primary,
                    "recent_12m": data["activity"]["recent_12m_commits"],
                }
            )
        return cards


def create_app(data_dir: str | Path | None = None) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config["DATA_DIR"] = str(
        data_dir or os.environ.get("EVOSCOPE_DATA") or DEFAULT_DATA_DIR
    )
    store = AnalysisStore(app.config["DATA_DIR"])
    app.extensions["evoscope_store"] = store

    @app.context_processor
    def inject_globals() -> dict[str, Any]:
        return {"repo_count": len(store.items)}

    @app.template_filter("pct")
    def pct(value: float, digits: int = 1) -> str:
        try:
            return f"{float(value) * 100:.{digits}f}%"
        except (TypeError, ValueError):
            return "—"

    @app.template_filter("num")
    def num(value: float) -> str:
        try:
            return f"{int(value):,}"
        except (TypeError, ValueError):
            return str(value)

    @app.get("/")
    def index():
        return render_template(
            "index.html",
            cards=store.summaries(),
            active="overview",
            data_dir=app.config["DATA_DIR"],
        )

    @app.get("/repo/<name>")
    def repo_detail(name: str):
        data = store.get(name)
        if data is None:
            abort(404, description=f"未找到仓库 {name}")
        return render_template(
            "repo.html",
            repo=data,
            active="repo",
            compare_rows=compare_analyses(list(store.items.values())),
        )

    @app.get("/compare")
    def compare_page():
        rows = compare_analyses(list(store.items.values()))
        return render_template("compare.html", rows=rows, active="compare")

    @app.get("/api/repos")
    def api_repos():
        return jsonify({"repos": store.summaries(), "count": len(store.items)})

    @app.get("/api/repo/<name>")
    def api_repo(name: str):
        data = store.get(name)
        if data is None:
            return jsonify({"error": "not_found", "name": name}), 404
        return jsonify(data)

    @app.get("/api/repo/<name>/<section>")
    def api_repo_section(name: str, section: str):
        data = store.get(name)
        if data is None:
            return jsonify({"error": "not_found", "name": name}), 404
        allowed = {"overview", "activity", "monthly", "contributors", "churn", "quality", "health"}
        if section not in allowed:
            return jsonify({"error": "unknown_section", "section": section}), 404
        return jsonify(data[section])

    @app.get("/api/compare")
    def api_compare():
        rows = compare_analyses(list(store.items.values()))
        return jsonify({"rows": rows, "count": len(rows)})

    @app.get("/healthz")
    def healthz():
        store.reload()
        return jsonify({"status": "ok", "repos": len(store.items)})

    @app.errorhandler(404)
    def not_found(error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "not_found", "path": request.path}), 404
        return render_template("404.html", message=getattr(error, "description", "页面不存在")), 404

    return app
