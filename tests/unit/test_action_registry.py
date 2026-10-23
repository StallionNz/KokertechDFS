from __future__ import annotations

import inspect
import json

import click
import pytest
from click.testing import CliRunner

from dfs_headless_cli.actions import (
    ActionDefinition,
    ActionRegistry,
    bind_click_commands,
    build_default_registry,
)
from dfs_headless_cli.callback_contract import (
    CALLBACK_DEPENDENCIES,
    required_callback_names,
    validate_action_contracts,
    validate_callback_contract,
)
from dfs_headless_cli.tui_callback import _HANDLERS, build_action_registry, build_tui_callback


class _Cb:
    pass


class _Console:
    def print(self, message: object) -> None:
        click.echo(str(message))

    def print_json(self, message: str) -> None:
        click.echo(message)


def _handler(_app, action, _params, *, cb):
    _ = cb
    if action == "demo.hidden":
        return {"ok": True}
    if action == "demo.visible":
        return {"ok": True}
    return None


def test_action_registry_rejects_duplicate_ids() -> None:
    registry = ActionRegistry()
    definition = ActionDefinition(
        id="demo.visible",
        module_id="demo",
        module_label="Demo",
        label="Visible",
        handler=lambda *_a: {"ok": True},
    )
    registry.register(definition)
    with pytest.raises(ValueError, match="Duplicate action"):
        registry.register(definition)


def test_action_registry_dispatch_and_hidden_catalog() -> None:
    registry = ActionRegistry()
    registry.register_handler_group(_handler, cb=_Cb(), hidden={"demo.hidden"})

    assert registry.dispatch(object(), "demo.visible", {})["ok"] is True
    assert registry.dispatch(object(), "demo.hidden", {})["ok"] is True
    unsupported = registry.dispatch(object(), "missing.action", {})
    assert unsupported["ok"] is False
    assert unsupported["error"] == "Unsupported action: missing.action"
    public_ids = {
        action["id"] for module in registry.catalog()["modules"] for action in module["actions"]
    }
    all_ids = {
        action["id"]
        for module in registry.catalog(include_hidden=True)["modules"]
        for action in module["actions"]
    }
    assert "demo.visible" in public_ids
    assert "demo.hidden" not in public_ids
    assert "demo.hidden" in all_ids


def test_default_tui_action_registry_has_unique_actions() -> None:
    registry = build_default_registry(_HANDLERS, cb=_Cb())
    ids = [action.id for action in registry.actions()]
    assert len(ids) == len(set(ids))
    assert "device.list" in ids
    assert "credentials.pin" in ids
    assert "config.load" in ids


def test_cli_metadata_helpers_resolve_shared_actions() -> None:
    registry = build_action_registry()

    device_list = registry.get_by_cli_path(("device", "list"))
    assert device_list is not None
    assert device_list.id == "device.list"
    assert device_list.cli is not None
    assert device_list.cli.output_adapter == "device-list"

    cli_ids = {action.id for action in registry.cli_actions()}
    assert {"core.health", "core.doctor", "core.features", "device.list"} <= cli_ids
    assert "config.load" not in cli_ids


def test_callback_contract_detects_missing_handler_dependencies() -> None:
    source = """
def handler(_app, _action, _params, *, cb):
    return {"value": cb.present(), "other": cb.missing()}
"""

    class CallbackModule:
        def present(self):
            return True

    tree = __import__("ast").parse(source)
    names = {
        node.attr
        for node in __import__("ast").walk(tree)
        if isinstance(node, __import__("ast").Attribute)
        and isinstance(node.value, __import__("ast").Name)
        and node.value.id == "cb"
    }

    assert names == {"present", "missing"}
    assert validate_callback_contract((lambda *_args, **_kwargs: None,), CallbackModule()) == ()


def test_declarative_callback_dependencies_have_callable_bindings() -> None:
    import dfs_headless_cli.tui_callback as callback_module

    build_tui_callback(object())
    assert CALLBACK_DEPENDENCIES
    assert all(callable(getattr(callback_module, name, None)) for name in CALLBACK_DEPENDENCIES)


def test_every_registered_action_has_a_contract() -> None:
    import dfs_headless_cli.tui_callback as callback_module

    registry = build_action_registry()
    assert validate_action_contracts(registry, callback_module) == ()


def test_default_callback_contract_is_satisfied() -> None:
    import dfs_headless_cli.tui_callback as callback_module

    build_tui_callback(object())
    assert validate_callback_contract(_HANDLERS, callback_module) == ()


