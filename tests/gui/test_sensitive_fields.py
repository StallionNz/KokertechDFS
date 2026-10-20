"""Tests for sensitive field annotations in the action catalog."""

from __future__ import annotations

import pytest

from kokertechdfs.ui.field_widgets import FieldControl, FieldForm

pytestmark = pytest.mark.gui


class TestFieldControlSensitive:
    """FieldControl reads the sensitive attribute from catalog fields."""

    def test_sensitive_true(self, qapp) -> None:
        field = {"key": "serial", "label": "Serial", "kind": "text", "sensitive": True}
        control = FieldControl(field)
        assert control.sensitive is True

    def test_sensitive_false(self, qapp) -> None:
        field = {"key": "name", "label": "Name", "kind": "text", "sensitive": False}
        control = FieldControl(field)
        assert control.sensitive is False

    def test_sensitive_none_default(self, qapp) -> None:
        field = {"key": "name", "label": "Name", "kind": "text"}
        control = FieldControl(field)
        assert control.sensitive is None


class TestFieldFormRedacted:
    """FieldForm.values_redacted() replaces sensitive values with [REDACTED]."""

    def test_sensitive_field_redacted(self, qapp) -> None:
        fields = [
            {"key": "serial", "label": "Serial", "kind": "text", "sensitive": True},
            {"key": "name", "label": "Name", "kind": "text", "sensitive": False},
        ]
        form = FieldForm(fields)
        form._controls[0].control.setText("emulator-5554")
        form._controls[1].control.setText("Test Device")

        redacted = form.values_redacted()
        assert redacted["serial"] == "[REDACTED]"
        assert redacted["name"] == "Test Device"

    def test_unannotated_field_not_redacted(self, qapp) -> None:
        fields = [
            {"key": "name", "label": "Name", "kind": "text"},
        ]
        form = FieldForm(fields)
        form._controls[0].control.setText("Test Device")

        redacted = form.values_redacted()
        assert redacted["name"] == "Test Device"

    def test_empty_fields_not_in_output(self, qapp) -> None:
        fields = [
            {"key": "serial", "label": "Serial", "kind": "text", "sensitive": True},
        ]
        form = FieldForm(fields)
        # Don't set any text

        redacted = form.values_redacted()
        assert "serial" not in redacted

    def test_normal_values_not_affected(self, qapp) -> None:
        fields = [
            {"key": "serial", "label": "Serial", "kind": "text", "sensitive": True},
            {"key": "path", "label": "Path", "kind": "text", "sensitive": False},
        ]
        form = FieldForm(fields)
        form._controls[0].control.setText("emulator-5554")
        form._controls[1].control.setText("/some/path")

        # values() should return the real values
        vals = form.values()
        assert vals["serial"] == "emulator-5554"
        assert vals["path"] == "/some/path"

        # values_redacted() should redact only the sensitive one
        redacted = form.values_redacted()
        assert redacted["serial"] == "[REDACTED]"
        assert redacted["path"] == "/some/path"
