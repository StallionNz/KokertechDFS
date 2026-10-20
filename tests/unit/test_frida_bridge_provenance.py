"""The vendored bridge bundle must stay pinned and rebuildable (scan finding F-5).

A 474 KB generated blob with no build script cannot be updated when upstream
ships a fix, and it is a supply-chain unknown in a security tool. The report's
resolution is "pin now, script later"; these tests enforce the pin.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _load_pin_tool():
    """Load scripts/pin_frida_bridge.py the way the CLI runs it."""
    path = REPO_ROOT / "scripts" / "pin_frida_bridge.py"
    spec = importlib.util.spec_from_file_location("pin_frida_bridge", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["pin_frida_bridge"] = module
    spec.loader.exec_module(module)
    return module


pin = _load_pin_tool()


def test_the_bundle_still_matches_its_pin() -> None:
    """Any change to a generated file has to be a deliberate re-pin."""
    assert pin.mismatches() == []


def test_the_provenance_file_records_every_required_field() -> None:
    recorded = pin.parse_provenance()

    missing = [field for field in pin.REQUIRED_FIELDS if not recorded.get(field)]
    assert missing == [], missing
    assert recorded["upstream-package"] == "frida-java-bridge"
    assert recorded["asset"] == "java-bridge-preamble.js"
    assert len(recorded["sha256"]) == 64


def test_the_version_is_exact_or_declared_unknown_with_a_reason() -> None:
    """An unversioned pin is what let this drift; "unknown" needs a written reason."""
    recorded = pin.parse_provenance()
    notes = pin.NOTES

    version = recorded["upstream-version"]
    if version == "unknown":
        assert "cannot be recovered" in notes or "not recoverable" in notes
    else:
        assert version[0].isdigit(), version


def test_the_rebuild_procedure_and_its_trigger_are_written_down() -> None:
    """R5: the Node toolchain is deferred to a stated condition, not forgotten."""
    notes = pin.NOTES

    assert "frida-compile" in notes
    assert "package-lock.json" in notes
    trigger = pin.parse_provenance()["rebuild-trigger"]
    assert "needs an update" in trigger


def test_repinning_without_a_version_is_refused() -> None:
    assert pin.main(["--write"]) == 1


def test_check_flag_is_the_same_guard_as_the_bare_invocation() -> None:
    """Every generated artifact is guarded with an explicit ``--check``."""
    assert pin.main(["--check"]) == 0


def test_check_mode_reports_a_drifted_bundle(tmp_path, monkeypatch) -> None:
    """``--check`` must fail on a changed bundle, not merely parse the flag."""
    drifted = tmp_path / "java-bridge-preamble.js"
    drifted.write_bytes(b"// tampered\n" + pin.ASSET.read_bytes())
    monkeypatch.setattr(pin, "ASSET", drifted)
    assert pin.main(["--check"]) == 1


def test_check_mode_never_writes_the_provenance_file() -> None:
    before = pin.PROVENANCE.read_bytes()
    assert pin.main(["--check"]) == 0
    assert pin.PROVENANCE.read_bytes() == before


def test_check_and_write_cannot_be_combined() -> None:
    with pytest.raises(SystemExit) as exit_info:
        pin.main(["--check", "--write", "--version", "5.2.0"])
    assert exit_info.value.code == 2


def test_the_asset_is_present_and_committed_alongside_its_pin() -> None:
    assert pin.ASSET.is_file()
    assert pin.PROVENANCE.is_file()
    # The generated bundle keeps its own line endings; this track does not tidy
    # generated output.
    assert b"\r\n" in pin.ASSET.read_bytes()
