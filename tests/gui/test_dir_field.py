"""Tests for path/directory-picker fields.

``path`` fields render as a read-only line edit with a Browse button;
clicking either the field itself or the button opens a file browser
(``QFileDialog.getOpenFileName``), and the picked file's size and
SHA-256 appear below the input.  ``case_dir`` fields open the case
browser dialog (existing cases + a plain-folder fallback); picking a
directory emits ``directoryChosen`` so the owning :class:`FieldForm`
can auto-fill ``case_id``/``title``/``examiner`` from the selected
case's manifest.  Generic ``dir``-kind fields keep the plain
``QFileDialog`` folder browser.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import weakref
from pathlib import Path

import pytest

pytestmark = pytest.mark.gui


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QLabel,
    QLineEdit,
    QPushButton,
)

import kokertechdfs.ui.case_browser as case_browser_mod
from kokertechdfs.ui.field_widgets import FieldControl, FieldForm


def _qapp():
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        app = QApplication([])
    return app


def _process_until(qapp, condition, timeout: float = 5.0) -> bool:
    """Pump the Qt event loop until ``condition`` holds (async hash results)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    return False


def _make_case(root: Path, case_id: str, *, title: str = "", examiner: str = "") -> Path:
    """Create a minimal case workspace on disk and return its directory."""
    case_dir = root / case_id
    case_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict = {"case_id": case_id}
    if title:
        manifest["title"] = title
    if examiner:
        manifest["examiner"] = examiner
    (case_dir / "case_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return case_dir


class _FakeCaseBrowser:
    """Class stand-in for CaseBrowserDialog.

    Tests seed the class attributes before patching; each constructed
    instance copies them, so the dialog code path (which reads
    ``CaseBrowserDialog.DialogCode`` off the class) works unchanged.
    """

    DialogCode = QDialog.DialogCode
    browsed_dir: Path | None = None
    selected_case = None
    result = QDialog.DialogCode.Accepted
    last_kwargs: dict = {}

    def __init__(self, **kwargs) -> None:
        type(self).last_kwargs = kwargs
        self.case_root = kwargs.get("case_root")
        self.folder_browse = kwargs.get("folder_browse", False)
        self.parent = kwargs.get("parent")
        self.browsed_dir = type(self).browsed_dir
        self.selected_case = type(self).selected_case
        self.result = type(self).result

    def exec(self) -> QDialog.DialogCode:
        return self.result


def _patch_browser(monkeypatch) -> None:
    """Reset the fake and patch it in place of the real dialog."""
    _FakeCaseBrowser.browsed_dir = None
    _FakeCaseBrowser.selected_case = None
    _FakeCaseBrowser.result = QDialog.DialogCode.Accepted
    _FakeCaseBrowser.last_kwargs = {}
    monkeypatch.setattr(case_browser_mod, "CaseBrowserDialog", _FakeCaseBrowser)


class TestCaseDirField:
    """case_dir fields render a case-browser control."""

    def test_case_dir_renders_readonly_line_and_browse(self, qapp) -> None:
        field = {"key": "case_dir", "label": "Case directory", "kind": "text"}
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "dirInput")
        assert line is not None
        assert line.isReadOnly()
        browse = control.control.findChild(QPushButton, "browseButton")
        assert browse is not None
        assert browse.text() == "Browse"
        assert control.value() == ""

    def test_plain_text_field_is_not_a_dir_picker(self, qapp) -> None:
        field = {"key": "output", "label": "Output", "kind": "text"}
        control = FieldControl(field)
        assert control.control.findChild(QLineEdit, "dirInput") is None
        assert isinstance(control.control, QLineEdit)
        assert not control.control.isReadOnly()

    def test_default_directory_is_shown(self, qapp) -> None:
        field = {"key": "case_dir", "label": "Case directory", "kind": "text", "default": "./cases"}
        control = FieldControl(field)
        assert control.value() == "./cases"

    def test_browse_button_opens_case_browser_and_sets_dir(
        self, qapp, monkeypatch, tmp_path
    ) -> None:
        """The Browse button opens the case browser and writes the pick."""
        picked = tmp_path / "CASE-0001"
        picked.mkdir()
        _patch_browser(monkeypatch)
        _FakeCaseBrowser.browsed_dir = picked

        field = {"key": "case_dir", "label": "Case directory", "kind": "text"}
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "dirInput")
        browse = control.control.findChild(QPushButton, "browseButton")

        browse.click()
        assert line.text() == str(picked)
        assert control.value() == str(picked)

    def test_clicking_the_field_opens_case_browser(self, qapp, monkeypatch, tmp_path) -> None:
        """Clicking the input itself (not just Browse) opens the browser."""
        picked = tmp_path / "CASE-0002"
        picked.mkdir()
        _patch_browser(monkeypatch)
        _FakeCaseBrowser.browsed_dir = picked

        field = {"key": "case_dir", "label": "Case directory", "kind": "text"}
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "dirInput")

        line.clicked.emit()
        assert line.text() == str(picked)

    def test_case_browser_opens_in_folder_browse_mode(self, qapp, monkeypatch, tmp_path) -> None:
        """The dialog is requested with folder_browse=True so it offers the
        plain-folder fallback and hides the New Case shortcut."""
        _patch_browser(monkeypatch)
        _FakeCaseBrowser.result = QDialog.DialogCode.Rejected

        field = {"key": "case_dir", "label": "Case directory", "kind": "text"}
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "dirInput")
        line.clicked.emit()

        assert _FakeCaseBrowser.last_kwargs.get("folder_browse") is True
        assert line.text() == ""  # cancelled — field untouched

    def test_selecting_existing_case_sets_dir(self, qapp, monkeypatch, tmp_path) -> None:
        """Picking an existing case row fills the field with its directory."""
        case_dir = _make_case(tmp_path, "CASE-0003", title="Alpha")
        _patch_browser(monkeypatch)
        from kokertechdfs.ui.case_context_dialog import ActiveCase

        _FakeCaseBrowser.selected_case = ActiveCase(
            case_id="CASE-0003", label="Alpha", case_dir=case_dir
        )

        field = {"key": "case_dir", "label": "Case directory", "kind": "text"}
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "dirInput")
        browse = control.control.findChild(QPushButton, "browseButton")

        browse.click()
        assert line.text() == str(case_dir)

    def test_case_root_switches_to_sibling_neighborhood(self, qapp, monkeypatch, tmp_path) -> None:
        """When the current value is an existing case workspace, the browser
        scans its parent so sibling cases are listed."""
        root = tmp_path / "cases"
        current = _make_case(root, "CASE-0004")
        _patch_browser(monkeypatch)
        _FakeCaseBrowser.result = QDialog.DialogCode.Rejected

        field = {
            "key": "case_dir",
            "label": "Case directory",
            "kind": "text",
            "default": str(current),
        }
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "dirInput")
        line.clicked.emit()

        assert _FakeCaseBrowser.last_kwargs.get("case_root") == root


