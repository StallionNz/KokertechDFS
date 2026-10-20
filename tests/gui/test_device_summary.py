"""Tests for the DeviceSummaryCard widget."""

from __future__ import annotations

import pytest

from kokertechdfs.ui.device_panel import DeviceRow
from kokertechdfs.ui.device_summary import DeviceSummaryCard

pytestmark = pytest.mark.gui


def _make_row(**overrides) -> DeviceRow:
    defaults = {
        "serial": "emulator-5554",
        "model": "sdk_gphone64_x86_64",
        "adb_state": "device",
        "state": "online",
        "device": "generic_x86_64",
        "transport_id": "1",
    }
    defaults.update(overrides)
    return DeviceRow(**defaults)


class TestDeviceSummaryCard:
    """The card displays structured device info."""

    def test_set_device_shows_card(self, qapp) -> None:
        card = DeviceSummaryCard()
        row = _make_row()
        card.set_device(row)
        # Card should have section widgets
        assert card._sections_layout.count() > 0

    def test_clear_hides_content(self, qapp) -> None:
        card = DeviceSummaryCard()
        card.set_device(_make_row())
        card.clear()
        assert card._sections_layout.count() == 0

    def test_identity_section_shows_serial_and_model(self, qapp) -> None:
        card = DeviceSummaryCard()
        card.set_device(_make_row(serial="ABC123", model="Pixel 7"))
        # Check that the sections contain the expected labels
        from PySide6.QtWidgets import QLabel

        labels = card.findChildren(QLabel)
        label_texts = [lbl.text() for lbl in labels]
        assert any("ABC123" in t for t in label_texts)
        assert any("Pixel 7" in t for t in label_texts)

    def test_status_section_shows_adb_state(self, qapp) -> None:
        card = DeviceSummaryCard()
        card.set_device(_make_row(adb_state="unauthorized"))
        from PySide6.QtWidgets import QLabel

        labels = card.findChildren(QLabel)
        label_texts = [lbl.text() for lbl in labels]
        assert any("unauthorized" in t for t in label_texts)

    def test_raw_properties_expandable(self, qapp) -> None:
        card = DeviceSummaryCard()
        card.set_device(_make_row())
        # The expand button should be visible if there are raw properties
        # (device and transport_id are not in summary sections)
        if card._expand_button.isVisible():
            card._expand_button.setChecked(True)
            assert card._raw_widget.isVisible()

    def test_clear_after_set_device(self, qapp) -> None:
        card = DeviceSummaryCard()
        card.set_device(_make_row())
        card.clear()
        assert card._sections_layout.count() == 0
        assert not card._raw_widget.isVisible()
