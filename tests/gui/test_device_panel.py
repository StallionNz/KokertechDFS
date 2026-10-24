"""Tests for the T6 live device panel and selection flow."""

from __future__ import annotations

import os
import threading
import time

import pytest

pytestmark = pytest.mark.gui


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox

from kokertechdfs.ui.adb_setup import AdbSetupController

_DEVICES = [
    {
        "serial": "authorized-1",
        "adb_state": "device",
        "state": "authorized",
        "model": "Pixel 9",
        "device": "komodo",
        "transport_id": "1",
    },
    {
        "serial": "unauthorized-1",
        "adb_state": "unauthorized",
        "state": "connected",
        "model": "Pixel 8",
    },
    {
        "serial": "offline-1",
        "adb_state": "offline",
        "state": "disconnected",
        "model": "Pixel 7",
    },
]


def wait_for_refresh(panel, qapp, predicate, timeout=2.0):
    """Process Qt events until an asynchronous refresh reaches the panel."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if predicate():
            return
        time.sleep(0.01)
    qapp.processEvents()
    assert predicate()


class FakeProvider:
    def __init__(self, devices=None):
        self.devices = list(devices or [])
        self.calls = 0

    def list_devices(self):
        self.calls += 1
        return list(self.devices)


class FailingProvider(FakeProvider):
    def list_devices(self):
        self.calls += 1
        raise RuntimeError("adb unavailable")


class SlowProvider(FakeProvider):
    def __init__(self, devices=None, delay=0.2):
        super().__init__(devices)
        self.delay = delay

    def list_devices(self):
        self.calls += 1
        time.sleep(self.delay)
        return list(self.devices)


class TestDevicePanel:
    def test_slow_provider_does_not_block_qt_event_loop(self, qapp):
        from kokertechdfs.ui.device_panel import DevicePanel

        provider = SlowProvider([_DEVICES[0]], delay=0.25)
        panel = DevicePanel(provider)
        try:
            started = time.monotonic()
            panel.refresh()
            elapsed = time.monotonic() - started
            assert elapsed < 0.1
            assert panel.device_list.count() == 0
            assert panel.refresh_in_flight is True
            # Scan status is NOT set to "Scanning..." during background
            # work — that toggle is what caused the 3 s flinch.  The label
            # keeps its previous text until the outcome is known.
            assert panel.refresh_button.isEnabled() is False
            wait_for_refresh(
                panel,
                qapp,
                lambda: panel.device_list.count() == 1 and not panel.refresh_in_flight,
            )
            assert provider.calls >= 1
            assert panel.refresh_in_flight is False
            assert panel.scan_status.text() == "Ready"
            assert panel.refresh_button.isEnabled() is True
        finally:
            panel.stop()
            panel.close()

    def test_failed_refresh_restores_controls_and_explains_error(self, qapp):
        from kokertechdfs.ui.device_panel import DevicePanel

        panel = DevicePanel(FailingProvider())
        try:
            wait_for_refresh(panel, qapp, lambda: panel.scan_status.text() == "Refresh failed")
            assert panel.refresh_in_flight is False
            assert panel.refresh_button.isEnabled() is True
            assert "Unable to query ADB: adb unavailable" in panel._guidance.text()
        finally:
            panel.stop()
            panel.close()

    def test_rows_render_without_auto_selection(self, qapp):
        from kokertechdfs.ui.device_panel import DevicePanel

        provider = FakeProvider(_DEVICES)
        panel = DevicePanel(provider)
        try:
            wait_for_refresh(panel, qapp, lambda: panel.device_list.count() == 3)
            assert panel.refresh_timer.interval() == 3000
            assert panel.device_list.count() == 3
            assert panel.selected_serial is None
            assert panel.selected_device is None
            assert "authorized-1" in panel.device_list.item(0).text()
            assert "Pixel 9" in panel.device_list.item(0).text()
        finally:
            panel.stop()
            panel.close()

    def test_refresh_replaces_rows(self, qapp):
        from kokertechdfs.ui.device_panel import DevicePanel

        provider = FakeProvider([_DEVICES[0]])
        panel = DevicePanel(provider)
        try:
            wait_for_refresh(
                panel,
                qapp,
                lambda: provider.calls == 1 and not panel.refresh_in_flight,
            )
            assert provider.calls == 1
            provider.devices = [_DEVICES[1], _DEVICES[2]]
            panel.refresh_button.click()
            wait_for_refresh(panel, qapp, lambda: panel.device_list.count() == 2)
            assert provider.calls == 2
            assert panel.device_list.count() == 2
            assert panel.selected_serial is None
            assert "Unauthorized/offline" in panel._guidance.text()
        finally:
            panel.stop()
            panel.close()

    def test_explicit_click_selects_only_usable_device(self, qapp):
        from kokertechdfs.ui.device_panel import DevicePanel

        panel = DevicePanel(FakeProvider(_DEVICES))
        wait_for_refresh(panel, qapp, lambda: panel.device_list.count() == 3)
        selected = []
        panel.deviceSelected.connect(lambda row: selected.append(row))
        try:
            panel.device_list.setCurrentRow(1)
            assert panel.selected_serial is None
            panel.device_list.setCurrentRow(0)
            assert panel.selected_serial == "authorized-1"
            assert selected[-1].serial == "authorized-1"
        finally:
            panel.stop()
            panel.close()

    def test_demo_mode_requires_confirmation(self, qapp, monkeypatch):
        from kokertechdfs.ui.device_panel import DevicePanel

        panel = DevicePanel(FakeProvider(_DEVICES))
        wait_for_refresh(panel, qapp, lambda: panel.device_list.count() == 3)
        try:
            monkeypatch.setattr(
                QMessageBox,
                "question",
                lambda *args, **kwargs: QMessageBox.StandardButton.No,
            )
            panel.demo_button.click()
            assert panel.demo_mode is False

            monkeypatch.setattr(
                QMessageBox,
                "question",
                lambda *args, **kwargs: QMessageBox.StandardButton.Yes,
            )
            panel.demo_button.click()
            assert panel.demo_mode is True
            assert panel.selected_serial is None
            assert not panel.demo_button.isEnabled()
            assert "Demo Mode" in panel._guidance.text()
        finally:
            panel.stop()
            panel.close()


class TestDevicePollerDelivery:
    """A finished query may only reach listeners on the Qt event-loop thread."""

    def test_refresh_completes_on_the_qt_thread(self, qapp) -> None:
        """The worker used to emit ``refreshCompleted`` itself.

        Under Python 3.12 delivering that signal from a raw
        ``threading.Thread`` while ``qapp.processEvents()`` ran aborted the
        interpreter. Only the thread that owns the poller may emit, so the
        listener's thread must be the main thread and never the worker's.
        """
        from kokertechdfs.ui.device_poller import DevicePoller

        poller = DevicePoller(SlowProvider([_DEVICES[0]], delay=0.05), refresh_interval_ms=99999)
        delivered: list[tuple[bool, str]] = []
        poller.refreshCompleted.connect(
            lambda _result: delivered.append(
                (
                    threading.current_thread() is threading.main_thread(),
                    threading.current_thread().name,
                )
            )
        )
        poller.start()
        try:
            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline and not delivered:
                qapp.processEvents()
                time.sleep(0.01)
            assert delivered, "the refresh never reached a listener"
            on_qt_thread, thread_name = delivered[0]
            assert on_qt_thread, f"refresh was delivered on {thread_name!r}"
            assert poller.in_flight is False
            assert [row.serial for row in poller.previous_rows] == ["authorized-1"]
        finally:
            poller.stop()

    def test_stop_discards_a_finished_query(self, qapp) -> None:
        """Stopping must not deliver a result the window already gave up on."""
        from kokertechdfs.ui.device_poller import DevicePoller

        poller = DevicePoller(SlowProvider([_DEVICES[0]], delay=0.0), refresh_interval_ms=99999)
        delivered: list[object] = []
        poller.refreshCompleted.connect(delivered.append)
        poller.refresh()
        poller.stop()
        qapp.processEvents()
        assert delivered == []


class TestAdbSetupController:
    def test_cancelled_operations_do_not_call_adb(self):
        class FakeAdb:
            def __init__(self):
                self.calls = []

            def run(self, args):
                self.calls.append(("run", args))
                return "ok"

            def connect(self, host):
                self.calls.append(("connect", host))
                return "ok"

        adb = FakeAdb()
        controller = AdbSetupController(adb, lambda _operation: False)
        with pytest.raises(PermissionError):
            controller.start_server()
        with pytest.raises(PermissionError):
            controller.connect_tcp("192.0.2.1:5555")
        assert adb.calls == []

    def test_confirmed_operations_delegate_to_adb(self):
        class FakeAdb:
            def __init__(self):
                self.calls = []

            def run(self, args):
                self.calls.append(("run", args))
                return "ok"

            def connect(self, host):
                self.calls.append(("connect", host))
                return "connected"

        adb = FakeAdb()
        controller = AdbSetupController(adb, lambda _operation: True)
        assert controller.start_server() == "ok"
        assert controller.connect_tcp("192.0.2.1:5555") == "connected"
        assert adb.calls == [
            ("run", ["start-server"]),
            ("connect", "192.0.2.1:5555"),
        ]


class TestMainWindowAdbSetup:
    def test_adb_setup_button_opens_retained_dialog(self, qapp):
        """The device-panel button opens and retains the setup dialog."""
        from kokertechdfs.ui.main_window import MainWindow

        window = MainWindow(catalog={"modules": []})
        try:
            panel = window.get_device_panel()
            assert panel.setup_button.accessibleName() == "Open ADB setup and diagnostics"
            assert panel.refresh_button.accessibleName() == "Refresh connected Android devices"
            assert panel.device_list.accessibleName() == "Connected Android devices"
            assert panel.demo_button.accessibleName() == "Enter safe demo mode"

            panel.setup_button.click()
            qapp.processEvents()
            dialog = window._adb_setup_dialog
            assert dialog is not None
            assert dialog.isVisible()

            panel.setup_button.click()
            qapp.processEvents()
            assert window._adb_setup_dialog is dialog
            assert dialog.isVisible()
        finally:
            if window._adb_setup_dialog is not None:
                window._adb_setup_dialog.close()
            window.close()


class TestMainWindowDeviceSelection:
    def test_selection_is_available_to_new_and_existing_popups(self, qapp):
        from kokertechdfs.ui.main_window import MainWindow

        module = {
            "id": "device",
            "label": "Device",
            "actions": [
                {
                    "id": "device.inspect",
                    "label": "Inspect",
                    "fields": [],
                    "requires_device": True,
                    "confirm": False,
                    "hidden": False,
                }
            ],
        }
        window = MainWindow(
            catalog={"modules": [module]},
            callback=lambda *_: {"ok": True},
        )
        provider = FakeProvider([_DEVICES[0]])
        try:
            window.set_device_provider(provider)
            panel = window.get_device_panel()
            wait_for_refresh(panel, qapp, lambda: panel.device_list.count() == 1)
            window._on_module_clicked("device")
            popup = window.module_windows[0]
            assert popup._device_serial is None
            panel.device_list.setCurrentRow(0)
            assert popup._device_serial == "authorized-1"

            window._on_module_clicked("device")
            assert window.module_windows[-1]._device_serial == "authorized-1"
        finally:
            window.close()


def test_idle_refresh_does_not_flinch(qapp) -> None:
    """When devices are unchanged across refreshes, the list widget must
    not be cleared and re-populated — the clear() call blanks the list
    for one frame, causing a visible "flinch" on every 3 s poll.
    """
    from kokertechdfs.ui.device_panel import DevicePanel

    raw = [{"serial": "dev-1", "model": "Pixel", "state": "device"}]
    provider = FakeProvider(raw)
    panel = DevicePanel(device_provider=provider, refresh_interval_ms=99999)
    panel.show()
    qapp.processEvents()

    # First refresh populates the list.
    panel.refresh()
    wait_for_refresh(panel, qapp, lambda: panel.device_list.count() == 1)
    first_item = panel.device_list.item(0)

    # Second refresh with the same data must reuse the existing items.
    panel._refresh_in_flight = False  # reset so refresh() goes through
    panel.refresh()
    wait_for_refresh(panel, qapp, lambda: panel.device_list.count() == 1)
    reused_item = panel.device_list.item(0)
    assert reused_item is first_item  # same widget object, not a new one


def test_scan_status_flickers_only_on_error_change(qapp) -> None:
    """The scan status label must not repaint when the refresh outcome
    is identical to the previous one — setStyleSheet forces a full
    repaint even when the color/text hasn't changed, causing the
    visible "flinch" on every 3 s poll.
    """
    from kokertechdfs.ui.device_panel import DevicePanel

    raw = [{"serial": "dev-1", "model": "Pixel", "state": "device"}]
    provider = FakeProvider(raw)
    panel = DevicePanel(device_provider=provider, refresh_interval_ms=99999)
    panel.show()
    qapp.processEvents()

    # First refresh populates the list and sets status to "Ready".
    panel.refresh()
    wait_for_refresh(panel, qapp, lambda: panel.device_list.count() == 1)
    ready_text = panel.scan_status.text()
    ready_style = panel.scan_status.styleSheet()

    # Second refresh with same data must not touch the scan status.
    panel._refresh_in_flight = False
    panel.refresh()
    wait_for_refresh(panel, qapp, lambda: not panel.refresh_in_flight)
    assert panel.scan_status.text() == ready_text
    assert panel.scan_status.styleSheet() == ready_style


def test_a_reboot_asks_before_it_sends(qapp, monkeypatch) -> None:
    """A reboot aborts whatever the device was doing, so it is confirm-gated."""
    from kokertechdfs.ui import device_panel as panel_module

    class _Action:
        def __init__(self, text: str) -> None:
            self._text = text

    class _Menu:
        """Stands in for QMenu so the test can pick Bootloader without a mouse."""

        def __init__(self, _parent=None) -> None:
            self.actions: list[_Action] = []

        def addAction(self, text: str) -> _Action:  # noqa: N802 — Qt's spelling
            action = _Action(text)
            self.actions.append(action)
            return action

        def exec(self, *_args, **_kwargs) -> _Action:
            return self.actions[2]

    class _Box:
        class StandardButton:
            # Ints, because the caller combines them with ``|``.
            Yes = 1
            No = 0

        answer = 0

        @staticmethod
        def question(*_args, **_kwargs):
            return _Box.answer

    panel = panel_module.DevicePanel(device_provider=FakeProvider([_DEVICES[0]]))
    try:
        panel._selected_serial = "authorized-1"
        sent: list[tuple[str, str]] = []
        panel.quickActionTriggered.connect(lambda *args: sent.append(args))
        monkeypatch.setattr(panel_module, "QMenu", _Menu)
        monkeypatch.setattr(panel_module, "QMessageBox", _Box)

        _Box.answer = _Box.StandardButton.No
        panel._on_reboot_clicked()
        assert sent == []

        _Box.answer = _Box.StandardButton.Yes
        panel._on_reboot_clicked()
        assert sent == [("reboot_bootloader", "authorized-1")]
    finally:
        panel.stop()
        panel.close()