class TestPathField:
    """path-kind fields render a read-only file-picker control."""

    def test_path_field_renders_readonly_line_and_browse(self, qapp) -> None:
        field = {"key": "input_file", "label": "Input file", "kind": "path"}
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "pathInput")
        assert line is not None
        assert line.isReadOnly()
        browse = control.control.findChild(QPushButton, "browseButton")
        assert browse is not None
        assert control.value() == ""

    def test_path_field_shows_default(self, qapp) -> None:
        field = {"key": "input_file", "label": "Input file", "kind": "path", "default": "a.json"}
        control = FieldControl(field)
        assert control.value() == "a.json"

    def test_path_browse_button_sets_file(self, qapp, monkeypatch) -> None:
        field = {"key": "input_file", "label": "Input file", "kind": "path"}
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "pathInput")
        browse = control.control.findChild(QPushButton, "browseButton")

        monkeypatch.setattr(
            QFileDialog, "getOpenFileName", staticmethod(lambda *_: ("/picked/file.json", ""))
        )
        browse.click()
        assert line.text() == "/picked/file.json"
        assert control.value() == "/picked/file.json"

    def test_clicking_the_path_field_opens_file_browser(self, qapp, monkeypatch) -> None:
        """Clicking the path input itself (not just Browse) opens the picker."""
        field = {"key": "input_file", "label": "Input file", "kind": "path"}
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "pathInput")

        monkeypatch.setattr(
            QFileDialog, "getOpenFileName", staticmethod(lambda *_: ("/chosen/file.apk", ""))
        )
        line.clicked.emit()
        assert line.text() == "/chosen/file.apk"

    def test_path_cancel_leaves_field_unchanged(self, qapp, monkeypatch) -> None:
        field = {"key": "input_file", "label": "Input file", "kind": "path", "default": "keep.me"}
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "pathInput")

        monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *_: ("", "")))
        line.clicked.emit()
        assert line.text() == "keep.me"

    def test_path_starts_at_existing_file_parent(self, qapp, monkeypatch, tmp_path) -> None:
        """The file dialog opens in the parent of an existing file value."""
        target = tmp_path / "evidence.pcap"
        target.write_bytes(b"x")
        field = {"key": "input_file", "label": "Input file", "kind": "path", "default": str(target)}
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "pathInput")

        calls: list[str] = []

        def fake_dialog(parent, title, start_dir=""):
            calls.append(start_dir)
            return (str(target), "")

        monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(fake_dialog))
        line.clicked.emit()
        assert calls == [str(tmp_path)]

    def test_catalog_artifact_path_renders_file_picker(self, qapp) -> None:
        """The Case module's Artifact action path field (from the real
        generated catalog) renders as a click-to-browse file picker."""
        from dfs_headless_cli.action_field_specs import ACTION_FIELD_SPECS

        fields = list(ACTION_FIELD_SPECS["case.artifact"])
        path_field = next(f for f in fields if f["key"] == "path")
        control = FieldControl(path_field)
        line = control.control.findChild(QLineEdit, "pathInput")
        assert line is not None
        assert line.isReadOnly()
        browse = control.control.findChild(QPushButton, "browseButton")
        assert browse is not None
        assert control.value() == ""

    def test_pick_shows_size_and_hash(self, qapp, monkeypatch, tmp_path) -> None:
        """After picking a file, the field shows its size and SHA-256."""
        target = tmp_path / "evidence.bin"
        target.write_bytes(b"hello world")
        expected_sha = hashlib.sha256(b"hello world").hexdigest()
        field = {"key": "input_file", "label": "Input file", "kind": "path"}
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "pathInput")
        browse = control.control.findChild(QPushButton, "browseButton")
        monkeypatch.setattr(
            QFileDialog, "getOpenFileName", staticmethod(lambda *_: (str(target), ""))
        )

        browse.click()
        info = control.control.findChild(QLabel, "fileInfoLabel")
        assert line.text() == str(target)
        assert _process_until(
            qapp,
            lambda: (
                not info.isHidden() and "sha256:" in info.text() and expected_sha in info.text()
            ),
        )
        assert str(target.stat().st_size) in info.text()
        # The worker cleans itself up after finishing.
        from kokertechdfs.ui.field_widgets import _RUNNING_FILE_WORKERS

        assert _process_until(qapp, lambda: not _RUNNING_FILE_WORKERS)

    def test_existing_default_shows_info(self, qapp, tmp_path) -> None:
        """A default that is a real file gets hashed on form construction."""
        target = tmp_path / "known.bin"
        target.write_bytes(b"data")
        field = {"key": "input_file", "label": "Input file", "kind": "path", "default": str(target)}
        control = FieldControl(field)
        info = control.control.findChild(QLabel, "fileInfoLabel")
        assert _process_until(qapp, lambda: not info.isHidden() and "sha256:" in info.text())
        assert hashlib.sha256(b"data").hexdigest() in info.text()

    def test_cleared_value_hides_info(self, qapp, tmp_path) -> None:
        """Clearing the field hides the size/hash readout."""
        target = tmp_path / "temp.bin"
        target.write_bytes(b"x")
        field = {"key": "input_file", "label": "Input file", "kind": "path", "default": str(target)}
        control = FieldControl(field)
        info = control.control.findChild(QLabel, "fileInfoLabel")
        assert _process_until(qapp, lambda: not info.isHidden())
        line = control.control.findChild(QLineEdit, "pathInput")
        line.setText("")
        assert info.isHidden()
        assert info.text() == ""

    def test_stale_hash_result_is_ignored(self, qapp, tmp_path) -> None:
        """A hash from a superseded selection never overwrites the label."""
        from kokertechdfs.ui.field_widgets import _apply_file_info

        field = {"key": "input_file", "label": "Input file", "kind": "path"}
        control = FieldControl(field)
        info = control.control.findChild(QLabel, "fileInfoLabel")
        info.setText("keep me")
        info.show()
        control._info_token = "newer/path"
        _apply_file_info(weakref.ref(control), "older/path", (1, "deadbeef"))
        assert info.text() == "keep me"


