"""The keystore artifact must carry what the inventory could not read.

``KeystoreInventory`` gained ``status`` and ``acquisition_errors`` so a database
that could not be parsed is not reported as a device with no keys. The CLI
workflow is what writes that inventory into the case, and it carried neither the
status nor the key entries at all — so the JSON artifact said as little as the
old parser did.
"""

from __future__ import annotations

import pathlib
from typing import Any

import pytest

from dfs.modules.credentials.keystore import (
    KeystoreInventory,
    KeystoreKeyEntry,
    KeystoreListing,
)
from dfs_headless_cli import _credential_workflows

_ACQUISITION_ERROR: dict[str, str] = {
    "source": "/data/misc/keystore2/keystore2.sqlite",
    "operation": "open database",
    "error": "OperationalError: file is not a database",
}


class _Writer:
    """Records the payload written for the inventory and puts a file on disk."""

    def __init__(self) -> None:
        self.payloads: list[dict[str, Any]] = []

    def __call__(self, path: pathlib.Path, payload: Any) -> None:
        self.payloads.append(payload)
        path.write_text("{}", encoding="utf-8")


@pytest.fixture(autouse=True)
def _stub_device_resolution(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin the two device helpers the workflow calls before the payload is built."""
    monkeypatch.setattr(
        _credential_workflows, "resolve_single_device_serial", lambda *a, **k: "SERIAL"
    )
    monkeypatch.setattr(_credential_workflows, "_readiness", lambda *a, **k: {"ok": True})


def _run(tmp_path: pathlib.Path, inventory: KeystoreInventory) -> dict[str, Any]:
    writer = _Writer()
    payload = _credential_workflows.run_keystore_workflow(
        object(),
        serial="SERIAL",
        case_dir=None,
        output_dir=tmp_path,
        source_command="crack keystore",
        inspect_keystore=lambda devices, serial: inventory,
        list_keystore=lambda devices, serial: inventory.listings,
        write_json=writer,
        register_case_artifact=lambda **kwargs: None,
        load_case_manifest=lambda path: None,
    )
    assert writer.payloads == [payload]
    return payload


def _failed_inventory() -> KeystoreInventory:
    return KeystoreInventory(
        serial="SERIAL",
        listings=[KeystoreListing(path="/data/misc/keystore2", entries=["keystore2.sqlite"])],
        candidate_paths=["/data/misc/keystore2"],
        status="failed",
        key_entries=[],
        acquisition_errors=[dict(_ACQUISITION_ERROR)],
    )


def _healthy_inventory() -> KeystoreInventory:
    return KeystoreInventory(
        serial="SERIAL",
        listings=[KeystoreListing(path="/data/misc/keystore2", entries=["keystore2.sqlite"])],
        candidate_paths=["/data/misc/keystore2"],
        status="ok",
        key_entries=[
            KeystoreKeyEntry(
                alias="my-key",
                domain="APP",
                namespace=0,
                security_level="StrongBox",
                hardware_backed=True,
            ),
            KeystoreKeyEntry(
                alias="soft-key",
                domain="APP",
                namespace=0,
                security_level="Software",
                hardware_backed=False,
            ),
        ],
    )


def test_a_failed_read_is_written_into_the_inventory_artifact(
    tmp_path: pathlib.Path,
) -> None:
    payload = _run(tmp_path, _failed_inventory())

    assert payload["status"] == "failed"
    assert payload["acquisition_errors"] == [_ACQUISITION_ERROR]
    assert payload["key_entries"] == []
    assert payload["key_entry_count"] == 0
    assert payload["hardware_backed_count"] == 0


def test_a_readable_inventory_carries_its_keys_and_status(tmp_path: pathlib.Path) -> None:
    payload = _run(tmp_path, _healthy_inventory())

    assert payload["status"] == "ok"
    assert payload["acquisition_errors"] == []
    assert payload["key_entry_count"] == 2
    assert payload["hardware_backed_count"] == 1
    assert [entry["alias"] for entry in payload["key_entries"]] == ["my-key", "soft-key"]
    assert payload["key_entries"][0]["security_level"] == "StrongBox"
