"""Web layer of OSS-EvoScope."""

from __future__ import annotations

from .app import AnalysisStore, create_app

__all__ = ["AnalysisStore", "create_app"]