class TestFileInfoHelpers:
    """Pure size/hash helpers used by the path-field readout."""

    def test_size_and_hash_of_file(self, tmp_path) -> None:
        from kokertechdfs.ui.field_widgets import _file_size_and_sha256

        target = tmp_path / "a.txt"
        target.write_bytes(b"abc")
        size, sha = _file_size_and_sha256(str(target))
        assert size == 3
        assert sha == hashlib.sha256(b"abc").hexdigest()

    def test_missing_path_returns_none(self, tmp_path) -> None:
        from kokertechdfs.ui.field_widgets import _file_size_and_sha256

        assert _file_size_and_sha256(str(tmp_path / "nope.bin")) is None

    def test_directory_returns_none(self, tmp_path) -> None:
        from kokertechdfs.ui.field_widgets import _file_size_and_sha256

        assert _file_size_and_sha256(str(tmp_path)) is None

    def test_format_bytes(self) -> None:
        from kokertechdfs.ui.field_widgets import _format_bytes

        assert _format_bytes(512) == "512 B"
        assert _format_bytes(1536) == "1.5 KiB"
        assert _format_bytes(5 * 1024 * 1024) == "5.0 MiB"


class TestDirKindField:
    """Generic dir-kind fields keep the plain folder picker."""

    def test_dir_kind_browse_button_sets_directory(self, qapp, monkeypatch) -> None:
        field = {"key": "output_dir", "label": "Output directory", "kind": "dir"}
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "dirInput")
        browse = control.control.findChild(QPushButton, "browseButton")

        monkeypatch.setattr(
            QFileDialog, "getExistingDirectory", staticmethod(lambda *_: "/picked/folder")
        )
        browse.click()
        assert line.text() == "/picked/folder"
        assert control.value() == "/picked/folder"

    def test_dir_kind_clicking_the_field_opens_folder_browser(self, qapp, monkeypatch) -> None:
        field = {"key": "output_dir", "label": "Output directory", "kind": "dir"}
        control = FieldControl(field)
        line = control.control.findChild(QLineEdit, "dirInput")

        monkeypatch.setattr(
            QFileDialog, "getExistingDirectory", staticmethod(lambda *_: "/chosen/folder")
        )
        line.clicked.emit()
        assert line.text() == "/chosen/folder"


