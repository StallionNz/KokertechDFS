"""Capability claims come from the catalogue, never from an action's name."""

from dfs_headless_cli.action_capability_catalog import ACTION_CAPABILITIES
from dfs_headless_cli.actions.registry import (
    ActionDefinition,
    ActionRegistry,
    _capability_for_action,
)


def test_uncatalogued_exploit_action_is_not_advertised_as_live() -> None:
    """A new ``exploit.*`` action with no catalogue row claims the least."""
    assert "exploit.run_shell" not in ACTION_CAPABILITIES

    capability = _capability_for_action("exploit.run_shell")

    assert capability is not None
    assert capability.status != "implemented-live"
    assert capability.status == "poc-only"


def test_zeroclick_scan_keeps_poc_only() -> None:
    """A ``.scan.`` prefix must not overwrite the zeroclick classification."""
    capability = _capability_for_action("exploit.scan.zeroclick")

    assert capability is not None
    assert capability.status == "poc-only"


def test_other_scan_actions_stay_dependency_gated() -> None:
    capability = _capability_for_action("exploit.scan.wifi")

    assert capability is not None
    assert capability.status == "dependency-gated"


def test_registry_surfaces_the_conservative_claim() -> None:
    registry = ActionRegistry()
    registry.register_metadata(
        ActionDefinition(
            id="exploit.run_shell",
            module_id="exploit",
            module_label="Exploit",
            label="Run Shell",
            capability=_capability_for_action("exploit.run_shell"),
        )
    )

    definition = registry.get("exploit.run_shell")

    assert definition is not None
    assert definition.capability is not None
    assert definition.capability.status != "implemented-live"


def test_catalogued_action_keeps_the_catalogue_status() -> None:
    action_id, claim = next(
        (action_id, entry)
        for action_id, entry in ACTION_CAPABILITIES.items()
        if not action_id.startswith("exploit.")
    )

    capability = _capability_for_action(action_id)

    assert capability is not None
    assert capability.status == claim["status"]
