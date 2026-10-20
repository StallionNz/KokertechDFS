"""Contract tests — pin the shapes the GUI depends on.

These tests import from the engine directly (not through the bridge) to
verify that the catalog and callback result contracts are stable. If the
engine changes these shapes, these tests break loudly before the GUI does.

Run from the repository root:
    python -m pytest tests/test_contract.py -v
"""

from __future__ import annotations

import json

import pytest

# ---------------------------------------------------------------------------
# Catalog shape
# ---------------------------------------------------------------------------

# Field kinds the GUI knows how to render (PRD §6.3 / Architecture §6.3)
FIELD_KINDS = {"text", "number", "bool", "choice", "path", "json"}


class TestCatalogShape:
    """Pin the catalog dict shape so drift is caught early."""

    @pytest.fixture(scope="module")
    def catalog(self) -> dict:
        from dfs_headless_cli.tui_callback import build_action_registry

        return build_action_registry().catalog()

    def test_top_level_has_modules(self, catalog: dict) -> None:
        assert "modules" in catalog
        assert isinstance(catalog["modules"], list)

    def test_modules_are_non_empty(self, catalog: dict) -> None:
        assert len(catalog["modules"]) > 0, "Catalog has no modules"

    def test_module_shape(self, catalog: dict) -> None:
        for module in catalog["modules"]:
            assert "id" in module, f"Module missing 'id': {module}"
            assert "label" in module, f"Module missing 'label': {module}"
            assert "actions" in module, f"Module missing 'actions': {module}"
            assert isinstance(module["actions"], list)

    def test_action_shape(self, catalog: dict) -> None:
        for module in catalog["modules"]:
            for action in module["actions"]:
                assert "id" in action, f"Action missing 'id' in {module['id']}"
                assert "label" in action, f"Action missing 'label' in {action['id']}"
                assert "fields" in action, f"Action missing 'fields' in {action['id']}"
                assert isinstance(action["fields"], list)

    def test_field_shape(self, catalog: dict) -> None:
        for module in catalog["modules"]:
            for action in module["actions"]:
                for field in action["fields"]:
                    assert "key" in field, f"Field missing 'key' in {action['id']}"
                    assert "label" in field, f"Field missing 'label' in {action['id']}"
                    assert "kind" in field, f"Field missing 'kind' in {action['id']}"

    def test_field_kinds_are_known(self, catalog: dict) -> None:
        unknown = set()
        for module in catalog["modules"]:
            for action in module["actions"]:
                for field in action["fields"]:
                    if field["kind"] not in FIELD_KINDS:
                        unknown.add(field["kind"])
        assert not unknown, f"Unknown field kinds: {unknown}"

    def test_action_has_requires_device(self, catalog: dict) -> None:
        for module in catalog["modules"]:
            for action in module["actions"]:
                assert "requires_device" in action, (
                    f"Action {action['id']} missing 'requires_device'"
                )

    def test_action_has_confirm(self, catalog: dict) -> None:
        for module in catalog["modules"]:
            for action in module["actions"]:
                assert "confirm" in action, f"Action {action['id']} missing 'confirm'"

    def test_action_has_hidden(self, catalog: dict) -> None:
        for module in catalog["modules"]:
            for action in module["actions"]:
                assert "hidden" in action, f"Action {action['id']} missing 'hidden'"

    def test_catalog_is_json_serializable(self, catalog: dict) -> None:
        """The catalog must survive JSON round-trip (GUI sends it to the TUI)."""
        text = json.dumps(catalog, sort_keys=True)
        roundtrip = json.loads(text)
        assert roundtrip == catalog


# ---------------------------------------------------------------------------
# Callback result shape
# ---------------------------------------------------------------------------

# Keys that the GUI expects in every callback result
RESULT_KEYS = {"ok"}


class TestCallbackResultShape:
    """Pin the result dict shape returned by the callback."""

    @pytest.fixture(scope="module")
    def callback(self):
        from dfs.core.config import load_config
        from dfs_headless_cli.main import AppContext
        from dfs_headless_cli.tui_callback import build_tui_callback

        loaded = load_config()
        app = AppContext(loaded)
        return build_tui_callback(app)

    def test_result_has_ok(self, callback) -> None:
        result = callback("core.health", {})
        assert "ok" in result, f"Result missing 'ok': {result}"

    def test_result_ok_is_bool(self, callback) -> None:
        result = callback("core.health", {})
        assert isinstance(result["ok"], bool)

    def test_result_has_message_or_error(self, callback) -> None:
        result = callback("core.health", {})
        # Must have at least one of message or error
        assert "message" in result or "error" in result, (
            f"Result has neither 'message' nor 'error': {result}"
        )

    def test_result_json_serializable(self, callback) -> None:
        """Every result must survive JSON round-trip."""
        result = callback("core.health", {})
        text = json.dumps(result, sort_keys=True, default=str)
        roundtrip = json.loads(text)
        assert roundtrip["ok"] == result["ok"]

    def test_unsupported_action_returns_error(self, callback) -> None:
        result = callback("nonexistent.action", {})
        assert result["ok"] is False
        assert "error" in result
