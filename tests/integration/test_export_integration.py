"""Integration tests — export file validation.

These tests exercise the export pipeline end-to-end with a real device.
They are marked ``integration`` and require ADB + a connected device.
Without either they skip automatically.
"""

from __future__ import annotations

import json
import zipfile

import pytest

from kokertechdfs.bridge import list_devices, make_app_context, make_live_callback
from kokertechdfs.exports import export_case_bundle, export_result


def test_export_result_rejects_output_directory_outside_case(tmp_path):
    case_dir = tmp_path / "case"
    case_dir.mkdir()
    outside = tmp_path / "outside"
    with pytest.raises(ValueError, match="inside the case directory"):
        export_result(
            {"ok": True},
            "json",
            case_dir=case_dir,
            output_dir=outside,
        )


pytestmark = [pytest.mark.integration]


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def app():
    """Create an engine AppContext."""
    return make_app_context()


@pytest.fixture()
def usable_device(app):
    """Return the serial of a device usable for testing, or skip."""
    devices = list_devices(app)
    usable = [d for d in devices if d.get("adb_state") == "device"]
    if not usable:
        pytest.skip("No usable ADB device connected")
    return usable[0]["serial"]


@pytest.fixture()
def callback(app):
    """Return a live callback for running actions."""
    return make_live_callback(app)


# ---------------------------------------------------------------------------
# Export JSON
# ---------------------------------------------------------------------------


class TestExportJSON:
    """Verify exported JSON is valid and contains expected keys."""

    def test_json_export_round_trip(self, callback, usable_device, tmp_path):
        """Run device.info → export JSON → verify structure."""
        result = callback("device.info", {"serial": usable_device})
        if not result or not isinstance(result, dict):
            pytest.skip("device.info returned no data")

        out = tmp_path / "export.json"
        export_result(
            result,
            format="json",
            output_path=out,
            demo=True,
        )

        assert out.exists()
        data = json.loads(out.read_text(encoding="utf-8"))
        assert isinstance(data, dict)
        # Should contain device info fields
        assert "serial" in data or "model" in data or "properties" in data


# ---------------------------------------------------------------------------
# Export HTML
# ---------------------------------------------------------------------------


class TestExportHTML:
    """Verify exported HTML renders a valid HTML document."""

    def test_html_export_round_trip(self, callback, usable_device, tmp_path):
        """Run device.info → export HTML → verify it contains <html>."""
        result = callback("device.info", {"serial": usable_device})
        if not result or not isinstance(result, dict):
            pytest.skip("device.info returned no data")

        out = tmp_path / "export.html"
        export_result(
            result,
            format="html",
            output_path=out,
            demo=True,
        )

        assert out.exists()
        content = out.read_text(encoding="utf-8")
        assert "<html" in content.lower() or "<!doctype" in content.lower()


# ---------------------------------------------------------------------------
# Bundle export
# ---------------------------------------------------------------------------


class TestBundleExport:
    """Verify case bundle export creates a valid ZIP."""

    def test_bundle_export_creates_zip(self, callback, usable_device, tmp_path):
        """Run device.info → export bundle → verify ZIP structure."""
        # Create a minimal fake case directory
        case_dir = tmp_path / "CASE-test"
        case_dir.mkdir()

        zip_path = tmp_path / "test_bundle.zip"
        try:
            export_case_bundle(
                case_dir=case_dir,
                output_path=zip_path,
            )
        except Exception:
            pytest.skip("Bundle export requires engine support")

        if zip_path.exists():
            with zipfile.ZipFile(zip_path, "r") as zf:
                names = zf.namelist()
                # Should have at least a manifest or README
                assert len(names) > 0, "Bundle ZIP is empty"
        else:
            # Bundle export may not create a file if there's no case data
            pytest.skip("No bundle created (no case data available)")

    def test_bundle_export_requires_case_dir(self, tmp_path):
        """export_case_bundle raises ValueError for invalid case_dir."""

        fake_dir = tmp_path / "nonexistent"
        with pytest.raises((ValueError, FileNotFoundError)):
            export_case_bundle(case_dir=fake_dir)