class TestFormAutoFill:
    """Picking a case directory auto-fills case_id/title/examiner."""

    def _form(self) -> tuple[FieldForm, FieldControl, QLineEdit]:
        fields = [
            {"key": "case_dir", "label": "Case directory", "kind": "text"},
            {"key": "case_id", "label": "Case ID", "kind": "text"},
            {"key": "examiner", "label": "Examiner", "kind": "text", "default": "Examiner"},
            {"key": "title", "label": "Title", "kind": "text"},
        ]
        form = FieldForm(fields)
        dir_control = next(c for c in form._controls if c.key == "case_dir")
        line = dir_control.control.findChild(QLineEdit, "dirInput")
        return form, dir_control, line

    def test_pick_existing_case_fills_all_fields(self, qapp, tmp_path) -> None:
        case_dir = _make_case(tmp_path, "CASE-0001", title="Alpha", examiner="Agent X")
        form, _, line = self._form()

        line.setText(str(case_dir))
        form._on_case_dir_chosen(str(case_dir))

        values = form.values()
        assert values["case_dir"] == str(case_dir)
        assert values["case_id"] == "CASE-0001"
        assert values["title"] == "Alpha"
        assert values["examiner"] == "Agent X"

    def test_pick_case_folder_without_manifest_uses_folder_name(self, qapp, tmp_path) -> None:
        folder = tmp_path / "CASE-BRAND-NEW"
        folder.mkdir()
        form, _, line = self._form()

        line.setText(str(folder))
        form._on_case_dir_chosen(str(folder))

        values = form.values()
        assert values["case_id"] == "CASE-BRAND-NEW"
        assert "title" not in values  # untouched
        assert values["examiner"] == "Examiner"  # default survives

    def test_pick_plain_folder_clears_case_id(self, qapp, tmp_path) -> None:
        folder = tmp_path / "my-workspace"
        folder.mkdir()
        form, _, line = self._form()

        line.setText(str(folder))
        form._on_case_dir_chosen(str(folder))

        values = form.values()
        assert values["case_dir"] == str(folder)
        assert "case_id" not in values  # cleared — engine will generate

    def test_signal_wiring_emits_chosen_path(self, qapp, tmp_path) -> None:
        """The case_dir control's directoryChosen signal drives the autofill."""
        case_dir = _make_case(tmp_path, "CASE-0002", title="Bravo")
        form, dir_control, _ = self._form()

        dir_control.directoryChosen.emit(str(case_dir))

        values = form.values()
        assert values["case_id"] == "CASE-0002"
        assert values["title"] == "Bravo"
