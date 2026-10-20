"""Catalog parity for the security.app_sweep action and multi-line field calls.

Two things are covered here:

* ``security.app_sweep`` is a *dispatchable* action: the handler branch exists,
  the generated field spec matches the Rust catalog entry, and the device/serial
  handling follows the other security actions (the GUI injects the serial).
* Field calls that rustfmt wraps onto multiple lines (closing with a trailing
  comma) still reach ``ACTION_FIELD_SPECS``. They used to be dropped silently,
  which left real catalog fields — ``apk.decompile``'s decompile mode,
  ``report.generate``'s template, ``security.attack_surface``'s artifacts —
  invisible to the GUI form.
"""

from __future__ import annotations

from dfs_headless_cli.action_field_specs import ACTION_DEVICE_FLAGS, ACTION_FIELD_SPECS
from dfs_headless_cli.tui_callback import build_action_registry

APP_SWEEP_FIELDS = (
    "packages",
    "installers",
    "include_store_installed",
    "limit",
    "output",
    "case_dir",
)


def test_app_sweep_action_is_registered_and_dispatchable() -> None:
    registry = build_action_registry()
    action = registry.get("security.app_sweep")

    assert action is not None, "security.app_sweep should be in the action catalog"
    assert action.handler is not None, "security.app_sweep needs a dispatchable handler"
    assert action.requires_device, "a sweep always needs a device"
    assert not action.confirm, "a read-only sweep must not need confirmation"
    assert action.capability is None or action.capability.status == "functional"


def test_app_sweep_fields_match_the_catalog_entry() -> None:
    registry = build_action_registry()
    action = registry.get("security.app_sweep")
    assert action is not None

    assert tuple(field.key for field in action.fields) == APP_SWEEP_FIELDS
    assert (
        tuple(field["key"] for field in ACTION_FIELD_SPECS["security.app_sweep"])
        == APP_SWEEP_FIELDS
    )
    assert ACTION_DEVICE_FLAGS["security.app_sweep"] is True

    by_key = {field.key: field for field in action.fields}
    assert by_key["include_store_installed"].kind == "bool"
    assert by_key["include_store_installed"].default is False
    assert by_key["limit"].kind == "number"
    assert by_key["case_dir"].key == "case_dir"
    # The serial comes from the selected device, so the form never forces it.
    assert "serial" not in by_key
    assert all(not field.required for field in action.fields), (
        "an optional-selection sweep must not hard-require any field"
    )


def test_multiline_catalog_field_calls_reach_the_generated_specs() -> None:
    """rustfmt closes multi-line field calls with a trailing comma; the
    generator must still parse them instead of dropping the field."""
    expected = {
        ("apk.decompile", "mode"): "choice",
        ("report.generate", "template"): "choice",
        ("security.attack_surface", "artifacts"): "text",
        ("security.owasp", "artifacts"): "text",
    }
    for (action_id, key), kind in expected.items():
        fields = {field["key"]: field for field in ACTION_FIELD_SPECS[action_id]}
        assert key in fields, f"{action_id}.{key} should survive generation"
        assert fields[key]["kind"] == kind

    template = {field["key"]: field for field in ACTION_FIELD_SPECS["report.generate"]}["template"]
    assert "executive" in template["choices"]
    mode = {field["key"]: field for field in ACTION_FIELD_SPECS["apk.decompile"]}["mode"]
    assert mode["default"] == "auto"
