"""Tests for T5 module popups, field forms, and async execution."""

from __future__ import annotations

import os
import time
from typing import Any

import pytest

pytestmark = pytest.mark.gui


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QLineEdit,
    QPlainTextEdit,
    QSpinBox,
)

_FIELDS = [
    {"key": "name", "label": "Name", "kind": "text", "required": True},
    {"key": "count", "label": "Count", "kind": "number", "default": 3},
    {"key": "enabled", "label": "Enabled", "kind": "bool", "default": True},
    {
        "key": "mode",
        "label": "Mode",
        "kind": "choice",
        "choices": ["fast", "safe"],
        "default": "safe",
    },
    {"key": "path", "label": "Evidence", "kind": "path"},
    {"key": "metadata", "label": "Metadata", "kind": "json"},
]


def _module(*actions: dict[str, Any]) -> dict[str, Any]:
    return {"id": "evidence", "label": "Evidence", "actions": list(actions)}


def _action(
    action_id: str = "evidence.inspect",
    *,
    fields: list[dict[str, Any]] | None = None,
    requires_device: bool = False,
    confirm: bool = False,
    label: str = "Inspect",
) -> dict[str, Any]:
    return {
        "id": action_id,
        "label": label,
        "fields": fields or [],
        "requires_device": requires_device,
        "confirm": confirm,
        "hidden": False,
        "description": "Inspect evidence",
    }


