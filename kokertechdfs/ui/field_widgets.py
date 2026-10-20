"""Catalog-driven field widgets for module action forms.

Generates input forms from an action's ``fields`` metadata in the
action catalog.  Each field becomes a typed widget (text, number,
boolean, choice, JSON editor, file path picker, or directory picker)
with automatic labeling, default values, and required-field
validation.

Key classes:

- :class:`FieldControl` — a labeled input widget for a single catalog
field.  Supports kinds: ``text``, ``number``, ``bool``, ``choice``,
``json``, ``path``, ``dir``.  ``path`` fields render as a read-only
  file picker: clicking the field or its Browse button opens a file
  browser dialog, and the picked file's size and SHA-256 appear below
  the input (hashed on a background thread).  ``dir`` fields render as
  a read-only directory picker: clicking the field or its Browse
  button opens a folder browser dialog.
  ``case_dir`` fields instead open the :class:`CaseBrowserDialog`
  (existing cases plus a plain-folder fallback) and emit
  :attr:`FieldControl.directoryChosen` with the picked path.

- :class:`FieldForm` — a vertical layout of :class:`FieldControl`
widgets.  Collects values via :meth:`values()` and validates
required fields via :meth:`validate_required()`.  When a form
contains a ``case_dir`` field, picking a directory auto-fills
sibling ``case_id``/``title``/``examiner`` fields from the selected
case's ``case_manifest.json`` (or the ``CASE-*`` folder name).

Usage::

    from kokertechdfs.ui.field_widgets import FieldForm

    fields = action["fields"]  # from the action catalog
    form = FieldForm(fields)
    params = form.values()  # {"key": value, ...}
    valid, error = form.validate_required()
    if not valid:
        print(error)  # "Required field missing: Serial"
"""

from __future__ import annotations

import hashlib
import json
import weakref
from pathlib import Path
from typing import Any, cast

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


class _BrowseLineEdit(QLineEdit):
    """Read-only line edit that emits ``clicked`` when the user presses it.

    Used for file-path and directory fields so clicking the input itself
    opens the corresponding browser instead of the user having to find
    the Browse button.
    """

    clicked = Signal()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


def _file_size_and_sha256(path: str) -> tuple[int, str] | None:
    """Return ``(size_bytes, sha256 hexdigest)`` for a readable file.

    Returns ``None`` when the path is not a readable file (missing,
    a directory, or an I/O error mid-read).
    """
    try:
        if not Path(path).is_file():
            return None
        size = Path(path).stat().st_size
        digest = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 16), b""):
                digest.update(chunk)
    except OSError:
        return None
    return size, digest.hexdigest()


def _format_bytes(size: int) -> str:
    """Human-readable byte count (e.g. ``1.2 MiB``)."""
    value = float(size)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024 or unit == "TiB":
            return f"{int(value)} B" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"  # pragma: no cover — loop always returns


class _FileInfoWorker(QThread):
    """Compute a file's size and SHA-256 off the GUI thread.

    Emits ``computed(path, result)`` where ``result`` is
    ``(size_bytes, sha256_hex)`` or ``None`` when the file is
    unreadable.  The emitted ``path`` lets the receiver discard stale
    results after a newer selection replaced this one.
    """

    computed = Signal(str, object)

    def __init__(self, path: str) -> None:
        super().__init__()
        self._path = path

    def run(self) -> None:
        self.computed.emit(self._path, _file_size_and_sha256(self._path))


#: Workers are referenced here (not by the owning widget) so a form
#: rebuild that deletes a field control mid-hash cannot destroy a running
#: QThread.  Each worker removes itself on ``finished``.
_RUNNING_FILE_WORKERS: set[_FileInfoWorker] = set()