def test_tui_callback_catalog_comes_from_same_registry() -> None:
    callback = build_tui_callback(object())
    registry = build_action_registry()

    assert json.loads(callback.action_catalog_json) == registry.catalog()


def test_actions_click_command_uses_shared_catalog(monkeypatch: pytest.MonkeyPatch) -> None:
    from dfs_headless_cli import main

    # ``actions_cmd`` imports the console inside the function so ``--version``
    # stays fast, so the patch target is the output module, not ``main``.
    monkeypatch.setattr("dfs.core.output.console", _Console())

    text_result = CliRunner().invoke(main.actions_cmd, ["--cli-only"])
    assert text_result.exit_code == 0, text_result.output
    assert "device.list -> device list" in text_result.output

    json_result = CliRunner().invoke(main.actions_cmd, ["--format", "json", "--cli-only"])
    assert json_result.exit_code == 0, json_result.output
    payload = json.loads(json_result.output)
    ids = {action["id"] for action in payload["actions"]}
    assert "device.list" in ids
    assert "config.load" not in ids


def test_click_catalog_covers_every_public_leaf_command() -> None:
    from dfs_headless_cli import main

    registry = bind_click_commands(build_action_registry(), main.cli)
    catalog_paths = {
        tuple(action["cli"]["command_path"])
        for action in registry.cli_catalog()["actions"]
        if action.get("cli")
    }
    command_paths: set[tuple[str, ...]] = set()

    def collect(command: click.Command, prefix: tuple[str, ...] = ()) -> None:
        if isinstance(command, click.Group):
            # Lazy subcommands are only in the tree once resolved.
            ctx = click.Context(command)
            for name in command.list_commands(ctx):
                child = command.get_command(ctx, name)
                if child is None or child.hidden:
                    continue
                collect(child, (*prefix, name))
            return
        if prefix:
            command_paths.add(prefix)

    collect(main.cli)

    assert command_paths
    assert command_paths <= catalog_paths
    assert ("actions",) in catalog_paths


def test_handler_group_actions_carry_field_specs() -> None:
    """GUI forms are generated from catalog fields, so every handler action
    that validates engine params must expose them (regression: the Case
    module's Job action rendered an empty Parameters panel while the engine
    still rejected the run with 'Missing required parameter: job_id')."""
    registry = build_action_registry()
    job = registry.get("case.job")
    assert job is not None
    keys = {field.key: field for field in job.fields}
    assert "job_id" in keys
    assert keys["job_id"].required
    # case_dir is injected by the GUI from the active case context.
    assert "case_dir" in keys
    assert not keys["case_dir"].required


def test_injected_keys_are_never_required_and_have_empty_defaults() -> None:
    """The module window injects serial/device/case_id/case_dir via
    params.setdefault, so specs must not require them or ship non-empty
    defaults that would shadow the operator's active case/device."""
    from dfs_headless_cli.action_field_specs import ACTION_FIELD_SPECS

    injected = {"serial", "device", "case_id", "case_dir"}
    for action_id, fields in ACTION_FIELD_SPECS.items():
        for field in fields:
            if field["key"] in injected:
                assert not field["required"], f"{action_id}.{field['key']} must not be required"
                assert field["default"] in ("", None), (
                    f"{action_id}.{field['key']} must not carry a non-empty default"
                )


def test_xor_param_groups_are_not_required() -> None:
    """case.artifact / case.lineage accept artifact_id OR path; the form must
    not hard-require either (the engine explains the choice if both are empty)."""
    registry = build_action_registry()
    for action_id in ("case.artifact", "case.lineage"):
        action = registry.get(action_id)
        assert action is not None
        required = [field.key for field in action.fields if field.required]
        assert required == [], f"{action_id} must not require {required}"


def test_appended_spec_fields_carry_descriptions_and_sensitivity() -> None:
    """Fields appended for engine-required keys missing from the Rust catalog
    get operator-facing descriptions and tri-state sensitivity from the
    generator's APPENDED_FIELD_OVERRIDES table (scripts/gen_field_specs.py),
    and the registry flows both into the catalog payload the GUI renders."""
    from dfs_headless_cli.action_field_specs import ACTION_FIELD_SPECS

    for fields in ACTION_FIELD_SPECS.values():
        for field in fields:
            assert "description" in field
            assert "sensitive" in field

    registry = build_action_registry()
    text = {field.key: field for field in registry.get("config.save").fields}["text"]
    assert text.description == "Full dfs.toml document to write."
    assert text.sensitive is False
    serial = {field.key: field for field in registry.get("security.audit").fields}["serial"]
    assert serial.sensitive is True
    assert serial.required is False  # GUI injects the selected device
    builtin = {field.key: field for field in registry.get("runtime.load_builtin_script").fields}[
        "builtin_script"
    ]
    assert builtin.kind == "choice"
    assert "ssl_bypass" in builtin.choices