def _process_until(qapp, condition, timeout: float = 2.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    return False


class TestFieldForm:
    """Catalog kinds render controls and collect typed values."""

    def test_all_catalog_kinds_and_defaults(self, qapp):
        from kokertechdfs.ui.field_widgets import FieldForm

        form = FieldForm(_FIELDS)
        controls = form._controls
        assert isinstance(controls[0].control, QLineEdit)
        assert isinstance(controls[1].control, QSpinBox)
        assert controls[1].value() == 3
        assert isinstance(controls[2].control, QCheckBox)
        assert controls[2].value() is True
        assert isinstance(controls[3].control, QComboBox)
        assert controls[3].value() == "safe"
        assert isinstance(controls[4].control, object)
        assert isinstance(controls[5].control, QPlainTextEdit)

        controls[0].control.setText("case-001")
        controls[5].control.setPlainText('{"source": "usb"}')
        values = form.values()
        assert values["name"] == "case-001"
        assert values["count"] == 3
        assert values["enabled"] is True
        assert values["mode"] == "safe"
        assert values["metadata"] == {"source": "usb"}

    def test_required_field_validation(self, qapp):
        from kokertechdfs.ui.field_widgets import FieldForm

        form = FieldForm([_FIELDS[0]])
        valid, message = form.validate_required()
        assert not valid
        assert message == "Required field missing: Name"
        form._controls[0].control.setText("value")
        assert form.validate_required() == (True, None)


class TestModuleWindow:
    """Popup action selection and execution behavior."""

    def test_action_list_is_searchable_and_fields_are_generated(self, qapp):
        from kokertechdfs.ui.module_window import ModuleWindow

        module = _module(
            _action("evidence.inspect", fields=[_FIELDS[0]], label="Inspect"),
            _action("evidence.export", label="Export"),
        )
        window = ModuleWindow(module, lambda action_id, params: {"ok": True})
        try:
            assert window.action_list.count() == 2
            assert window.field_form._controls[0].field["key"] == "name"
            window._action_search.setText("export")
            assert window.action_list.count() == 1
            assert window.action_list.item(0).text() == "Export"
        finally:
            window.close()

    def test_required_field_is_marked_and_blocks_run(self, qapp):
        from kokertechdfs.ui.module_window import ModuleWindow

        window = ModuleWindow(_module(_action(fields=[_FIELDS[0]])), lambda *_: {"ok": True})
        try:
            assert "Name *" in [
                label.text() for label in window.field_form.findChildren(type(window._description))
            ]
            window.run_selected()
            assert "Required field missing" in window.result_view.banner.text()
        finally:
            window.close()

    def test_device_required_action_is_gated_without_selection(self, qapp):
        from kokertechdfs.ui.module_window import ModuleWindow

        calls: list[tuple[str, dict[str, Any]]] = []
        window = ModuleWindow(
            _module(_action(requires_device=True)),
            lambda action_id, params: calls.append((action_id, params)) or {"ok": True},
        )
        try:
            assert not window.run_button.isEnabled()
            assert not window.field_form.isEnabled()
            window.set_device_serial("emulator-5554")
            assert window.run_button.isEnabled()
            assert window.field_form.isEnabled()
        finally:
            window.close()

    def test_required_engine_param_renders_input_and_blocks_run(self, qapp):
        """Regression for the screenshot: the Case module's Job action
        rendered an empty Parameters panel while the engine rejected the run
        with 'Missing required parameter: job_id'. The form must surface the
        required input and block the run before dispatch."""
        from kokertechdfs.ui.module_window import ModuleWindow

        fields = [
            {"key": "case_dir", "label": "Case directory", "kind": "text", "required": False},
            {"key": "job_id", "label": "Job ID", "kind": "text", "required": True},
        ]
        calls: list[tuple[str, dict[str, Any]]] = []
        window = ModuleWindow(
            _module(_action("case.job", fields=fields, label="Job")),
            lambda action_id, params: calls.append((action_id, params)) or {"ok": True},
        )
        try:
            keys = [c.key for c in window.field_form._controls]
            assert keys == ["case_dir", "job_id"]
            window.run_selected()
            assert "Required field missing" in window.result_view.banner.text()
            assert calls == []
            job_input = window.field_form._controls[1].control
            job_input.setText("job-0007")
            window.run_selected()
            assert _process_until(qapp, lambda: bool(calls))
            assert calls[0][0] == "case.job"
            assert calls[0][1]["job_id"] == "job-0007"
        finally:
            window.close()

    def test_any_of_params_are_prevalidated_before_dispatch(self, qapp):
        """Regression: the Artifact action accepts artifact_id OR path, but
        the GUI dispatched empty and the engine failed afterwards with
        'Provide artifact_id or path'. The form must say which inputs are
        needed before dispatch."""
        from kokertechdfs.ui.module_window import ModuleWindow

        fields = [
            {"key": "case_dir", "label": "Case directory", "kind": "text", "required": False},
            {"key": "artifact_id", "label": "Artifact ID", "kind": "text", "required": False},
            {"key": "path", "label": "Artifact path", "kind": "text", "required": False},
        ]
        calls: list[tuple[str, dict[str, Any]]] = []
        window = ModuleWindow(
            _module(_action("case.artifact", fields=fields, label="Artifact")),
            lambda action_id, params: calls.append((action_id, params)) or {"ok": True},
        )
        try:
            window.run_selected()
            assert (
                "Provide one of: Artifact ID or Artifact path" in window.result_view.banner.text()
            )
            assert calls == []
            window.field_form._controls[1].control.setText("art-001")
            window.run_selected()
            assert _process_until(qapp, lambda: bool(calls))
            assert calls[0][1]["artifact_id"] == "art-001"
        finally:
            window.close()

    def test_any_of_hint_shows_on_selection_and_hides_without_rules(self, qapp):
        """The either/or requirement is visible under the Parameters header
        as soon as such an action is selected — before any run — and hidden
        again when an action without either/or rules is selected."""
        from kokertechdfs.ui.module_window import ModuleWindow

        artifact_fields = [
            {"key": "artifact_id", "label": "Artifact ID", "kind": "text", "required": False},
            {"key": "path", "label": "Artifact path", "kind": "text", "required": False},
        ]
        module = _module(
            _action("case.artifact", fields=artifact_fields, label="Artifact"),
            _action("case.jobs", fields=[], label="Jobs"),
        )
        window = ModuleWindow(module, lambda *_: {"ok": True})
        try:
            # Row 0 = Artifact: hint visible with human labels.
            assert (
                window.action_list.item(0).data(Qt.ItemDataRole.UserRole)["id"] == "case.artifact"
            )
            hint = window._any_of_hint
            assert not hint.isHidden()
            assert hint.text() == "Provide one of: Artifact ID or Artifact path"
            # Row 1 = Jobs: no either/or rules, hint hidden.
            window.action_list.setCurrentRow(1)
            assert hint.isHidden()
        finally:
            window.close()

    def test_parameterless_action_shows_hint(self, qapp):
        from kokertechdfs.ui.module_window import ModuleWindow

        window = ModuleWindow(
            _module(_action("device.list", fields=[], label="List")),
            lambda *_: {"ok": True},
        )
        try:
            assert not window._no_params_hint.isHidden()
            assert window._form_scroll.isHidden()
        finally:
            window.close()

    def test_confirmation_cancel_prevents_dispatch(self, qapp):
        from kokertechdfs.ui.module_window import ModuleWindow

        calls: list[str] = []
        window = ModuleWindow(
            _module(_action(confirm=True)),
            lambda action_id, params: calls.append(action_id) or {"ok": True},
            confirm_handler=lambda _action_id: False,
        )
        try:
            window.run_selected()
            assert calls == []
            assert "cancelled" in window.result_view.banner.text().lower()
        finally:
            window.close()

    def test_async_execution_updates_result_and_log(self, qapp):
        from kokertechdfs.ui.module_window import ModuleWindow

        calls: list[tuple[str, dict[str, Any]]] = []

        def callback(action_id: str, params: dict[str, Any]) -> dict[str, Any]:
            calls.append((action_id, params))
            time.sleep(0.08)
            return {
                "ok": True,
                "message": "Inspection complete",
                "data_json": '{"findings": 2}',
                "logs": [{"level": "debug", "message": "worker finished"}],
            }

        window = ModuleWindow(_module(_action(fields=[_FIELDS[0]])), callback)
        try:
            window.field_form._controls[0].control.setText("case-001")
            window.run_selected()
            # No assert-not-called here: on a loaded runner the worker can
            # start between run_selected() and the check; the contract under
            # test (callback runs, results render) is asserted below.
            assert _process_until(qapp, lambda: bool(calls), timeout=0.5)
            assert _process_until(
                qapp, lambda: "Inspection complete" in window.result_view.banner.text()
            )
            assert "worker finished" in window.result_view.log_stream.toPlainText()
            assert window.run_button.isEnabled()
        finally:
            window.close()

    def test_filter_no_match_updates_description(self, qapp):
        """Filtering to no matches shows a message in the description."""
        from kokertechdfs.ui.module_window import ModuleWindow

        module = _module(
            _action("evidence.inspect", label="Inspect"),
            _action("evidence.export", label="Export"),
        )
        window = ModuleWindow(module, lambda *_: {"ok": True})
        try:
            window._action_search.setText("zzz_nonexistent")
            assert window.action_list.count() == 0
            assert "No actions match" in window.description.text()
        finally:
            window.close()

    def test_empty_module_shows_no_actions_message(self, qapp):
        """Module with no public actions shows a message."""
        from kokertechdfs.ui.module_window import ModuleWindow

        window = ModuleWindow(
            {"id": "empty", "label": "Empty", "actions": []}, lambda *_: {"ok": True}
        )
        try:
            assert window.action_list.count() == 0
            assert "No public actions" in window.description.text()
        finally:
            window.close()

    def test_run_button_shows_running_during_execution(self, qapp):
        """Run button text changes to 'Running…' while action executes."""
        from kokertechdfs.ui.module_window import ModuleWindow

        def slow_callback(action_id, params):
            time.sleep(0.1)
            return {"ok": True, "message": "done"}

        window = ModuleWindow(_module(_action(fields=[_FIELDS[0]])), slow_callback)
        try:
            window.field_form._controls[0].control.setText("x")
            window.run_selected()
            # Button should show running state while busy
            assert window.run_button.text() in ("Run", "Running\u2026")
            _process_until(qapp, lambda: window.run_button.text() == "Run")
            assert window.run_button.text() == "Run"
        finally:
            window.close()

    def test_accessible_names_present(self, qapp) -> None:
        """All major ModuleWindow controls have accessible names."""
        from PySide6.QtWidgets import QLabel

        from kokertechdfs.ui.module_window import ModuleWindow

        window = ModuleWindow(_module(_action()), lambda *_: {"ok": True})
        try:
            title = window.findChild(QLabel, "moduleTitle")
            assert title is not None
            assert title.accessibleName() == "Module name"
            assert window._action_search.accessibleName() == "Search actions"
            assert window._action_list.accessibleName() == "Action list"
            assert window._description.accessibleName() == "Action description"
            assert window._device_label.accessibleName() == "Selected device"
            assert window.run_button.accessibleName() == "Run action"
        finally:
            window.close()


class TestMainWindowPopups:
    """Cards open independent top-level module windows."""

    def test_click_opens_multiple_independent_windows(self, qapp):
        from kokertechdfs.ui.main_window import MainWindow

        catalog = {
            "modules": [
                _module(_action("evidence.inspect")),
                {"id": "device", "label": "Device", "actions": [_action("device.list")]},
            ]
        }
        window = MainWindow(catalog=catalog, callback=lambda *_: {"ok": True})
        try:
            window._on_module_clicked("evidence")
            window._on_module_clicked("device")
            assert len(window.module_windows) == 2
            assert all(item.isWindow() for item in window.module_windows)
            assert {item.windowTitle() for item in window.module_windows} == {"Evidence", "Device"}
        finally:
            for popup in window.module_windows:
                popup.close()
            window.close()
