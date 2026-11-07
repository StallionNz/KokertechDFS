"""Independent module popup for selecting and running catalog actions.

:class:`ModuleWindow` is a non-modal top-level QDialog that opens when
the operator clicks a module card in the main grid.  It provides:

- **Action list** — a searchable QListWidget of the module's public
actions.  Selecting an action populates the field form and enables
the Run button.

- **Field form** — a :class:`~kokertechdfs.ui.field_widgets.FieldForm`
generated from the action's ``fields`` metadata.  Supports text, number,
boolean, choice, JSON, and file-path inputs.

- **Result view** — a :class:`~kokertechdfs.ui.result_view.ResultView`
that displays the action's output as a status banner, data tree, log
stream, and export buttons (JSON/HTML/PDF).

- **Device context** — if the action requires a device, the form is
disabled until a device is selected in the main window's device panel.

- **Case context** — case_id and case_dir are injected into action
params for case-attached operations.

- **Export + Open** — exporting a result writes the file through the
engine's reporting pipeline, then auto-opens it via a desktop browser
(bypassing broken Windows file associations).

- **Async execution** — actions run on a per-device
:class:`~kokertechdfs.workers.WorkerScheduler` lane, keeping the UI
responsive.  A QTimer polls the scheduler for idle state.

Lifecycle:

    1. Operator clicks a ModuleCard → MainWindow._on_module_clicked
    2. ModuleWindow is created and shown (WA_DeleteOnClose)
    3. Operator selects an action, fills fields, clicks Run
    4. Action executes on a WorkerLane thread
    5. Result arrives via signal → ResultView displays it
    6. Operator can export (JSON/HTML/PDF) and open the report
    7. Closing the window stops the scheduler and frees the lane

Usage::

    from kokertechdfs.ui.module_window import ModuleWindow

    window = ModuleWindow(module_dict, engine_callback)
    window.set_device_serial("emulator-5554")
    window.show()
"""

from __future__ import annotations

import json
import pathlib
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from dfs_headless_cli.action_field_specs import ANY_OF_PARAM_GROUPS
from kokertechdfs.theme.tokens import COLORS, FONT_SIZE_SM
from kokertechdfs.ui.export_orchestrator import ExportOrchestrator
from kokertechdfs.ui.fade_in_dialog import FadeInDialogMixin
from kokertechdfs.ui.field_widgets import FieldForm
from kokertechdfs.ui.result_view import ResultView
from kokertechdfs.workers import WorkerScheduler


