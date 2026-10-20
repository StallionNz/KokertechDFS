"""Behavioral tests for export orchestration failure handling."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from kokertechdfs.ui.export_orchestrator import ExportOrchestrator

pytestmark = pytest.mark.gui


class _ResultView:
    def __init__(self) -> None:
        self.banners: list[tuple[str, str]] = []

    def show_banner(self, message: str, color: str) -> None:
        self.banners.append((message, color))


def test_invalid_action_result_is_reported(qapp) -> None:
    view = _ResultView()
    orchestrator = ExportOrchestrator({"id": "core"}, view)

    with patch("kokertechdfs.ui.export_orchestrator.ExportOrchestrator.parent", return_value=None):
        orchestrator.export_result("json", None)  # type: ignore[arg-type]

    assert view.banners == [("Export failed: action result is invalid.", "#ff0040")]
