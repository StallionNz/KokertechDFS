"""Integration test fixtures for live ADB device testing.

Provides a :func:`adb_device` fixture that discovers connected ADB devices
via the engine callback and skips the entire test module when no device
is available.  All integration tests depend on this fixture to ensure
graceful skip behavior.

Usage::

    @pytest.mark.integration
    def test_device_list(adb_device):
        serial = adb_device["serial"]
        assert serial
"""

from __future__ import annotations

import pytest


def _has_adb() -> bool:
    """Return True if at least one ADB device is reachable."""
    try:
        from kokertechdfs.bridge import list_devices, make_app_context

        app = make_app_context()
        devices = list_devices(app)
        return len(devices) > 0
    except Exception:
        return False


pytestmark = pytest.mark.integration

# Skip the entire integration directory if no ADB device is available.
# Individual tests can also use the ``adb_device`` fixture for device details.
_SKIP_REASON = "No ADB device connected — integration tests skipped"


@pytest.fixture(scope="session")
def adb_device():
    """Return the first connected ADB device as a dict.

    Keys: serial, adb_state, state, model, device, transport_id.

    Skips the test if no device is found or the engine is unavailable.
    """
    try:
        from kokertechdfs.bridge import list_devices, make_app_context
    except ImportError as exc:
        pytest.skip(f"Engine not available: {exc}")

    try:
        app = make_app_context()
        devices = list_devices(app)
    except Exception as exc:
        pytest.skip(f"Could not query ADB devices: {exc}")

    if not devices:
        pytest.skip(_SKIP_REASON)

    return devices[0]


@pytest.fixture(scope="session")
def adb_app_context():
    """Return the live AppContext for tests that need direct engine access."""
    try:
        from kokertechdfs.bridge import make_app_context
    except ImportError as exc:
        pytest.skip(f"Engine not available: {exc}")

    try:
        return make_app_context()
    except Exception as exc:
        pytest.skip(f"Could not create AppContext: {exc}")


@pytest.fixture(scope="session")
def adb_live_callback(adb_app_context):
    """Return the live callback for executing actions against the engine."""
    from kokertechdfs.bridge import make_live_callback

    return make_live_callback(adb_app_context)
