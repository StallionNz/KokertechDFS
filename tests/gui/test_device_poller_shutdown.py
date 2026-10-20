"""Device poller shutdown lifecycle tests."""

from __future__ import annotations

import threading
import time

import pytest

pytestmark = pytest.mark.gui


def test_stop_waits_for_active_refresh(qapp):
    from kokertechdfs.ui.device_poller import DevicePoller

    started = threading.Event()
    finished = threading.Event()

    class Provider:
        def list_devices(self):
            started.set()
            time.sleep(0.05)
            finished.set()
            return []

    poller = DevicePoller(Provider(), refresh_interval_ms=99999)
    poller.refresh()
    assert started.wait(1)
    poller.stop(timeout_s=1.0)

    assert finished.is_set()
    assert poller.in_flight is False
    assert not poller.timer.isActive()
