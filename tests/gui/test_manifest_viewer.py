"""Tests for the Case Manifest Viewer dialog."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kokertechdfs.ui.manifest_viewer import ManifestViewerDialog, _status_color, _truncate

# Marks the whole module, so a class added without its own decorator is still
# deselected by `-m "not gui"` (test_manifest_viewer.py had exactly that gap).
pytestmark = pytest.mark.gui

# -- Helpers ---------------------------------------------------------------


def _make_manifest(
    root: Path,
    case_id: str = "CASE-TEST",
    title: str = "Test Case",
    examiner: str = "Agent",
    artifacts: list | None = None,
    jobs: list | None = None,
) -> Path:
    """Create a case workspace with a manifest on disk."""
    case_dir = root / case_id
    case_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema_version": 1,
        "case_id": case_id,
        "title": title,
        "examiner": examiner,
        "notes": "Test notes",
        "created_at_utc": "2026-08-25T10:00:00Z",
        "updated_at_utc": "2026-08-25T11:00:00Z",
        "workspace_root": str(case_dir),
        "target_serials": ["emulator-5554"],
        "artifacts": artifacts or [],
        "jobs": jobs or [],
        "runtime_sessions": [],
    }
    (case_dir / "case_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return case_dir


# -- Unit tests for helpers ------------------------------------------------


@pytest.mark.gui
class TestHelpers:
    def test_truncate_short(self) -> None:
        assert _truncate("abc", 10) == "abc"

    def test_truncate_long(self) -> None:
        result = _truncate("abcdefghijklmnop", 10)
        assert len(result) == 10
        assert result.endswith("\u2026")

    def test_status_colors(self) -> None:
        assert _status_color("verified") != _status_color("missing")
        assert _status_color("unknown") is not None


# -- Dialog tests ----------------------------------------------------------


@pytest.mark.gui
class TestManifestViewerMetadata:
    """Test the metadata tab."""

    def test_dialog_shows_case_id(self, qapp, tmp_path: Path) -> None:
        case_dir = _make_manifest(tmp_path, case_id="CASE-ABC")
        dlg = ManifestViewerDialog(case_dir=case_dir)
        assert (
            "CASE-ABC" in dlg.windowTitle()
            or "CASE-ABC"
            in dlg.findChild(__import__("PySide6.QtWidgets", fromlist=["QLabel"]).QLabel).text()
        )

    def test_metadata_table_has_fields(self, qapp, tmp_path: Path) -> None:
        case_dir = _make_manifest(tmp_path, title="Alpha Case")
        dlg = ManifestViewerDialog(case_dir=case_dir)
        # The metadata tab should have a table with Field/Value columns
        from PySide6.QtWidgets import QTabWidget

        tabs = dlg.findChild(QTabWidget)
        assert tabs is not None
        assert tabs.count() >= 4  # Metadata, Artifacts, Jobs, Integrity

    def test_missing_manifest_handled(self, qapp, tmp_path: Path) -> None:
        """Dialog doesn't crash when manifest is missing."""
        case_dir = tmp_path / "EMPTY"
        case_dir.mkdir()
        dlg = ManifestViewerDialog(case_dir=case_dir)
        assert dlg._manifest == {}


@pytest.mark.gui
class TestManifestViewerArtifacts:
    """Test the artifacts tab."""

    def test_artifact_table_populated(self, qapp, tmp_path: Path) -> None:
        artifacts = [
            {
                "artifact_id": "artifact-001",
                "category": "evidence",
                "source_command": "device.info",
                "sha256": "abc123",
                "size_bytes": 1024,
                "created_at_utc": "2026-08-25T10:00:00Z",
                "device_serial": "emulator-5554",
                "description": "Collected device identity payload.",
            },
            {
                "artifact_id": "artifact-002",
                "category": "log",
                "source_command": "core.health",
                "sha256": "def456",
                "size_bytes": 2048,
                "created_at_utc": "2026-08-25T10:01:00Z",
                "device_serial": None,
            },
        ]
        case_dir = _make_manifest(tmp_path, artifacts=artifacts)
        dlg = ManifestViewerDialog(case_dir=case_dir)
        assert len(dlg._all_artifacts) == 2
        assert dlg._artifact_table.columnCount() == 7
        # Description column (index 2) shows the value when present.
        assert dlg._artifact_table.item(0, 2).text() == "Collected device identity payload."
        assert dlg._artifact_table.item(1, 2).text() == ""

    def test_artifact_search_filters(self, qapp, tmp_path: Path) -> None:
        artifacts = [
            {
                "artifact_id": "artifact-001",
                "category": "evidence",
                "source_command": "device.info",
                "sha256": "abc",
                "size_bytes": 100,
                "created_at_utc": "2026-08-25T10:00:00Z",
                "description": "Collected device identity payload.",
            },
            {
                "artifact_id": "artifact-002",
                "category": "log",
                "source_command": "core.health",
                "sha256": "def",
                "size_bytes": 200,
                "created_at_utc": "2026-08-25T10:01:00Z",
            },
        ]
        case_dir = _make_manifest(tmp_path, artifacts=artifacts)
        dlg = ManifestViewerDialog(case_dir=case_dir)

        # Filter by search
        dlg._artifact_search.setText("evidence")
        dlg._filter_artifacts()
        assert dlg._artifact_table.rowCount() == 1

        # Description text is searchable too.
        dlg._artifact_search.setText("identity")
        dlg._filter_artifacts()
        assert dlg._artifact_table.rowCount() == 1

    def test_category_filter(self, qapp, tmp_path: Path) -> None:
        artifacts = [
            {
                "artifact_id": "a-001",
                "category": "evidence",
                "source_command": "x",
                "sha256": "abc",
                "size_bytes": 100,
                "created_at_utc": "",
            },
            {
                "artifact_id": "a-002",
                "category": "log",
                "source_command": "y",
                "sha256": "def",
                "size_bytes": 200,
                "created_at_utc": "",
            },
            {
                "artifact_id": "a-003",
                "category": "evidence",
                "source_command": "z",
                "sha256": "ghi",
                "size_bytes": 300,
                "created_at_utc": "",
            },
        ]
        case_dir = _make_manifest(tmp_path, artifacts=artifacts)
        dlg = ManifestViewerDialog(case_dir=case_dir)

        # Filter by category
        dlg._artifact_category_filter.setCurrentText("evidence")
        dlg._filter_artifacts()
        assert dlg._artifact_table.rowCount() == 2