def test_artifact_path_fields_are_file_pickers() -> None:
    """The Case module's artifact path fields (case.artifact, case.lineage,
    case.register) are file paths on disk, so the generated specs mark them
    kind="path" and the GUI renders a click-to-browse file picker."""
    from dfs_headless_cli.action_field_specs import ACTION_FIELD_SPECS

    for action_id in ("case.artifact", "case.lineage", "case.register"):
        path_field = next(f for f in ACTION_FIELD_SPECS[action_id] if f["key"] == "path")
        assert path_field["kind"] == "path", f"{action_id}.path must be a file picker"
        assert path_field["label"] == "Artifact path"
        if action_id == "case.register":
            assert path_field["required"]
        else:
            assert not path_field["required"]  # XOR with artifact_id


def test_conditionally_required_operation_params_stay_optional() -> None:
    """exploit.run.usb needs action/output/package only for specific
    operations (intent-inject / backup-extract); the form must not
    hard-require them for every operation."""
    from dfs_headless_cli.action_field_specs import ACTION_FIELD_SPECS

    required = {f["key"] for f in ACTION_FIELD_SPECS["exploit.run.usb"] if f["required"]}
    assert required == {"operation"}


def test_device_and_confirm_flags_come_from_specs() -> None:
    registry = build_action_registry()
    extraction = registry.get("extraction.sms")
    assert extraction is not None and extraction.requires_device
    resume = registry.get("case.resume_job")
    assert resume is not None and resume.confirm


def test_frozen_bytecode_discovery_matches_source_scan() -> None:
    """Frozen builds have no source files, so catalog discovery falls back to
    bytecode.  The bytecode path must find exactly the ``action == "…"``
    comparisons the source regex finds — no more, no less.
    """
    import re

    from dfs_headless_cli.actions.registry import _action_ids_from_bytecode

    for handler in _HANDLERS:
        source_ids = set(re.findall(r'action\s*==\s*"([^"]+)"', inspect.getsource(handler)))
        bytecode_ids = set(_action_ids_from_bytecode(handler.__code__))
        assert bytecode_ids == source_ids, (
            f"{getattr(handler, '__name__', handler)}: "
            f"bytecode-only={sorted(bytecode_ids - source_ids)} "
            f"source-only={sorted(source_ids - bytecode_ids)}"
        )


def test_bytecode_discovery_ignores_non_comparison_constants() -> None:
    """Regression: the historical frozen fallback registered *every* string
    constant matching the action-id pattern, so default output filenames
    (export.json, case_manifest.json, timeline.json, ...) became phantom
    actions with no handler — the GUI showed an Export module whose actions
    all failed with "Unsupported action: export.json".  Only constants
    actually compared against the action parameter may register.
    """
    from dfs_headless_cli.actions.registry import _action_ids_from_bytecode

    def handler(_app, action, _params, *, cb):  # noqa: ANN001, ANN202
        _ = cb
        if action == "demo.real":
            output = _params.get("output") or "export.json"
            return {"manifest": "case_manifest.json", "timeline": "timeline.json", "out": output}
        return None

    ids = _action_ids_from_bytecode(handler.__code__)
    assert ids == ["demo.real"]


def test_bytecode_discovery_handles_empty_and_nested_code() -> None:
    from dfs_headless_cli.actions.registry import _action_ids_from_bytecode

    assert _action_ids_from_bytecode(None) == []

    def outer(action):  # noqa: ANN001, ANN202
        def inner(_app, action, _params, *, cb):  # noqa: ANN001, ANN202
            _ = cb
            return action == "demo.nested"

        return inner

    # The nested handler's own code carries the comparison…
    assert _action_ids_from_bytecode(outer("x").__code__) == ["demo.nested"]
    # …and scanning the enclosing code recurses into it.
    assert _action_ids_from_bytecode(outer.__code__) == ["demo.nested"]


def test_hidden_actions_are_only_exported_when_requested() -> None:
    registry = build_action_registry()

    public_ids = {
        action["id"] for module in registry.catalog()["modules"] for action in module["actions"]
    }
    hidden_ids = {
        action["id"]
        for module in registry.catalog(include_hidden=True)["modules"]
        for action in module["actions"]
    }

    assert "config.load" not in public_ids
    assert "config.load" in hidden_ids