def _apply_file_info(
    control_ref: weakref.ReferenceType[FieldControl],
    path: str,
    result: object,
) -> None:
    """Main-thread slot: show size + hash under the path field.

    Runs via a weak reference so a deleted control neither keeps the
    hash machinery alive nor crashes when a late result arrives.
    """
    control = control_ref()
    if control is None or control._info_token != path:
        return  # widget gone, or a newer selection superseded this hash
    label = control._file_info_label
    if label is None:
        return
    try:
        if result is None:
            label.setText("")
            label.hide()
            return
        size_bytes, sha256 = cast(tuple[int, str], result)
        text = f"{_format_bytes(size_bytes)} \u00b7 sha256: {sha256}"
        label.setText(text)
        label.setToolTip(f"Size: {_format_bytes(size_bytes)}  SHA-256: {sha256}")
        label.show()
    except RuntimeError:
        return  # the label's C++ object was destroyed while hashing


from kokertechdfs.theme.tokens import COLORS, FONT_SIZE_SM


class FieldControl(QWidget):
    """A labeled catalog field with a typed value accessor.

    Attributes:
        sensitive: Tri-state sensitivity from the catalog.
            ``True`` = PII/credentials/device identifiers.
            ``False`` = safe to display freely.
            ``None`` = unannotated (treated as ``False`` by the GUI).
        directoryChosen: Emitted with the picked path after the operator
            selects a directory for a ``case_dir``/``dir`` field.
    """

    directoryChosen = Signal(str)

    def __init__(self, field: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.field = field
        self.key = str(field.get("key", "value"))
        self.kind = str(field.get("kind", "text"))
        self.required = bool(field.get("required", False))
        self.sensitive: bool | None = field.get("sensitive")
        self.control = self._build_control()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        label = QLabel(self._label_text())
        label.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;")
        # Tooltip from catalog metadata
        desc = str(self.field.get("description", "")) or self.key
        hint = self.key
        if self.required:
            hint += " (required)"
        if self.sensitive:
            hint += " — sensitive data"
        if desc != self.key:
            hint = f"{desc}\n{hint}"
        label.setToolTip(hint)
        layout.addWidget(label)
        layout.addWidget(self.control)

    def _label_text(self) -> str:
        label = str(self.field.get("label", self.key))
        return f"{label} *" if self.required else label

    def _build_control(self) -> QWidget:
        default = self.field.get("default")
        if self.kind == "number":
            control = QSpinBox()
            control.setRange(-2_147_483_648, 2_147_483_647)
            if isinstance(default, (int, float)) and not isinstance(default, bool):
                control.setValue(int(default))
            return control
        if self.kind == "bool":
            control = QCheckBox("Enabled")
            control.setChecked(bool(default))
            return control
        if self.kind == "choice":
            control = QComboBox()
            choices = [str(choice) for choice in self.field.get("choices", [])]
            control.addItems(choices)
            if default is not None and str(default) in choices:
                control.setCurrentText(str(default))
            return control
        if self.kind == "json":
            control = QPlainTextEdit()
            control.setPlaceholderText('{"key": "value"}')
            if default is not None:
                control.setPlainText(json.dumps(default, indent=2, default=str))
            return control
        if self.kind == "path":
            container = QWidget()
            container_layout = QVBoxLayout(container)
            container_layout.setContentsMargins(0, 0, 0, 0)
            container_layout.setSpacing(2)
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            line = _BrowseLineEdit()
            line.setObjectName("pathInput")
            line.setReadOnly(True)
            line.setPlaceholderText("Select a file\u2026")
            line.setToolTip("Click to browse for the file")
            line.clicked.connect(lambda: self._browse_path(line))
            browse = QPushButton("Browse")
            browse.setObjectName("browseButton")
            browse.setToolTip("Open a file picker to select the input file")
            browse.clicked.connect(lambda: self._browse_path(line))
            row_layout.addWidget(line, 1)
            row_layout.addWidget(browse)
            # Size + SHA-256 readout for the picked file, hashed on a
            # background thread so huge evidence files don't freeze the UI.
            info_label = QLabel("")
            info_label.setObjectName("fileInfoLabel")
            info_label.setAccessibleName("Selected file size and hash")
            info_label.setStyleSheet(f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px;")
            info_label.hide()
            self._file_info_label = info_label
            self._info_token = ""
            line.textChanged.connect(self._refresh_file_info)
            line.setText("" if default is None else str(default))
            container_layout.addWidget(row)
            container_layout.addWidget(info_label)
            return container
        if self.kind == "dir":
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            line = _BrowseLineEdit()
            line.setObjectName("dirInput")
            line.setReadOnly(True)
            line.setText("" if default is None else str(default))
            line.setPlaceholderText("Select a folder\u2026")
            line.setToolTip("Click to browse for the directory")
            line.clicked.connect(lambda: self._browse_directory(line))
            browse = QPushButton("Browse")
            browse.setObjectName("browseButton")
            browse.setToolTip("Open a folder picker to select the directory")
            browse.clicked.connect(lambda: self._browse_directory(line))
            row_layout.addWidget(line, 1)
            row_layout.addWidget(browse)
            return row
        if self.key == "case_dir":
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            line = _BrowseLineEdit()
            line.setObjectName("dirInput")
            line.setReadOnly(True)
            line.setText("" if default is None else str(default))
            line.setPlaceholderText("Select a case folder\u2026")
            line.setToolTip("Click to browse existing cases or pick a folder")
            line.clicked.connect(lambda: self._browse_case_directory(line))
            browse = QPushButton("Browse")
            browse.setObjectName("browseButton")
            browse.setToolTip("Browse existing cases or pick a folder")
            browse.clicked.connect(lambda: self._browse_case_directory(line))
            row_layout.addWidget(line, 1)
            row_layout.addWidget(browse)
            return row

        control = QLineEdit()
        control.setText("" if default is None else str(default))
        return control

    def _browse_path(self, line: QLineEdit) -> None:
        """Open a file browser and put the chosen file into ``line``.

        Starts the dialog in the current value's directory when the
        current value is an existing file or folder, so re-picking
        lands in the right place.
        """
        start_dir = line.text().strip()
        if start_dir:
            start = Path(start_dir)
            if start.is_file():
                start_dir = str(start.parent)
            elif not start.is_dir():
                start_dir = ""
        selected, _ = QFileDialog.getOpenFileName(self, "Select file", start_dir)
        if selected:
            line.setText(selected)

    def _refresh_file_info(self, path: str) -> None:
        """Start (or clear) the size/hash readout for the picked file.

        Hashing runs on a background thread; the result only updates the
        label if this selection is still the current one when it lands.
        """
        label = getattr(self, "_file_info_label", None)
        if label is None:
            return
        self._info_token = path
        if not path or not Path(path).is_file():
            label.setText("")
            label.hide()
            return
        label.setText("Reading file info\u2026")
        label.show()
        worker = _FileInfoWorker(path)
        _RUNNING_FILE_WORKERS.add(worker)
        # ``weakref.ReferenceType`` is invariant, so the ``Self`` reference is
        # narrowed explicitly to the class the slot is annotated with.
        control_ref = cast(weakref.ReferenceType[FieldControl], weakref.ref(self))
        worker.computed.connect(lambda p, result, ref=control_ref: _apply_file_info(ref, p, result))
        worker.finished.connect(
            lambda w=worker: (_RUNNING_FILE_WORKERS.discard(w), w.deleteLater())
        )
        worker.start()

    def _browse_directory(self, line: QLineEdit) -> None:
        """Open a plain folder browser and put the chosen directory into ``line``.

        Starts the dialog in the current value when it is an existing
        directory, so re-picking lands in the right place.
        """
        start_dir = line.text().strip()
        if not Path(start_dir).is_dir():
            start_dir = ""
        selected = QFileDialog.getExistingDirectory(self, "Select directory", start_dir)
        if selected:
            line.setText(selected)
            self.directoryChosen.emit(selected)

    def _browse_case_directory(self, line: QLineEdit) -> None:
        """Open the case browser for a ``case_dir`` field.

        The dialog lists existing cases under the case root and offers a
        plain-folder fallback.  On a pick, the chosen directory is
        written into ``line`` and :attr:`directoryChosen` is emitted so
        the owning :class:`FieldForm` can auto-fill sibling fields
        (case_id, title, examiner) from the selected case's manifest.

        The case root defaults to ``~/Documents/KokertechDFS/cases`` and
        switches to the current value's parent when the current value is
        itself an existing case workspace, so re-picking a sibling case
        lists the right neighborhood.
        """
        from kokertechdfs.ui.case_browser import CaseBrowserDialog

        case_root = _default_case_root()
        current = line.text().strip()
        if current:
            current_path = Path(current)
            if current_path.is_dir() and (current_path / "case_manifest.json").is_file():
                case_root = current_path.parent
        dlg = CaseBrowserDialog(case_root=case_root, folder_browse=True, parent=self)
        if dlg.exec() != CaseBrowserDialog.DialogCode.Accepted:
            return
        if dlg.browsed_dir is not None:
            selected = str(dlg.browsed_dir)
        elif dlg.selected_case is not None and dlg.selected_case.case_dir is not None:
            selected = str(dlg.selected_case.case_dir)
        else:
            return
        line.setText(selected)
        self.directoryChosen.emit(selected)

    def value(self) -> Any:
        """Return the control value converted to the catalog kind."""
        if self.kind == "number":
            return cast(QSpinBox, self.control).value()
        if self.kind == "bool":
            return cast(QCheckBox, self.control).isChecked()
        if self.kind == "choice":
            return cast(QComboBox, self.control).currentText()
        if self.kind == "json":
            raw = cast(QPlainTextEdit, self.control).toPlainText().strip()
            if not raw:
                return None
            return json.loads(raw)
        if self.kind == "path":
            line = self.control.findChild(QLineEdit, "pathInput")
            return line.text() if line is not None else ""
        if self.kind == "dir" or self.key == "case_dir":
            line = self.control.findChild(QLineEdit, "dirInput")
            return line.text() if line is not None else ""
        return cast(QLineEdit, self.control).text()

    def has_value(self) -> bool:
        """Return whether a required field has a usable value."""
        value = self.value()
        return value is not None and (not isinstance(value, str) or bool(value.strip()))

    def set_value(self, value: Any) -> None:
        """Programmatically set the control's value (used for auto-fill)."""
        if self.kind == "number":
            cast(QSpinBox, self.control).setValue(int(value))
        elif self.kind == "bool":
            cast(QCheckBox, self.control).setChecked(bool(value))
        elif self.kind == "choice":
            cast(QComboBox, self.control).setCurrentText(str(value))
        elif self.kind == "json":
            cast(QPlainTextEdit, self.control).setPlainText(
                json.dumps(value, indent=2, default=str)
            )
        elif self.kind == "path" or self.kind == "dir" or self.key == "case_dir":
            name = "pathInput" if self.kind == "path" else "dirInput"
            line = self.control.findChild(QLineEdit, name)
            if line is not None:
                line.setText("" if value is None else str(value))
        else:
            cast(QLineEdit, self.control).setText("" if value is None else str(value))


class FieldForm(QWidget):
    """Vertical form generated from an action's ``fields`` metadata."""

    def __init__(self, fields: list[dict[str, Any]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._controls: list[FieldControl] = []
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(8)
        self.set_fields(fields)

    def set_fields(self, fields: list[dict[str, Any]]) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item is None:  # unreachable while count() is non-zero
                break
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._controls = [FieldControl(field, self) for field in fields]
        for control in self._controls:
            self._layout.addWidget(control)
        self._layout.addStretch()
        self._wire_case_dir_autofill()

    def _wire_case_dir_autofill(self) -> None:
        """Connect the case_dir control so picked cases fill sibling fields."""
        for control in self._controls:
            if control.key == "case_dir":
                control.directoryChosen.connect(self._on_case_dir_chosen)
                break

    def _on_case_dir_chosen(self, path: str) -> None:
        """Auto-fill case_id/title/examiner from the picked case directory.

        ``case_id`` always follows the picked folder: the manifest's id,
        else the ``CASE-*`` folder name, else cleared (the engine then
        generates one).  ``title``/``examiner`` are only overwritten when
        the manifest provides real values, so manual entries survive a
        re-pick of a brand-new folder.
        """
        case_dir = Path(path)
        manifest = _load_manifest(case_dir)
        case_id = _resolve_case_id(case_dir, manifest)
        by_key = {control.key: control for control in self._controls}
        if "case_id" in by_key:
            by_key["case_id"].set_value(case_id)
        if manifest:
            title = str(manifest.get("title", "")).strip()
            examiner = str(manifest.get("examiner", "")).strip()
            if title and "title" in by_key:
                by_key["title"].set_value(title)
            if examiner and "examiner" in by_key:
                by_key["examiner"].set_value(examiner)

    def values(self) -> dict[str, Any]:
        """Collect non-empty values keyed by catalog field key."""
        values: dict[str, Any] = {}
        for control in self._controls:
            value = control.value()
            if value is not None and value != "":
                values[control.key] = value
        return values

    def values_redacted(self) -> dict[str, Any]:
        """Return values with sensitive fields replaced by ``[REDACTED]``.

        Used in demo mode to prevent PII/credentials/device identifiers
        from leaking into demo exports or result banners.  Unannotated
        fields (``sensitive=None``) are treated as safe.
        """
        values: dict[str, Any] = {}
        for control in self._controls:
            value = control.value()
            if value is not None and value != "":
                if control.sensitive is True:
                    values[control.key] = "[REDACTED]"
                else:
                    values[control.key] = value
        return values

    def validate_required(
        self, any_of_groups: list[list[str]] | None = None
    ) -> tuple[bool, str | None]:
        """Return the first missing/invalid required field, if any.

        ``any_of_groups`` encodes the engine's either/or parameter rules
        (mirrored from ``ANY_OF_PARAM_GROUPS`` in the action field specs):
        a outer list of alternative groups, each a list of field keys of
        which at least one must be filled. Checked after plain required
        fields so the more specific message wins.
        """
        for control in self._controls:
            if control.required and not control.has_value():
                label = str(control.field.get("label", control.key))
                return False, f"Required field missing: {label}"
        values = self.values()
        for group in any_of_groups or []:
            if not any(values.get(key) for key in group):
                labels: list[str] = []
                for key in group:
                    label = next(
                        (
                            str(control.field.get("label", control.key))
                            for control in self._controls
                            if control.key == key
                        ),
                        key,
                    )
                    labels.append(label)
                return False, " or ".join(labels)
        return True, None

    def set_enabled(self, enabled: bool) -> None:
        self.setEnabled(enabled)
        for control in self._controls:
            control.setEnabled(enabled)


def _default_case_root() -> Path:
    """Default directory scanned by the case browser for existing cases."""
    return Path.home() / "Documents" / "KokertechDFS" / "cases"


def _load_manifest(case_dir: Path) -> dict[str, Any] | None:
    """Return the case manifest dict for ``case_dir``, or ``None``."""
    manifest_path = case_dir / "case_manifest.json"
    if not manifest_path.is_file():
        return None
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    return data if isinstance(data, dict) else None


def _resolve_case_id(case_dir: Path, manifest: dict[str, Any] | None) -> str:
    """Derive the case id from the manifest, else the ``CASE-*`` folder name."""
    if manifest:
        case_id = str(manifest.get("case_id", "")).strip()
        if case_id:
            return case_id
    name = case_dir.name.strip()
    if name.upper().startswith("CASE-"):
        return name
    return ""