@pytest.mark.gui
class TestManifestViewerJobs:
    """Test the jobs tab."""

    def test_jobs_populated(self, qapp, tmp_path: Path) -> None:
        jobs = [
            {
                "job_id": "job-001",
                "action_id": "device.info",
                "status": "completed",
                "device_serial": "emulator-5554",
                "created_at_utc": "2026-08-25T10:00:00Z",
                "steps": [{"step_id": "s1"}],
            },
        ]
        case_dir = _make_manifest(tmp_path, jobs=jobs)
        dlg = ManifestViewerDialog(case_dir=case_dir)
        # The jobs tab should exist and the manifest should have jobs
        assert len(dlg._manifest.get("jobs", [])) == 1

    def test_empty_jobs(self, qapp, tmp_path: Path) -> None:
        case_dir = _make_manifest(tmp_path)
        dlg = ManifestViewerDialog(case_dir=case_dir)
        assert len(dlg._manifest.get("jobs", [])) == 0


@pytest.mark.gui
class TestManifestViewerIntegrity:
    """Test the integrity tab."""

    def test_integrity_loaded(self, qapp, tmp_path: Path) -> None:
        case_dir = _make_manifest(tmp_path)
        dlg = ManifestViewerDialog(case_dir=case_dir)
        # The report is computed on a worker, so join it before reading the tab:
        # asserting on the pre-delivery default would pass while proving nothing.
        assert dlg._integrity_thread is not None
        dlg._integrity_thread.join(timeout=5)
        dlg._deliver_integrity()
        assert dlg._integrity_state == "ok"
        assert isinstance(dlg._integrity, dict)

    def test_integrity_summary_present(self, qapp, tmp_path: Path) -> None:
        case_dir = _make_manifest(tmp_path)
        dlg = ManifestViewerDialog(case_dir=case_dir)
        assert dlg._integrity_thread is not None
        dlg._integrity_thread.join(timeout=5)
        dlg._deliver_integrity()
        summary = dlg._integrity.get("summary", {})
        # Empty case should have 0 artifacts
        assert summary.get("artifact_count", 0) == 0


@pytest.mark.gui
class TestManifestViewerEmptyStates:
    """Test empty-state handling for artifacts and jobs."""

    def test_empty_artifacts_shows_placeholder(self, qapp, tmp_path: Path) -> None:
        case_dir = _make_manifest(tmp_path)
        dlg = ManifestViewerDialog(case_dir=case_dir)
        assert not dlg._artifact_empty_label.isHidden()
        assert dlg._artifact_table.isHidden()

    def test_filter_no_match_shows_no_match_message(self, qapp, tmp_path: Path) -> None:
        artifacts = [
            {
                "artifact_id": "a-001",
                "category": "evidence",
                "source_command": "x",
                "sha256": "abc",
                "size_bytes": 100,
                "created_at_utc": "",
            },
        ]
        case_dir = _make_manifest(tmp_path, artifacts=artifacts)
        dlg = ManifestViewerDialog(case_dir=case_dir)
        assert not dlg._artifact_table.isHidden()
        # Filter that matches nothing
        dlg._artifact_search.setText("zzz_nonexistent")
        dlg._filter_artifacts()
        assert dlg._artifact_table.rowCount() == 0
        assert "No artifacts match" in dlg._artifact_count_label.text()

    def test_artifacts_visible_when_populated(self, qapp, tmp_path: Path) -> None:
        artifacts = [
            {
                "artifact_id": "a-001",
                "category": "evidence",
                "source_command": "x",
                "sha256": "abc",
                "size_bytes": 100,
                "created_at_utc": "",
            },
        ]
        case_dir = _make_manifest(tmp_path, artifacts=artifacts)
        dlg = ManifestViewerDialog(case_dir=case_dir)
        assert not dlg._artifact_table.isHidden()
        assert dlg._artifact_empty_label.isHidden()


class TestManifestViewerAccessibility:
    """Test accessible names on major controls."""

    def test_accessible_names_present(self, qapp, tmp_path: Path) -> None:
        case_dir = _make_manifest(tmp_path)
        dlg = ManifestViewerDialog(case_dir=case_dir)
        assert dlg._artifact_search.accessibleName() == "Artifact search filter"
        assert dlg._artifact_category_filter.accessibleName() == "Category filter"
        assert dlg._artifact_table.accessibleName() == "Artifact list"
        from PySide6.QtWidgets import QPushButton

        export_btn = dlg.findChild(QPushButton, "exportManifestButton")
        assert export_btn is not None
        assert export_btn.accessibleName() == "Export manifest as JSON"
        close_btn = dlg.findChild(QPushButton, "closeManifestButton")
        assert close_btn is not None
        assert close_btn.accessibleName() == "Close manifest viewer"
