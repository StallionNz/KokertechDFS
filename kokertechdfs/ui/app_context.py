"""Centralized application state for the UI layer.

:class:`AppContext` holds the shared state that multiple widgets read
and the main window writes: active case, demo mode, and selected device.
Widgets subscribe to the change signals instead of being manually
threaded through setter calls.

Usage::

    context = AppContext()
    context.caseChanged.connect(self._on_case_changed)
    context.demoModeChanged.connect(self._on_demo_changed)
    context.deviceChanged.connect(self._on_device_changed)

    # Later, from MainWindow:
    context.set_case(case_id="CASE-123", case_dir="/path/to/case")
    context.set_demo_mode(True)
    context.set_device("emulator-5554")
"""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal


class AppContext(QObject):
    """Observable application state shared across UI widgets.

    All properties are backed by private fields and emit signals on
    change.  Setting the same value twice is a no-op (no signal).
    """

    #: (case_id, case_dir) — emitted when the active case changes.
    caseChanged = Signal(object, object)

    #: (enabled,) — emitted when demo mode toggles.
    demoModeChanged = Signal(bool)

    #: (serial,) — emitted when the selected device changes.
    deviceChanged = Signal(object)

    #: (job_id, action_id, target) — emitted when a background job starts.
    jobRegistered = Signal(str, str, str)

    #: (job_id, ok, result) — emitted when a background job completes.
    jobFinished = Signal(str, bool, dict)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._case_id: str | None = None
        self._case_dir: str | None = None
        self._demo_mode: bool = False
        self._device_serial: str | None = None

    # -- Case ----------------------------------------------------------------

    def set_case(self, case_id: str | None, case_dir: str | None) -> None:
        """Set the active case context.

        Emits ``caseChanged(case_id, case_dir)`` when either value changes.
        """
        if case_id == self._case_id and case_dir == self._case_dir:
            return
        self._case_id = case_id
        self._case_dir = case_dir
        self.caseChanged.emit(case_id, case_dir)

    @property
    def case_id(self) -> str | None:
        return self._case_id

    @property
    def case_dir(self) -> str | None:
        return self._case_dir

    # -- Demo mode -----------------------------------------------------------

    def set_demo_mode(self, enabled: bool) -> None:
        """Toggle demo mode.

        Emits ``demoModeChanged(enabled)`` when the value changes.
        """
        if enabled == self._demo_mode:
            return
        self._demo_mode = enabled
        self.demoModeChanged.emit(enabled)

    @property
    def demo_mode(self) -> bool:
        return self._demo_mode

    # -- Device --------------------------------------------------------------

    def set_device(self, serial: str | None) -> None:
        """Set the selected device serial.

        Emits ``deviceChanged(serial)`` when the value changes.
        """
        if serial == self._device_serial:
            return
        self._device_serial = serial
        self.deviceChanged.emit(serial)

    @property
    def device_serial(self) -> str | None:
        return self._device_serial

    # -- Jobs ----------------------------------------------------------------

    def register_job(self, job_id: str, action_id: str, target: str = "") -> None:
        """Register a started background job."""
        self.jobRegistered.emit(job_id, action_id, target)

    def finish_job(self, job_id: str, ok: bool, result: dict | None = None) -> None:
        """Mark a background job as finished."""
        self.jobFinished.emit(job_id, ok, result or {})
