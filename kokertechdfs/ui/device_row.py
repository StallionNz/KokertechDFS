"""Normalized device data consumed by the device panel and poller.

This module exists to avoid circular imports between
:class:`~kokertechdfs.ui.device_panel.DevicePanel` and
:class:`~kokertechdfs.ui.device_poller.DevicePoller`.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DeviceRow:
    """Normalized device data consumed by the panel."""

    serial: str
    model: str
    adb_state: str
    state: str
    device: str = ""
    transport_id: str = ""
    android_version: str = ""
    sdk_api: str = ""
    security_patch: str = ""
    root_status: str = ""
    battery_level: str = ""

    @property
    def usable(self) -> bool:
        return self.adb_state == "device" and self.state not in {"offline", "disconnected"}
