"""A WPS dry run is a simulation, and must read as one everywhere."""

from collections.abc import Iterator
from unittest.mock import patch

import pytest

from dfs.modules.exploitation.authorization import (
    get_authorization_manager,
    reset_authorization_manager,
)
from dfs.modules.exploitation.results import AccessLevel
from dfs.modules.exploitation.wifi.wps import WpsAttacker, WpsAttackResult
from dfs_headless_cli.actions.registry import ActionDefinition, ActionRegistry

TARGET = "AA:BB:CC:DD:EE:FF"
MODULE = "dfs.modules.exploitation.wifi.wps.subprocess.run"


@pytest.fixture(autouse=True)
def _fresh_authorization_manager() -> Iterator[None]:
    reset_authorization_manager()
    yield
    reset_authorization_manager()


def test_dry_run_is_labelled_and_makes_no_subprocess_call() -> None:
    attacker = WpsAttacker()

    with patch(MODULE, side_effect=AssertionError("dry run must stay offline")):
        result = attacker.attack(TARGET, dry_run=True)

    assert result.success is True
    assert result.dry_run is True
    assert result.metadata["dry_run"] is True
    assert result.to_dict()["dry_run"] is True


def test_dry_run_invents_no_pin_or_password() -> None:
    """A simulation recovers nothing, so it must report no credential."""
    attacker = WpsAttacker()

    with patch(MODULE, side_effect=AssertionError("dry run must stay offline")):
        result = attacker.attack(TARGET, dry_run=True)

    assert result.pin is None
    assert result.password is None
    assert result.to_dict()["pin"] is None
    assert result.to_dict()["password"] is None


def test_dry_run_does_not_map_to_a_live_access_level() -> None:
    attacker = WpsAttacker()
    with patch(MODULE, side_effect=AssertionError("dry run must stay offline")):
        simulated = attacker.attack(TARGET, dry_run=True)

    converted = attacker.to_exploit_result(simulated)

    assert converted.success is True
    assert converted.access_level is AccessLevel.NONE
    assert converted.access_level is not AccessLevel.NETWORK
    assert converted.metadata["dry_run"] is True


def test_a_simulated_dispatch_is_recorded_as_a_simulation() -> None:
    """The audit trail must say "simulation", not leave the dry run unrecorded."""
    registry = ActionRegistry()
    registry.register(
        ActionDefinition(
            id="exploit.run.wifi",
            module_id="exploit",
            module_label="Exploitation",
            label="Wifi",
            handler=lambda _app, _action, _params: {"ok": True},
        )
    )

    result = registry.dispatch(None, "exploit.run.wifi", {"target": TARGET, "dry_run": "true"})

    assert result["ok"] is True
    records = get_authorization_manager().get_audit_trail()
    assert len(records) == 1
    assert records[0].dry_run is True
    assert records[0].to_dict()["dry_run"] is True


def test_a_real_result_still_reports_network_access() -> None:
    attacker = WpsAttacker()
    real = WpsAttackResult(
        target=TARGET,
        success=True,
        pin="12345670",
        password="hunter2",
        method="pixie",
        metadata={"dry_run": False},
    )

    converted = attacker.to_exploit_result(real)

    assert converted.success is True
    assert converted.access_level is AccessLevel.NETWORK
    assert converted.metadata["dry_run"] is False


@pytest.mark.parametrize(
    "success,expected",
    [(True, AccessLevel.NETWORK), (False, AccessLevel.NONE)],
)
def test_failure_never_reports_access(success: bool, expected: AccessLevel) -> None:
    attacker = WpsAttacker()
    converted = attacker.to_exploit_result(
        WpsAttackResult(target=TARGET, success=success, method="pixie")
    )
    assert converted.access_level is expected
