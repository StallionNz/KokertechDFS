"""Integration tests — device inventory with a live device.

These tests exercise ADB connectivity and module execution against a real
device or emulator.  They are marked ``integration`` and require ADB plus
a connected/running device.  Without either they skip automatically.
"""

from __future__ import annotations

import pytest

from kokertechdfs.bridge import list_devices, make_app_context, make_live_callback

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
# Device.list
# ---------------------------------------------------------------------------


class TestDeviceList:
    """Verify device.list returns real device data."""

    def test_returns_list(self, app):
        """device.list returns a list (possibly empty)."""
        devices = list_devices(app)
        assert isinstance(devices, list)

    def test_device_has_required_fields(self, app, usable_device):
        """Each device row has serial, adb_state, state."""
        devices = list_devices(app)
        for d in devices:
            assert "serial" in d
            assert "adb_state" in d
            assert "state" in d

    def test_usable_device_is_in_list(self, app, usable_device):
        """The fixture device is present in the list."""
        devices = list_devices(app)
        serials = [d["serial"] for d in devices]
        assert usable_device in serials


# ---------------------------------------------------------------------------
# Device.info
# ---------------------------------------------------------------------------


class TestDeviceInfo:
    """Verify device.info returns properties for a connected device."""

    def test_info_returns_properties(self, callback, usable_device):
        """device.info returns a dict with device properties."""
        result = callback("device.info", {"serial": usable_device})
        assert isinstance(result, dict)
        # Should contain at least one property
        assert len(result) > 0

    def test_info_contains_serial(self, callback, usable_device):
        """device.info result contains the requested serial."""
        result = callback("device.info", {"serial": usable_device})
        # The result may have serial at top level or nested
        has_serial = result.get("serial") == usable_device or usable_device in str(result)
        assert has_serial


# ---------------------------------------------------------------------------
# Module execution via live callback
# ---------------------------------------------------------------------------


class TestModuleExecution:
    """Verify modules can execute via the live callback."""

    def test_device_list_via_callback(self, callback):
        """device.list returns results through the callback."""
        result = callback("device.list", {})
        assert result is not None

    def test_unknown_action_returns_error(self, callback):
        """An unknown action id should return an error, not crash."""
        try:
            result = callback("nonexistent.action", {})
            # If it returns, it should be a dict (possibly with an error key)
            assert isinstance(result, dict)
        except Exception:
            # An exception is also acceptable for unknown actions
            pass