class ModuleWindow(FadeInDialogMixin, QDialog):
    """Non-modal top-level window for one catalog module.

    Args:
        module: A module object from the shared action catalog.
        callback: Engine callback accepting ``(action_id, params)``.
        device_serial: Optional selected device serial.
        confirm_handler: Optional callable used for confirmation-gated actions.
    """

    action_started = Signal(str)
    action_finished = Signal(str, dict)

    def __init__(
        self,
        module: dict[str, Any],
        callback: Callable[[str, dict[str, Any]], dict[str, Any]],
        *,
        device_serial: str | None = None,
        case_id: str | None = None,
        case_dir: str | None = None,
        confirm_handler: Callable[[str], bool] | None = None,
        include_hidden: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.module = module
        self._callback = callback
        self._device_serial = device_serial
        self._case_id = case_id
        self._case_dir = case_dir
        self._confirm_handler = confirm_handler
        if include_hidden:
            self._actions = list(module.get("actions", []))
        else:
            self._actions = [
                action for action in module.get("actions", []) if not action.get("hidden", False)
            ]
        self._current_action: dict[str, Any] | None = None
        #: The action dict captured when Run was pressed. The selection stays
        #: clickable while an action runs, so ``_current_action`` can point at a
        #: different action by the time the result arrives; the authorization
        #: record must describe the action that actually ran.
        self._running_action: dict[str, Any] | None = None
        self._last_result: dict[str, Any] | None = None
        self._demo_mode = False
        self._scheduler = WorkerScheduler(callback, parent=self)
        self._scheduler.signals.resultReady.connect(self._on_result)
        self._scheduler.signals.busyChanged.connect(self._on_busy_changed)
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(25)
        self._poll_timer.timeout.connect(self._poll_scheduler)
        self._poll_timer.start()
        #: True while ``closeEvent`` is waiting for an in-flight action.  A
        #: second close arriving during the wait must not start another one.
        self._finishing = False
        self._closing_lanes: tuple[Any, ...] = ()
        #: A lane that outlives the shutdown schedule keeps the window open; this
        #: timer closes it once the action has actually returned.
        self._await_lanes_timer = QTimer(self)
        self._await_lanes_timer.setInterval(250)
        self._await_lanes_timer.timeout.connect(self._close_when_lanes_are_idle)

        # Export orchestration is delegated to keep ModuleWindow focused.
        self._export_orch = ExportOrchestrator(module, result_view=None, parent=self)
        self._export_orch.set_case_context(case_id, case_dir)

        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setWindowFlag(Qt.WindowType.Window, True)
        self.setWindowTitle(str(module.get("label", module.get("id", "Module"))))
        self.setMinimumSize(760, 560)
        self.resize(900, 680)
        self._build_ui()
        # Wire the result view to the export orchestrator now that it exists.
        self._export_orch._result_view = self._result_view
        # Enable the Export Bundle button when a case is active.
        self._result_view.set_bundle_enabled(case_dir is not None)
        self._result_view.set_case_active(case_dir is not None)
        self._populate_actions()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # ── Module title ──────────────────────────────────────
        title = QLabel(str(self.module.get("label", self.module.get("id", "Module"))))
        title.setObjectName("moduleTitle")
        title.setAccessibleName("Module name")
        title.setToolTip("Module name from the action catalog")
        root.addWidget(title)

        # ── Main splitter: action list (left) | details (right) ──
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(2)

        # ── Left panel: search + action list ──────────────────
        action_panel = QWidget()
        action_layout = QVBoxLayout(action_panel)
        action_layout.setContentsMargins(0, 0, 4, 0)
        action_layout.setSpacing(6)

        search_label = QLabel("Actions")
        search_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;"
            f" font-weight: bold; padding-bottom: 2px;"
        )
        search_label.setAccessibleName("Actions section")
        search_label.setToolTip("Filter the list of available actions in this module")
        action_layout.addWidget(search_label)

        self._action_search = QLineEdit()
        self._action_search.setPlaceholderText("Search actions...")
        self._action_search.setAccessibleName("Search actions")
        self._action_search.setAccessibleDescription(
            "Filter the list of available actions by name or ID"
        )
        self._action_search.setToolTip(
            "Type to filter actions by name. "
            "Matching is case-insensitive and searches both label and ID."
        )
        self._action_search.textChanged.connect(self._filter_actions)
        action_layout.addWidget(self._action_search)

        self._action_list = QListWidget()
        self._action_list.setMinimumWidth(200)
        self._action_list.setAccessibleName("Action list")
        self._action_list.setAccessibleDescription(
            "Select an action to view its description, fill in fields, and run it."
        )
        self._action_list.setToolTip(
            "Select an action to view its description, fill in fields, and run it."
        )
        self._action_list.currentRowChanged.connect(self._select_action)
        action_layout.addWidget(self._action_list, 1)

        splitter.addWidget(action_panel)

        # ── Right panel: description → form → controls → results ──
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(4, 0, 0, 0)
        right_layout.setSpacing(10)

        # Action description
        self._description = QLabel("")
        self._description.setWordWrap(True)
        self._description.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px; padding: 4px 0;"
        )
        self._description.setAccessibleName("Action description")
        self._description.setToolTip("Description of the selected action from the catalog")
        right_layout.addWidget(self._description)

        # Field form section
        form_header = QLabel("Parameters")
        form_header.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;"
            f" font-weight: bold; padding-top: 4px;"
        )
        form_header.setAccessibleName("Parameters section")
        form_header.setToolTip("Input fields required by the selected action")
        right_layout.addWidget(form_header)

        # Either/or rule hint: shown when the engine accepts alternative
        # parameter groups (e.g. case.artifact wants artifact_id OR path)
        # so the requirement is visible as soon as the action is selected,
        # not only after a failed run.
        self._any_of_hint = QLabel("")
        self._any_of_hint.setObjectName("anyOfHint")
        self._any_of_hint.setWordWrap(True)
        self._any_of_hint.setStyleSheet(
            f"color: {COLORS['warning']}; font-size: {FONT_SIZE_SM}px; padding: 2px 0;"
        )
        self._any_of_hint.setAccessibleName("Parameter requirement hint")
        self._any_of_hint.hide()
        right_layout.addWidget(self._any_of_hint)

        self._form_scroll = QScrollArea()
        self._form_scroll.setWidgetResizable(True)
        self._form_scroll.setToolTip(
            "Action parameters generated from the catalog field definitions."
        )
        self._form = FieldForm([])
        self._form_scroll.setWidget(self._form)
        right_layout.addWidget(self._form_scroll, 2)

        # Shown instead of an empty form when the selected action takes
        # no parameters (e.g. device.list) so the panel never looks broken.
        self._no_params_hint = QLabel("This action takes no parameters.")
        self._no_params_hint.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px; padding: 4px 0;"
        )
        self._no_params_hint.setAccessibleName("No parameters hint")
        self._no_params_hint.hide()
        right_layout.addWidget(self._no_params_hint)

        # Controls row: device label + Run button
        controls = QHBoxLayout()
        controls.setSpacing(8)
        self._device_label = QLabel(self._device_text())
        self._device_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;"
        )
        self._device_label.setAccessibleName("Selected device")
        self._device_label.setToolTip(
            "Currently selected device. Actions requiring a device are "
            "disabled until one is selected in the device panel."
        )
        controls.addWidget(self._device_label)
        controls.addStretch()
        # The close path names what it is waiting for instead of freezing, and
        # this is the cancel it offers: stop at the action boundary, so the
        # queued actions never start, rather than killing a device call mid-way.
        self._finishing_label = QLabel("")
        self._finishing_label.setObjectName("finishingLabel")
        self._finishing_label.setWordWrap(True)
        self._finishing_label.setStyleSheet(
            f"color: {COLORS['warning']}; font-size: {FONT_SIZE_SM}px;"
        )
        self._finishing_label.setAccessibleName("Finishing action")
        self._finishing_label.hide()
        controls.addWidget(self._finishing_label)
        self._cancel_button = QPushButton("Cancel queued actions")
        self._cancel_button.setAccessibleName("Cancel queued actions")
        self._cancel_button.setToolTip(
            "Stop after the action that is running now; the actions queued behind it "
            "will not start."
        )
        self._cancel_button.clicked.connect(self.cancel_finishing)
        self._cancel_button.hide()
        controls.addWidget(self._cancel_button)
        self._run_button = QPushButton("Run")
        self._run_button.setDefault(True)
        self._run_button.setMinimumWidth(100)
        self._run_button.setAccessibleName("Run action")
        self._run_button.setToolTip("Execute the selected action with the current parameters.")
        self._run_button.clicked.connect(self.run_selected)
        controls.addWidget(self._run_button)
        right_layout.addLayout(controls)

        # Result view section
        result_header = QLabel("Results")
        result_header.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;"
            f" font-weight: bold; padding-top: 4px;"
        )
        result_header.setAccessibleName("Results section")
        result_header.setToolTip("Action execution output, data, and export options")
        right_layout.addWidget(result_header)

        self._result_view = ResultView()
        self._result_view.exportRequested.connect(self._export_result)
        self._result_view.openRequested.connect(self._open_exported_file)
        self._result_view.bundleExportRequested.connect(self._bundle_export)
        right_layout.addWidget(self._result_view, 3)

        splitter.addWidget(right)
        splitter.setSizes([220, 640])
        root.addWidget(splitter, 1)

    def _populate_actions(self) -> None:
        self._render_action_list()
        if self._action_list.count():
            self._action_list.setCurrentRow(0)
        else:
            self._set_run_enabled(False)
            self._description.setText("No public actions are available for this module.")

    def _render_action_list(self) -> None:
        current_id = self._current_action.get("id") if self._current_action else None
        query = self._action_search.text().strip().lower()
        self._action_list.blockSignals(True)
        self._action_list.clear()
        for action in self._actions:
            label = str(action.get("label", action.get("id", "Action")))
            if (
                query
                and query not in label.lower()
                and query not in str(action.get("id", "")).lower()
            ):
                continue
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, action)
            self._action_list.addItem(item)
        self._action_list.blockSignals(False)
        if current_id is not None:
            for row in range(self._action_list.count()):
                action = self._action_list.item(row).data(Qt.ItemDataRole.UserRole)
                if action.get("id") == current_id:
                    self._action_list.setCurrentRow(row)
                    return
        self._select_action(self._action_list.currentRow())

    def _filter_actions(self, _text: str) -> None:
        self._render_action_list()
        if self._action_list.count() == 0:
            self._description.setText("No actions match the current filter.")

    def _select_action(self, row: int) -> None:
        if row < 0 or row >= self._action_list.count():
            self._current_action = None
            self._set_run_enabled(False)
            return
        action = self._action_list.item(row).data(Qt.ItemDataRole.UserRole)
        self._current_action = action
        self._description.setText(str(action.get("description") or ""))
        fields = list(action.get("fields", []))
        self._form.set_fields(fields)
        self._no_params_hint.setVisible(not fields)
        self._form_scroll.setVisible(bool(fields))
        any_of = ANY_OF_PARAM_GROUPS.get(str(action.get("id", "")), ())
        if any_of:
            groups = " or ".join(
                " or ".join(self._label_for_key(action, key) for key in group) for group in any_of
            )
            self._any_of_hint.setText(f"Provide one of: {groups}")
        else:
            self._any_of_hint.setText("")
        self._any_of_hint.setVisible(bool(any_of))
        gated = bool(action.get("requires_device", False)) and not self._device_serial
        self._form.set_enabled(not gated)
        self._device_label.setText(self._device_text())
        self._set_run_enabled(not gated)

    @staticmethod
    def _label_for_key(action: dict[str, Any], key: str) -> str:
        """Return the human label for a parameter key from the action fields."""
        for field in action.get("fields", []):
            if field.get("key") == key:
                return str(field.get("label", key))
        return key

    def _device_text(self) -> str:
        return f"Device: {self._device_serial}" if self._device_serial else "No device selected"

    def _set_run_enabled(self, enabled: bool) -> None:
        self._run_button.setEnabled(enabled)

    def set_device_serial(self, serial: str | None) -> None:
        self._device_serial = serial
        if self._current_action is not None:
            self._select_action(self._action_list.currentRow())

    def set_case_context(self, case_id: str | None, case_dir: str | None) -> None:
        """Update the active case and enable/disable the bundle button."""
        self._case_id = case_id
        self._case_dir = case_dir
        self._export_orch.set_case_context(case_id, case_dir)
        self._result_view.set_bundle_enabled(case_dir is not None)
        self._result_view.set_case_active(case_dir is not None)

    def set_demo_mode(self, enabled: bool) -> None:
        """Show or hide the DEMO watermark in this module window."""
        self._demo_mode = enabled
        self._export_orch.set_demo_mode(enabled)
        prefix = "[DEMO] " if enabled else ""
        module_label = str(self.module.get("label", self.module.get("id", "Module")))
        self.setWindowTitle(f"{prefix}{module_label}")
        # Demo case safety: show a persistent banner so the operator
        # always knows demo results won't attach to a live case.
        if enabled:
            self._result_view.show_banner(
                "DEMO MODE — results will not attach to any live case."
                " Exports go to a separate demo directory.",
                COLORS["warning"],
            )

    def run_selected(self) -> None:
        """Validate and enqueue the selected action without blocking the UI."""
        action = self._current_action
        if action is None:
            return
        if action.get("requires_device", False) and not self._device_serial:
            self._result_view.show_result(
                {"ok": False, "error": "A device must be selected first."}
            )
            return
        try:
            any_of = [list(group) for group in ANY_OF_PARAM_GROUPS.get(str(action["id"]), ())]
            valid, error = self._form.validate_required(any_of)
            # Demo case safety: use redacted values so sensitive fields
            # (PII, credentials, device identifiers) never leak into demo
            # results or exports.
            params = self._form.values_redacted() if self._demo_mode else self._form.values()
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            self._result_view.show_result({"ok": False, "error": f"Invalid field value: {exc}"})
            return
        if not valid:
            message = error or "Required field missing"
            if error and " or " in error:
                message = f"Provide one of: {error}"
            self._result_view.show_result({"ok": False, "error": message})
            return
        action_id = str(action["id"])
        # Exploitation is authorized before it is dispatched. Without this the
        # desktop surface was a way around the gate the CLI enforces: the same
        # action ran with no lab-mode check and no audit record, while the module
        # catalogue told the operator it was "policy-gated and audited before live
        # execution". A confirmation here records the same lab-mode scope that
        # `dfs exploit --lab-mode` records, in the same manager.
        if action_id.startswith("exploit.") and not self._ensure_exploit_authorization(action_id):
            self._result_view.show_result(
                {"ok": False, "error": "Exploitation was not authorized."}
            )
            return
        if action.get("confirm", False) and not self._confirm(action_id):
            self._result_view.show_result({"ok": False, "error": "Action cancelled by operator."})
            return

        if self._device_serial:
            params.setdefault("serial", self._device_serial)
            params.setdefault("device", self._device_serial)
        # Demo case safety: never inject live case context into demo actions.
        # Demo results must never attach to, read from, or write into a live
        # case workspace — the operator may be testing the UI without
        # intending to modify evidence.
        if not self._demo_mode:
            if self._case_id:
                params.setdefault("case_id", self._case_id)
            if self._case_dir:
                params.setdefault("case_dir", self._case_dir)
        self._result_view.clear()
        self._set_run_enabled(False)
        self._run_button.setText("Running…")
        self._run_button.setAccessibleName("Action running")
        self._running_action = action
        self.action_started.emit(action_id)
        self._scheduler.enqueue(action_id, params, target_key=self._device_serial)

    def _confirm(self, action_id: str) -> bool:
        if self._confirm_handler is not None:
            return bool(self._confirm_handler(action_id))
        answer = QMessageBox.question(
            self,
            "Confirm action",
            f"Run {action_id}? This action is policy-gated.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _ensure_exploit_authorization(self, action_id: str) -> bool:
        """Return True when this session may run *action_id* against a target.

        An existing scope is enough (the CLI may have created it in this process, or
        the operator may have authorized an earlier action). Otherwise the operator
        is asked once, and a yes is recorded as a lab-mode scope — the same scope
        ``dfs exploit --lab-mode`` creates, in the same manager. A no leaves the
        action unattempted rather than running it unguarded.
        """
        from dfs.modules.exploitation.action_policy import (
            authorize_confirmed_action,
            policy_for,
        )
        from dfs.modules.exploitation.authorization import get_authorization_manager

        policy = policy_for(action_id)
        if policy is None or not policy.touches_target:
            # Unclassified actions are refused by the dispatch gate, not here;
            # local actions (status, results, evidence) need no authorization.
            return True
        if get_authorization_manager().get_current_scope() is not None:
            return True
        if not self._confirm_exploit_authorization(action_id):
            return False
        case_dir = pathlib.Path(self._case_dir) if self._case_dir else None
        authorize_confirmed_action(action_id, case_dir=case_dir)
        return True

    def _confirm_exploit_authorization(self, action_id: str) -> bool:
        """Ask the operator to authorize live exploitation for this session."""
        if self._confirm_handler is not None:
            return bool(self._confirm_handler(action_id))
        answer = QMessageBox.question(
            self,
            "Authorize exploitation",
            f"{action_id} can modify the target device.\n\n"
            "Confirm that you are authorized to test this target. This authorizes "
            "live exploitation for this session and is written to the audit log.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _poll_scheduler(self) -> None:
        self._scheduler.check_idle()

    def _on_busy_changed(self, busy: bool) -> None:
        if self._finishing:
            # The close path owns the controls while it waits; re-enabling Run
            # here would offer an action the scheduler must refuse.
            return
        if self._current_action is not None and not busy:
            self._set_run_enabled(True)
            self._run_button.setText("Run")
            self._run_button.setAccessibleName("Run action")

    def _export_result(self, format_name: str) -> None:
        """Delegate single-file export to the orchestrator."""
        self._export_orch.export_result(format_name, self._last_result or {})

    def _bundle_export(self) -> None:
        """Delegate bundle export to the orchestrator."""
        self._export_orch.bundle_export()

    def _open_exported_file(self, path: str) -> None:
        """Delegate open-in-browser to the orchestrator."""
        self._export_orch._open_exported_file(path)

    def _on_result(self, action_id: str, result: dict) -> None:
        self._last_result = result
        self._result_view.show_result(result)
        self._result_view.append_log("info", f"Completed {action_id}")
        # High-risk auth persistence: a confirm-gated action always leaves an
        # authorization record. With a case active it is written inside the case
        # (<case>/logs/auth.jsonl) so it travels with the bundle; otherwise it
        # falls back to the per-user session log. The gate reads the dispatched
        # action, not the live selection: switching selection mid-run used to
        # drop the record for a confirm-gated action that had already run.
        dispatched = self._running_action or self._current_action
        if dispatched is not None and dispatched.get("confirm"):
            case_dir: pathlib.Path | None = None
            if self._case_id is not None and self._case_dir:
                candidate = pathlib.Path(self._case_dir)
                if candidate.is_dir():
                    case_dir = candidate
            intended_path: pathlib.Path | None = None
            try:
                from kokertechdfs.auth_log import (
                    CASE_LOG_RELATIVE_PATH,
                    _default_log_path,
                    append_auth_record,
                )

                intended_path = (
                    case_dir / CASE_LOG_RELATIVE_PATH
                    if case_dir is not None
                    else _default_log_path()
                )
                written_path = append_auth_record(
                    action_id=action_id,
                    device_serial=self._device_serial,
                    result=result,
                    case_dir=case_dir,
                )
            except Exception as exc:
                # The authorization record is the evidence that a high-risk
                # action was authorized; a missing line is indistinguishable
                # from an action that never happened. Never block the UI, but
                # never lose the failure either: report it and carry it in the
                # result, which is what the export writes.
                error = f"{type(exc).__name__}: {exc}"
                where = f"{intended_path}" if intended_path is not None else "the auth log"
                failure = {
                    "ok": False,
                    "error": error,
                    "path": str(intended_path) if intended_path is not None else None,
                }
                result["authorization_record"] = failure
                self._result_view.append_log(
                    "error", f"AUTHORIZATION RECORD NOT WRITTEN: {where} ({error})"
                )
                self._result_view.show_banner(
                    f"Authorization record not written: {where}", COLORS["error"]
                )
            else:
                result["authorization_record"] = {
                    "ok": True,
                    "path": str(written_path),
                }
        self._running_action = None
        self.action_finished.emit(action_id, result)

    # -- Close path -----------------------------------------------------------

    @property
    def is_finishing(self) -> bool:
        """True while the window is waiting for an in-flight action to return."""
        return self._finishing

    def finishing_summary(self) -> str | None:
        """Return ``"<action> on <serial>"`` for the running work, or ``None``.

        The main window calls this before closing a popup so quit and the
        case/project switch name the same thing the popup shows.
        """
        action = next(
            (lane.current_action for lane in self._scheduler.lanes if lane.current_action),
            None,
        )
        if action is None:
            return None
        return f"{action} on {self._device_serial or 'this target'}"

    def _pump_during_close(self) -> None:
        """Deliver results and run the loop once while the close path waits."""
        self._scheduler.check_idle()
        app = QApplication.instance()
        if app is not None:
            app.processEvents()

    def _begin_finishing_ui(self, lanes: tuple[Any, ...]) -> None:
        action = next((lane.current_action for lane in lanes if lane.current_action), None)
        summary = f"{action} on {self._device_serial or 'this target'}"
        self._finishing_label.setText(f"Finishing {summary}…")
        self._finishing_label.show()
        self._cancel_button.show()
        self._set_run_enabled(False)
        self._result_view.show_banner(f"Finishing {summary}…", COLORS["warning"])
        self._result_view.append_log(
            "info", f"Finishing {summary} before closing; queued actions are cancelled."
        )

    def _hide_finishing_ui(self) -> None:
        self._finishing_label.hide()
        self._cancel_button.hide()

    def _hide_finishing_ui_keep_message(self) -> None:
        """Drop the cancel offer: the wait is over, the thread is on its own."""
        self._cancel_button.hide()

    def cancel_finishing(self) -> None:
        """Stop at the action boundary instead of waiting out the grace period.

        The device call already in flight still returns — killing it would leave
        the target in an unknown state — but every action queued behind it is
        dropped instead of starting while the window is on its way out.
        """
        if not self._finishing:
            return
        self._scheduler.stop_lanes()
        action = next(
            (lane.current_action for lane in self._closing_lanes if lane.current_action), None
        )
        summary = f"{action} on {self._device_serial or 'this target'}" if action else None
        message = (
            f"Cancelling — {summary} will finish, queued actions will not start."
            if summary
            else "Cancelling — queued actions will not start."
        )
        self._finishing_label.setText(message)
        self._result_view.show_banner(message, COLORS["warning"])
        self._result_view.append_log("warning", message)

    def _on_grace_expired(self, lanes: tuple[Any, ...]) -> None:
        action = next((lane.current_action for lane in lanes if lane.current_action), None)
        summary = f"{action} on {self._device_serial or 'this target'}" if action else None
        message = (
            f"Stopping {summary} after it returns…"
            if summary
            else "Stopping the running action after it returns…"
        )
        self._finishing_label.setText(message)
        self._result_view.show_banner(message, COLORS["warning"])
        self._result_view.append_log("warning", message)

    def _close_when_lanes_are_idle(self) -> None:
        """Close the window once the work that outlived the wait has stopped."""
        self._scheduler.check_idle()
        if self._scheduler.has_pending_work(self._closing_lanes):
            return
        if self._export_orch.export_in_progress():
            return
        self._await_lanes_timer.stop()
        self.close()

    def closeEvent(self, event) -> None:  # noqa: N802 — Qt naming
        """Close the window without freezing the loop or orphaning a thread.

        ``WorkerLane.stop()`` ends a lane between actions, so an in-flight device
        call can take seconds to return.  This used to be spent inside a blocking
        ``scheduler.shutdown()``, which stopped the event loop for the whole 2 s +
        8 s schedule with nothing on screen.  The wait is the same now, but it is
        pumped: the banner names the action and the target, the window keeps
        painting, and Cancel drops the queue behind the running action.

        A lane that outlives the escalated wait keeps the window open — a window
        destroyed under a live ``QThread`` aborts the interpreter — and the timer
        closes it as soon as the action returns.
        """
        if self._finishing:
            event.ignore()
            return
        # A bundle export owns a thread too: cancel it and join it here, or the
        # window would be destroyed while the worker is still writing.
        if self._export_orch.export_in_progress():
            self._export_orch.cancel_export()
        export_joined = self._export_orch.wait_for_export(pump=self._pump_during_close)

        lanes = self._scheduler.begin_close()
        if not lanes:
            if export_joined:
                super().closeEvent(event)
            else:
                self._hold_open_for_export()
                event.ignore()
            return
        if not self._scheduler.has_pending_work(lanes):
            self._poll_timer.stop()
            self._scheduler.stop_lanes(lanes)
            self._scheduler.finish_lanes(lanes)
            if export_joined:
                super().closeEvent(event)
            else:
                self._hold_open_for_export()
                event.ignore()
            return

        self._finishing = True
        self._closing_lanes = lanes
        self._poll_timer.stop()
        self._begin_finishing_ui(lanes)
        try:
            still_running = self._scheduler.finish_lanes(
                lanes, pump=self._pump_during_close, on_grace_expired=self._on_grace_expired
            )
        finally:
            self._finishing = False

        if still_running or not self._export_orch.wait_for_export(
            pump=self._pump_during_close
        ):
            summary = self.finishing_summary() or "the running action"
            message = f"Still finishing {summary}; the window will close when it returns."
            self._finishing_label.setText(message)
            self._result_view.show_banner(message, COLORS["warning"])
            self._result_view.append_log("warning", message)
            self._hide_finishing_ui_keep_message()
            self._await_lanes_timer.start()
            event.ignore()
            return

        self._hide_finishing_ui()
        super().closeEvent(event)

    def _hold_open_for_export(self) -> None:
        """Keep the window while an export that outlived the cancel finishes."""
        message = "Still exporting the case bundle; the window will close when it stops."
        self._finishing_label.setText(message)
        self._finishing_label.show()
        self._result_view.show_banner(message, COLORS["warning"])
        self._await_lanes_timer.start()

    @property
    def action_list(self) -> QListWidget:
        return self._action_list

    @property
    def field_form(self) -> FieldForm:
        return self._form

    @property
    def result_view(self) -> ResultView:
        return self._result_view

    @property
    def last_result(self) -> dict[str, Any] | None:
        """Return the latest action result for export and tests."""
        return getattr(self, "_last_result", None)

    @property
    def description(self) -> QLabel:
        return self._description

    @property
    def run_button(self) -> QPushButton:
        return self._run_button
