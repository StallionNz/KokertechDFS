"""Live Android device panel for the KokertechDFS main window.

Polls connected Android devices via the engine's device provider
(typically an ``AdbClient`` / ``DeviceManager``) on a configurable
interval (default 3 s) and displays them in a scrollable list.

Key features:

- **Non-blocking refresh** — device enumeration runs on a background
thread to avoid freezing the Qt event loop.
- **Change detection** — skips the list rebuild when the device set is
unchanged across refreshes, preventing the visible "flinch" caused
by clearing and repopulating the QListWidget.
- **Manual selection** — the operator clicks a device to select it;
no auto-selection occurs.
- **Demo mode** — disconnects from the real provider and disables
live device actions.
- **ADB setup** — emits ``setupRequested`` to open the ADB setup
controller.

Key classes:

- :class:`DeviceRow` — frozen dataclass with serial, model, adb_state,
state, device, transport_id.

- :class:`DevicePanel` — the main widget.  Emits ``deviceSelected(DeviceRow)``
when the operator picks a device, ``devicesChanged(list)`` on every
refresh, ``demoModeChanged(bool)`` on mode toggle, and
``setupRequested()`` for ADB setup.

Usage::

    from kokertechdfs.ui.device_panel import DevicePanel

    panel = DevicePanel(device_provider=adb_manager, refresh_interval_ms=3000)
    panel.deviceSelected.connect(my_handler)
    dock.setWidget(panel)
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from kokertechdfs.theme.tokens import COLORS, FONT_SIZE_SM, SPACING_MD
from kokertechdfs.ui.device_poller import DevicePoller
from kokertechdfs.ui.device_row import DeviceRow  # noqa: F401 — re-export for external consumers
from kokertechdfs.ui.device_summary import DeviceSummaryCard


class DevicePanel(QWidget):
    """Poll and display devices without auto-selecting any row.

    ``device_provider`` returns an iterable of dictionaries or objects with
    ``serial``, ``adb_state``, ``state``, and optional model metadata. This
    keeps the widget independent from the engine and makes refresh behavior
    deterministic in tests.
    """

    deviceSelected = Signal(object)
    devicesChanged = Signal(list)
    demoModeChanged = Signal(bool)
    setupRequested = Signal()
    quickActionTriggered = Signal(str, str)

    def __init__(
        self,
        device_provider: Any | None = None,
        *,
        refresh_interval_ms: int = 3000,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._rows: list[DeviceRow] = []
        self._rendered_rows: list[DeviceRow] = []
        self._selected_serial: str | None = None
        self._demo_mode = False
        self._provider_error: str | None = None
        self._scan_status_text: str | None = None
        self._scan_status_color: str | None = None
        self._build_ui()

        # Polling is delegated to DevicePoller — keeps threading out of the UI.
        self._poller = DevicePoller(device_provider, refresh_interval_ms=refresh_interval_ms)
        self._poller.refreshCompleted.connect(self._on_refresh_completed)
        self._poller.start()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING_MD, SPACING_MD, SPACING_MD, SPACING_MD)
        layout.setSpacing(8)

        title = QLabel("Devices")
        title.setStyleSheet(f"font-size: 14px; font-weight: bold; color: {COLORS['accent']};")
        layout.addWidget(title)

        controls = QHBoxLayout()
        controls.setSpacing(6)
        self._refresh_button = QPushButton("Refresh")
        self._refresh_button.setAccessibleName("Refresh connected Android devices")
        self._refresh_button.setToolTip("Re-scan for connected Android devices via ADB")
        self._refresh_button.clicked.connect(self.refresh)
        controls.addWidget(self._refresh_button)
        self._scan_status = QLabel("Ready")
        self._scan_status.setObjectName("deviceScanStatus")
        self._scan_status.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;"
        )
        self._scan_status.setToolTip("Current device scan status")
        controls.addWidget(self._scan_status)
        self._setup_button = QPushButton("ADB setup")
        self._setup_button.setAccessibleName("Open ADB setup and diagnostics")
        self._setup_button.setToolTip(
            "Open ADB diagnostics and connection tools. "
            "Check drivers, restart server, or connect wirelessly."
        )
        self._setup_button.clicked.connect(self._request_setup)
        controls.addWidget(self._setup_button)
        layout.addLayout(controls)

        self._list = QListWidget()
        self._list.setObjectName("deviceList")
        self._list.setAccessibleName("Connected Android devices")
        self._list.setToolTip("Detected devices. Click to select, or choose Demo Mode below.")
        self._list.currentItemChanged.connect(self._select_item)
        layout.addWidget(self._list, 1)

        self._guidance = QLabel("")
        self._guidance.setWordWrap(True)
        self._guidance.setStyleSheet(f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px;")
        layout.addWidget(self._guidance)

        self._demo_button = QPushButton("Enter Demo Mode")
        self._demo_button.setAccessibleName("Enter safe demo mode")
        self._demo_button.setToolTip(
            "Switch to Demo Mode with simulated device data. No real device will be accessed."
        )
        self._demo_button.clicked.connect(self._enter_demo_mode)
        layout.addWidget(self._demo_button)

        self._selection_label = QLabel("No device selected")
        self._selection_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;"
        )
        self._selection_label.setToolTip("Currently selected device serial and model")
        layout.addWidget(self._selection_label)

        self._summary_card = DeviceSummaryCard()
        self._summary_card.setVisible(False)
        layout.addWidget(self._summary_card)

        # Quick Actions Toolbar
        self._quick_actions_widget = QWidget()
        quick_layout = QHBoxLayout(self._quick_actions_widget)
        quick_layout.setContentsMargins(0, 4, 0, 0)
        quick_layout.setSpacing(4)

        self._screenshot_btn = QPushButton("📸 Shot")
        self._screenshot_btn.setToolTip("Capture device screenshot.")
        self._screenshot_btn.clicked.connect(self._on_screenshot_clicked)
        quick_layout.addWidget(self._screenshot_btn)

        self._logcat_btn = QPushButton("📋 Logcat")
        self._logcat_btn.setToolTip("Snapshot recent logcat logs.")
        self._logcat_btn.clicked.connect(self._on_logcat_clicked)
        quick_layout.addWidget(self._logcat_btn)

        self._reboot_btn = QPushButton("🔄 Reboot")
        self._reboot_btn.setToolTip("Reboot device options (System, Recovery, Bootloader).")
        self._reboot_btn.clicked.connect(self._on_reboot_clicked)
        quick_layout.addWidget(self._reboot_btn)

        self._quick_actions_widget.setVisible(False)
        layout.addWidget(self._quick_actions_widget)

    def refresh(self) -> None:
        """Start a non-blocking provider refresh."""
        self._refresh_button.setEnabled(False)
        self._poller.refresh()

    def _on_refresh_completed(self, result: tuple[list[DeviceRow], str | None]) -> None:
        """Apply a completed background refresh on the Qt event-loop thread."""
        new_rows, new_error = result
        rows_changed = new_rows != self._rows
        error_changed = new_error != self._provider_error
        self._rows, self._provider_error = new_rows, new_error
        self._render_rows()
        self._refresh_button.setEnabled(True)
        # Only update scan status when something actually changed —
        # otherwise setText + setStyleSheet force a repaint that
        # causes the visible "flinch" on every idle refresh.
        if rows_changed or error_changed:
            if self._provider_error:
                self._set_scan_status("Refresh failed", COLORS["error"])
            else:
                self._set_scan_status("Ready", COLORS["text_secondary"])
        self.devicesChanged.emit(list(self._rows))

    def _render_rows(self) -> None:
        # Skip the clear/re-add cycle when the device list is unchanged —
        # the clear() call blanks the QListWidget for one frame, causing a
        # visible "flinch" on every 3 s refresh even when nothing changed.
        rows_changed = self._rows != self._rendered_rows
        if rows_changed:
            self._rendered_rows = list(self._rows)
            selected = self._selected_serial
            self._list.blockSignals(True)
            self._list.clear()
            selected_item: QListWidgetItem | None = None
            for row in self._rows:
                state = row.adb_state or row.state
                model = row.model or row.device or "unknown model"
                item = QListWidgetItem(f"{row.serial}\n{model} · {state}")
                item.setData(Qt.ItemDataRole.UserRole, row)
                if not row.usable:
                    item.setForeground(self.palette().color(self.foregroundRole()))
                self._list.addItem(item)
                if row.serial == selected:
                    selected_item = item
            if selected_item is not None:
                self._list.setCurrentItem(selected_item)
            self._list.blockSignals(False)

            if selected and not any(row.serial == selected and row.usable for row in self._rows):
                self._selected_serial = None
                self._selection_label.setText("No device selected")
                self._summary_card.clear()
                self._summary_card.setVisible(False)
                self.deviceSelected.emit(None)
        self._update_guidance()

    def _select_item(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None
    ) -> None:
        row = current.data(Qt.ItemDataRole.UserRole) if current is not None else None
        if not isinstance(row, DeviceRow) or not row.usable:
            self._list.blockSignals(True)
            # ``setCurrentItem`` is typed for an item only; a negative row
            # clears the current item, which is what the None call did.
            self._list.setCurrentRow(-1)
            self._list.blockSignals(False)
            self._selected_serial = None
            self._selection_label.setText("No device selected")
            self._summary_card.clear()
            self._summary_card.setVisible(False)
            self._quick_actions_widget.setVisible(False)
            self.deviceSelected.emit(None)
            self._update_guidance()
            return
        self._selected_serial = row.serial
        self._selection_label.setText(f"Selected: {row.serial}")
        self._summary_card.set_device(row)
        self._summary_card.setVisible(True)
        self._quick_actions_widget.setVisible(True)
        self.deviceSelected.emit(row)
        self._update_guidance()

    def _on_screenshot_clicked(self) -> None:
        if not self._selected_serial:
            return
        self.quickActionTriggered.emit("screenshot", self._selected_serial)

    def _on_logcat_clicked(self) -> None:
        if not self._selected_serial:
            return
        self.quickActionTriggered.emit("logcat", self._selected_serial)

    def _on_reboot_clicked(self) -> None:
        if not self._selected_serial:
            return
        menu = QMenu(self)
        reboot_system = menu.addAction("Reboot System")
        reboot_recovery = menu.addAction("Reboot to Recovery")
        reboot_bootloader = menu.addAction("Reboot to Bootloader")
        action = menu.exec(self._reboot_btn.mapToGlobal(self._reboot_btn.rect().bottomLeft()))
        targets = {
            reboot_system: ("reboot_system", "the system"),
            reboot_recovery: ("reboot_recovery", "recovery mode"),
            reboot_bootloader: ("reboot_bootloader", "the bootloader"),
        }
        target = targets.get(action)
        if target is None:
            return
        operation, destination = target
        # A reboot drops the device out of whatever it was doing, so it asks
        # first and names both the device and the target mode (UI-10). The
        # dialog is the same one ``_enter_demo_mode`` uses for a change of this
        # size; declining sends nothing.
        answer = QMessageBox.question(
            self,
            "Confirm reboot",
            f"Reboot device {self._selected_serial} into {destination}?\n\n"
            "Any pull, triage or extraction running on this device will be interrupted.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.quickActionTriggered.emit(operation, self._selected_serial)

    def _update_guidance(self) -> None:
        if self._demo_mode:
            self._guidance.setText("Demo Mode active. Live device actions are disabled.")
        elif self._provider_error:
            self._guidance.setText(self._provider_error)
        elif not self._rows:
            self._guidance.setText(
                "No devices detected. Enable USB debugging, accept the RSA prompt, "
                "or use ADB setup for a network device."
            )
        else:
            blocked = [row.serial for row in self._rows if not row.usable]
            if blocked:
                self._guidance.setText(
                    "Unauthorized/offline devices need attention: " + ", ".join(blocked)
                )
            else:
                self._guidance.setText("Select a device before running device-backed actions.")

    def _set_scan_status(self, text: str, color: str) -> None:
        """Update scan status only when text or color actually changes.

        Calling setText/setStyleSheet on every refresh forces a full
        repaint of the scan-status area even when nothing changed —
        the visible "flinch" on every 3 s poll.
        """
        if text == self._scan_status_text and color == self._scan_status_color:
            return
        self._scan_status_text = text
        self._scan_status_color = color
        self._scan_status.setText(text)
        self._scan_status.setStyleSheet(f"color: {color}; font-size: {FONT_SIZE_SM}px;")

    def _request_setup(self) -> None:
        self.setupRequested.emit()

    def _enter_demo_mode(self) -> None:
        answer = QMessageBox.question(
            self,
            "Enter Demo Mode",
            "Use simulated device data and disable live device actions?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._demo_mode = True
        self._selected_serial = None
        self._list.clearSelection()
        self._selection_label.setText("Demo Mode")
        self._summary_card.clear()
        self._summary_card.setVisible(False)
        self._demo_button.setText("Demo Mode Active")
        self._demo_button.setEnabled(False)
        self.demoModeChanged.emit(True)
        self.deviceSelected.emit(None)
        self._update_guidance()

    def set_demo_mode(self, enabled: bool) -> None:
        """Set demo mode programmatically for launchers and tests."""
        self._demo_mode = enabled
        if enabled:
            self._selected_serial = None
            self._list.clearSelection()
            self._selection_label.setText("Demo Mode")
            self._summary_card.clear()
            self._summary_card.setVisible(False)
        self._demo_button.setEnabled(not enabled)
        self._update_guidance()
        self.demoModeChanged.emit(enabled)

    def stop(self) -> None:
        """Stop refresh scheduling and suppress late provider results."""
        self._poller.stop()
        self._refresh_button.setEnabled(False)
        self._scan_status.setText("Stopped")

    @property
    def selected_serial(self) -> str | None:
        return self._selected_serial

    @property
    def selected_device(self) -> DeviceRow | None:
        for row in self._rows:
            if row.serial == self._selected_serial:
                return row
        return None

    @property
    def rows(self) -> tuple[DeviceRow, ...]:
        return tuple(self._rows)

    @property
    def device_list(self) -> QListWidget:
        return self._list

    @property
    def refresh_button(self) -> QPushButton:
        return self._refresh_button

    @property
    def scan_status(self) -> QLabel:
        """Return the visible device-enumeration status label."""
        return self._scan_status

    @property
    def refresh_in_flight(self) -> bool:
        """Whether a provider query is currently running."""
        return self._poller.in_flight

    @property
    def setup_button(self) -> QPushButton:
        return self._setup_button

    @property
    def demo_mode(self) -> bool:
        return self._demo_mode

    @property
    def demo_button(self) -> QPushButton:
        return self._demo_button

    @property
    def refresh_timer(self) -> QTimer:
        return self._poller.timer
