"""Bridge integration tests — real engine, headless.

These tests exercise the bridge module against the live engine to verify
that catalog loading, callback creation, and action execution all work
end-to-end through the bridge's deferred-import interface.

Run from the repository root:
    python -m pytest tests/test_bridge.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

# Ensure the kokertechdfs package is importable
_KOKERTECHDFS = Path(__file__).resolve().parent.parent / "kokertechdfs"
if str(_KOKERTECHDFS.parent) not in sys.path:
    sys.path.insert(0, str(_KOKERTECHDFS.parent))

from kokertechdfs.bridge import (
    AppContext,
    load_catalog,
    load_catalog_json,
    make_app_context,
    make_live_callback,
)

# ---------------------------------------------------------------------------

# Catalog loading
# ---------------------------------------------------------------------------


class TestLoadCatalog:
    """Verify load_catalog returns the expected shape from the live engine."""

    def test_returns_dict_with_modules(self) -> None:
        catalog = load_catalog()
        assert isinstance(catalog, dict)
        assert "modules" in catalog
        assert isinstance(catalog["modules"], list)

    def test_modules_have_actions(self) -> None:
        catalog = load_catalog()
        for module in catalog["modules"]:
            assert len(module["actions"]) > 0, f"Module {module['id']} has no actions"

    def test_catalog_json_is_valid(self) -> None:
        text = load_catalog_json()
        data = json.loads(text)
        assert "modules" in data

    def test_no_hidden_by_default(self) -> None:
        catalog = load_catalog()
        for module in catalog["modules"]:
            for action in module["actions"]:
                assert action.get("hidden", False) is False, (
                    f"Hidden action {action['id']} leaked into default catalog"
                )


# ---------------------------------------------------------------------------
# AppContext
# ---------------------------------------------------------------------------


class TestMakeAppContext:
    """Verify make_app_context returns a valid context."""

    def test_returns_app_context(self) -> None:
        ctx = make_app_context()
        assert isinstance(ctx, AppContext)

    def test_has_loaded(self) -> None:
        ctx = make_app_context()
        assert ctx.loaded is not None

    def test_has_log(self) -> None:
        ctx = make_app_context()
        assert ctx.log is not None

    def test_has_adb(self) -> None:
        ctx = make_app_context()
        assert ctx.adb is not None

    def test_has_devices(self) -> None:
        ctx = make_app_context()
        assert ctx.devices is not None


# ---------------------------------------------------------------------------
# Callback creation and execution
# ---------------------------------------------------------------------------


class TestMakeLiveCallback:
    """Verify make_live_callback returns a working callback."""

    def test_returns_callable(self) -> None:
        ctx = make_app_context()
        cb = make_live_callback(ctx)
        assert callable(cb)

    def test_has_catalog_json(self) -> None:
        ctx = make_app_context()
        cb = make_live_callback(ctx)
        assert hasattr(cb, "action_catalog_json")
        data = json.loads(cb.action_catalog_json)
        assert "modules" in data


class TestCallbackExecution:
    """Run real actions through the bridge callback."""

    @pytest.fixture(scope="class")
    @classmethod
    def callback(cls):
        ctx = make_app_context()
        return make_live_callback(ctx)

    def test_core_health(self, callback) -> None:
        """core.health should return ok=True with health data."""
        result = callback("core.health", {})
        assert result["ok"] is True
        assert "message" in result or "data_json" in result

    def test_core_health_has_data(self, callback) -> None:
        """core.health should return structured data."""
        result = callback("core.health", {})
        if "data_json" in result:
            data = json.loads(result["data_json"])
            assert isinstance(data, (dict, list))

    def test_device_list(self, callback) -> None:
        """device.list should return a result (may be empty if no device)."""
        result = callback("device.list", {})
        assert "ok" in result
        # device.list may return ok=True with empty list, or ok=False
        # if ADB is not available — both are valid contract outcomes
        if result["ok"] and "data_json" in result:
            data = json.loads(result["data_json"])
            assert isinstance(data, (list, dict))

    def test_unsupported_action(self, callback) -> None:
        """An unknown action should return ok=False with an error."""
        result = callback("nonexistent.foo", {})
        assert result["ok"] is False
        assert "error" in result

    def test_result_survives_json_roundtrip(self, callback) -> None:
        """Every result must survive JSON serialization."""
        result = callback("core.health", {})
        text = json.dumps(result, default=str)
        roundtrip = json.loads(text)
        assert roundtrip["ok"] == result["ok"]
