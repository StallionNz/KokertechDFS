"""Result and log presentation for module action execution.

:class:`ResultView` is the output panel inside each
:class:`~kokertechdfs.ui.module_window.ModuleWindow`.  It displays
the result of a catalog action as:

- **Status banner** — a colored label showing "Ready", "Running...",
or the action's result message (green for success, red for failure, amber
for a finding).

- **Finding row** — one amber line per vulnerability detection an exploit
result reports.  A detection carries ``success: false`` (nothing was gained
from it), so colouring the view by ``ok`` alone showed it as a failed run.

- **Data tree** — a QTreeView that recursively renders the result's
``data`` or ``data_json`` field as a two-column key/value tree.

- **Log stream** — a QPlainTextEdit showing timestamped log entries
from the action execution.

- **Export buttons** — JSON, HTML, and PDF.  Enabled only when the
result contains ``ok: true``.  Emit ``exportRequested(str)`` with
the format name.

- **Open Report button** — armed after a successful export.  Emits
``openRequested(str)`` with the output file path.

Signals:

- ``exportRequested(str)`` — emitted when an export button is clicked.
  Args: format name (``"json"``, ``"html"``, ``"pdf"``).

- ``openRequested(str)`` — emitted when the Open Report button is
clicked.  Args: file path.

Usage::

    from kokertechdfs.ui.result_view import ResultView

    view = ResultView()
    view.show_result({"ok": True, "data": {"key": "value"}})
    view.set_last_export("/path/to/report.html")
"""

from __future__ import annotations

import json
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from kokertechdfs.theme.tokens import COLORS, FONT_FAMILY_MONO, FONT_SIZE_SM

# Identity keys used to label list rows in the result tree. A list of
# dicts (jobs, artifacts, sessions, lineage nodes, ...) is labeled by its
# first present identity field instead of the bare index, so entries are
# readable without expanding every row.
_IDENTITY_KEYS = (
    "job_id",
    "artifact_id",
    "case_id",
    "session_id",
    "evidence_id",
    "target_id",
    "plugin_id",
    "serial",
    "name",
    "id",
    "path",
)
# Optional secondary scalar shown in the Value column for labeled rows
# (e.g. a job's status next to its job_id).
_SUMMARY_KEYS = ("status", "state", "action_label", "kind", "category", "label")


#: The exploit outcome that means "vulnerable, and no access was obtained".
#: Every other outcome (``compromise``, ``clear``, ``dry_run``, ``failed``) is
#: already distinguishable from the run's ``ok`` flag.
_FINDING_OUTCOME = "finding"


def _exploit_findings(payload: Any) -> list[str]:
    """Return one sentence per vulnerability detection in *payload*.

    Reads the ``results`` rows an exploit action returns, where each row names
    the outcome it established.  A row is a finding when the target is exposed
    and the run gained nothing from it: that is evidence, not a failure, and
    the row has to say so (F-10).
    """
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except (TypeError, ValueError, json.JSONDecodeError):
            return []
    if not isinstance(payload, dict):
        return []
    rows = payload.get("results")
    if not isinstance(rows, list):
        return []
    findings: list[str] = []
    for row in rows:
        if not isinstance(row, dict) or row.get("outcome") != _FINDING_OUTCOME:
            continue
        summary = row.get("summary")
        if isinstance(summary, str) and summary.strip():
            findings.append(summary.strip())
            continue
        target = row.get("target_id") or "target"
        cve = row.get("exploit_cve") or "unknown CVE"
        findings.append(f"{target} is vulnerable to {cve} — no access was obtained")
    # Two checks that report the same sentence are one finding on screen; the
    # rows stay separate in the payload and the export.
    return list(dict.fromkeys(findings))


#: Most bytes the hex inspector renders. A 50,000-record extraction serialises to
#: 54 MB of JSON, and dumping all of it built a 54-million-character document for
#: a panel a few lines tall; the inspector is a peek at the bytes, and the export
#: carries the rest (PERF-4).
_HEX_DUMP_MAX_BYTES = 16 * 1024


def _format_hex_dump(data: Any) -> str:
    """Format data into a standard 16-byte forensic hex dump with offsets and ASCII decoded text."""
    if data is None:
        return ""
    if isinstance(data, (dict, list)):
        raw_bytes = json.dumps(data, indent=2).encode("utf-8")
    elif isinstance(data, str):
        raw_bytes = data.encode("utf-8", errors="replace")
    elif isinstance(data, (bytes, bytearray)):
        raw_bytes = bytes(data)
    else:
        raw_bytes = str(data).encode("utf-8", errors="replace")

    if not raw_bytes:
        return ""

    truncated = len(raw_bytes) > _HEX_DUMP_MAX_BYTES
    if truncated:
        raw_bytes = raw_bytes[:_HEX_DUMP_MAX_BYTES]

    lines: list[str] = []
    for i in range(0, len(raw_bytes), 16):
        chunk = raw_bytes[i : i + 16]
        hex1 = " ".join(f"{b:02x}" for b in chunk[:8])
        hex2 = " ".join(f"{b:02x}" for b in chunk[8:]) if len(chunk) > 8 else ""
        hex_part = f"{hex1:<23}  {hex2:<23}" if hex2 else f"{hex1:<48}"
        ascii_part = "".join(chr(b) if 32 <= b <= 126 else "." for b in chunk)
        lines.append(f"{i:08x}  {hex_part}  |{ascii_part}|")
    if truncated:
        # Say what was left out: a dump that stops at a page boundary without a
        # word reads as the whole record, which is the claim-without-evidence
        # defect this view exists to avoid.
        lines.append(f"… truncated at {_HEX_DUMP_MAX_BYTES} bytes — export for the full record")
    return "\n".join(lines)


#: Most rows the table grid will build cells for. A browser-history or SMS
#: extraction can return tens of thousands of records, and one ``QTableWidgetItem``
#: per cell for all of them froze the window at the moment the examiner expects
#: results. The full list stays in ``ResultView._tabular_records`` (the export
#: writes that payload, not this grid), and the grid says how many it hides.
_GRID_ROW_CAP = 500


def _cell_text(value: Any) -> str:
    """Render one grid cell the way the table does, so the filter matches it."""
    return json.dumps(value) if isinstance(value, (dict, list)) else str(value)


def _record_matches(record: dict[str, Any], query: str) -> bool:
    """True when *record* holds *query* in a key name or a cell value.

    Read by the filter over the whole record set rather than the rendered page:
    the grid caps its rows (PERF-4), and searching only the drawn rows would
    report "no matches" for a hit it never built a cell for.
    """
    if not query:
        return True
    for key, value in record.items():
        if query in str(key).lower() or query in _cell_text(value).lower():
            return True
    return False


def _extract_tabular_records(data: Any) -> list[dict[str, Any]] | None:
    """Extract list-of-dicts records if present in data, or return None."""
    if isinstance(data, list) and data and all(isinstance(x, dict) for x in data):
        return data
    if isinstance(data, dict):
        for k in (
            "items",
            "records",
            "results",
            "packages",
            "credentials",
            "secrets",
            "locations",
            "keys",
            "fixes",
            "findings",
        ):
            v = data.get(k)
            if isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
                return v
    return None


class ResultView(QWidget):
    """Render an action result as status banner, data tree, table grid, hex view, log stream, and exports."""

    exportRequested = Signal(str)
    openRequested = Signal(str)
    bundleExportRequested = Signal()
    evidenceFlagged = Signal(dict)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._last_export_path: str | None = None
        self._current_data: Any = None
        self._tabular_records: list[dict[str, Any]] | None = None

        # ── Status banner ─────────────────────────────────────
        self.banner = QLabel("Ready")
        self.banner.setObjectName("resultBanner")
        self.banner.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.banner.setMinimumHeight(28)
        self.banner.setToolTip(
            "Status of the last action execution. Green = success, red = failure, amber = running."
        )
        self.banner.setAccessibleName("Result status")

        self._open_button = QPushButton("Open Report")
        self._open_button.setObjectName("openReportButton")
        self._open_button.setEnabled(False)
        self._open_button.setMinimumWidth(120)
        self._open_button.setToolTip(
            "Open the most recently exported report in your default browser."
        )
        self._open_button.clicked.connect(
            lambda _checked=False: self.openRequested.emit(self._last_export_path or "")
        )

        # ── Data tree ─────────────────────────────────────────
        self.data_tree = QTreeView()
        self.data_tree.setHeaderHidden(False)
        self.data_tree.setAlternatingRowColors(True)
        model = QStandardItemModel(self.data_tree)
        model.setHorizontalHeaderLabels(["Key", "Value"])
        self.data_tree.setModel(model)
        self.data_tree.setAccessibleName("Result data tree")
        self.data_tree.setAccessibleDescription("Hierarchical view of the action result data.")
        self.data_tree.setToolTip(
            "Hierarchical view of the action result data. Expand rows to see nested values."
        )

        # ── Tabular grid (forensic table view) ────────────────
        self.data_table = QTableWidget()
        self.data_table.setAlternatingRowColors(True)
        self.data_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.data_table.horizontalHeader().setStretchLastSection(True)
        self.data_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        self.data_table.setSortingEnabled(True)
        self.data_table.setAccessibleName("Result tabular grid")
        self.data_table.setToolTip("Tabular view of list records. Click headers to sort columns.")

        # Says how many rows the grid is not showing, so a capped page is never
        # mistaken for the whole result (PERF-4).
        self.grid_cap_note = QLabel()
        self.grid_cap_note.setObjectName("resultGridCapNote")
        self.grid_cap_note.setStyleSheet(
            f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px; padding: 2px 4px;"
        )
        self.grid_cap_note.setAccessibleName("Grid row cap")
        self.grid_cap_note.setVisible(False)

        # One amber line per vulnerability a run detected.  The row exists
        # because a detection reports ``success: false``: the data tree alone
        # shows it as a failed run, which is the claim this row corrects (F-10).
        self.finding_note = QLabel()
        self.finding_note.setObjectName("resultFindingNote")
        self.finding_note.setStyleSheet(
            f"color: {COLORS['warning']}; font-size: {FONT_SIZE_SM}px; padding: 2px 4px;"
        )
        self.finding_note.setWordWrap(True)
        self.finding_note.setAccessibleName("Vulnerability finding")
        self.finding_note.setVisible(False)

        # ── Hex & payload inspector ───────────────────────────
        self.hex_view = QPlainTextEdit()
        self.hex_view.setReadOnly(True)
        hex_font = QFont(FONT_FAMILY_MONO, FONT_SIZE_SM)
        self.hex_view.setFont(hex_font)
        self.hex_view.setPlaceholderText("Raw hex dump will appear here...")
        self.hex_view.setAccessibleName("Forensic hex inspector")
        self.hex_view.setToolTip(
            "16-byte raw hex representation with byte offsets and ASCII decoded text."
        )

        self._empty_label = QLabel("Run an action to see results here.")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setStyleSheet(
            f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px; padding: 24px;"
        )
        self._empty_label.setAccessibleName("No data")

        self._tree_stack = QStackedWidget()
        self._tree_stack.addWidget(self._empty_label)  # index 0: Empty placeholder
        self._tree_stack.addWidget(self.data_tree)  # index 1: Tree View
        self._tree_stack.addWidget(self.data_table)  # index 2: Table Grid
        self._tree_stack.addWidget(self.hex_view)  # index 3: Hex View
        self._tree_stack.setCurrentIndex(0)

        # ── Forensic View Controls & Search Bar ───────────────
        view_control_row = QHBoxLayout()
        view_control_row.setSpacing(6)

        self.mode_tree_btn = QPushButton("Tree View")
        self.mode_tree_btn.setCheckable(True)
        self.mode_tree_btn.setChecked(True)
        self.mode_tree_btn.setToolTip("Display result as hierarchical key-value tree.")
        self.mode_tree_btn.clicked.connect(self._switch_to_tree_view)
        view_control_row.addWidget(self.mode_tree_btn)

        self.mode_table_btn = QPushButton("Table Grid")
        self.mode_table_btn.setCheckable(True)
        self.mode_table_btn.setEnabled(False)
        self.mode_table_btn.setToolTip("Display uniform list records as a sortable table grid.")
        self.mode_table_btn.clicked.connect(self._switch_to_table_view)
        view_control_row.addWidget(self.mode_table_btn)

        self.mode_hex_btn = QPushButton("Hex View")
        self.mode_hex_btn.setCheckable(True)
        self.mode_hex_btn.setToolTip("Display raw 16-byte forensic hex dump.")
        self.mode_hex_btn.clicked.connect(self._switch_to_hex_view)
        view_control_row.addWidget(self.mode_hex_btn)

        self.search_filter = QLineEdit()
        self.search_filter.setPlaceholderText("🔍  Filter results...")
        self.search_filter.setAccessibleName("Filter result items")
        self.search_filter.setToolTip("Instantly filter rows in table or tree view.")
        self.search_filter.textChanged.connect(self._on_filter_changed)
        view_control_row.addWidget(self.search_filter, 1)

        self.flag_evidence_btn = QPushButton("⭐ Flag Evidence")
        self.flag_evidence_btn.setEnabled(False)
        # A bookmark is a case write, so the control is only offered while a
        # case is attached; ``set_case_active`` keeps it honest when one is not.
        self._case_active = False
        self._result_ok = False
        self.flag_evidence_btn.setToolTip("Open a case to bookmark evidence.")
        self.flag_evidence_btn.setAccessibleDescription(
            "Disabled: no active case to file evidence in."
        )
        self.flag_evidence_btn.clicked.connect(self._flag_current_evidence)
        view_control_row.addWidget(self.flag_evidence_btn)

        # ── Log stream ────────────────────────────────────────
        self.log_stream = QPlainTextEdit()
        self.log_stream.setReadOnly(True)
        self.log_stream.setPlaceholderText("Action logs will appear here...")
        self.log_stream.setMaximumHeight(140)
        self.log_stream.setAccessibleName("Action log stream")
        self.log_stream.setAccessibleDescription(
            "Timestamped log entries from the action execution."
        )
        self.log_stream.setToolTip("Timestamped log entries from the action execution.")

        # ── Export buttons ────────────────────────────────────
        self._export_buttons: dict[str, QPushButton] = {}
        export_row = QHBoxLayout()
        export_row.setSpacing(6)
        for format_name in ("JSON", "HTML", "PDF"):
            button = QPushButton(f"Export {format_name}")
            button.setObjectName(f"export{format_name}Button")
            button.setAccessibleName(f"Export {format_name}")
            export_name = str(format_name).lower()
            button.clicked.connect(
                lambda _checked=False, name=export_name: self.exportRequested.emit(name)
            )
            button.setEnabled(False)
            button.setToolTip(
                f"Export the action result as {format_name}. Available after a successful action."
            )
            self._export_buttons[format_name.lower()] = button
            export_row.addWidget(button)
        self._bundle_button = QPushButton("Export Bundle")
        self._bundle_button.setObjectName("exportBundleButton")
        self._bundle_button.setEnabled(False)
        self._bundle_button.setAccessibleName("Export case bundle")
        self._bundle_button.setToolTip(
            "Export a filtered bundle (ZIP) of case artifacts. Requires an active case."
        )
        self._bundle_button.clicked.connect(
            lambda _checked=False: self.bundleExportRequested.emit()
        )
        export_row.addWidget(self._bundle_button)
        export_row.addStretch()

        # ── Result splitter: data views | log stream ──────────
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setHandleWidth(2)
        splitter.addWidget(self._tree_stack)
        splitter.addWidget(self.log_stream)
        splitter.setSizes([300, 120])
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)

        # ── Assemble layout ───────────────────────────────────
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        # Banner row: status message on the left, Open Report on the right.
        banner_row = QHBoxLayout()
        banner_row.setSpacing(8)
        banner_row.addWidget(self.banner, 1)
        banner_row.addWidget(self._open_button)
        layout.addLayout(banner_row)
        layout.addLayout(view_control_row)
        layout.addLayout(export_row)
        layout.addWidget(self.finding_note)
        layout.addWidget(self.grid_cap_note)
        layout.addWidget(splitter, 1)
        self.show_banner("Ready", COLORS["text_secondary"])

    def _switch_to_tree_view(self) -> None:
        if self._current_data is not None:
            self._tree_stack.setCurrentIndex(1)
        self.mode_tree_btn.setChecked(True)
        self.mode_table_btn.setChecked(False)
        self.mode_hex_btn.setChecked(False)

    def _switch_to_table_view(self) -> None:
        if self._current_data is not None and self._tabular_records:
            self._tree_stack.setCurrentIndex(2)
        self.mode_tree_btn.setChecked(False)
        self.mode_table_btn.setChecked(True)
        self.mode_hex_btn.setChecked(False)

    def _switch_to_hex_view(self) -> None:
        if self._current_data is not None:
            self._tree_stack.setCurrentIndex(3)
        self.mode_tree_btn.setChecked(False)
        self.mode_table_btn.setChecked(False)
        self.mode_hex_btn.setChecked(True)

    def _flag_current_evidence(self) -> None:
        """Ask the active case to file the currently viewed result as evidence.

        The banner reports the *request*: the main window performs the case
        write and states the outcome.  Claiming "Bookmarked to Case" here is
        what made the interface assert a write that never happened.  The
        payload's ``status`` is machine-filterable (``ok``/``empty``), not
        prose from the banner.
        """
        if self._current_data is None:
            return
        payload = {
            "status": "ok",
            "message": self.banner.text(),
            "data": self._current_data,
        }
        self.show_banner("⭐ Evidence flagged — filing to the active case...", COLORS["accent"])
        self.evidenceFlagged.emit(payload)

    def _on_filter_changed(self, text: str) -> None:
        """Filter the table rows and the tree, which is the default view.

        The handler used to hide table rows only, while ``show_result`` selects
        the tree view; typing a term therefore changed nothing on screen (UI-5).
        The hex inspector is raw bytes, so it is deliberately not filtered.

        The grid renders one page (:data:`_GRID_ROW_CAP`), so hiding drawn rows
        would also hide a match that sits beyond the page: a result longer than a
        page is searched whole and the first page of the matches is rendered,
        which keeps the note's count honest (PERF-4). A result that fits the page
        keeps the hide-in-place path, which does not rebuild any widget.
        """
        query = text.strip().lower()
        if self._tabular_records is not None and len(self._tabular_records) > _GRID_ROW_CAP:
            self._populate_table_grid(
                [record for record in self._tabular_records if _record_matches(record, query)]
            )
        else:
            for row in range(self.data_table.rowCount()):
                matched = False
                for col in range(self.data_table.columnCount()):
                    item = self.data_table.item(row, col)
                    if item and query in item.text().lower():
                        matched = True
                        break
                self.data_table.setRowHidden(row, not matched if query else False)
        model = self.data_tree.model()
        # The view always installs a QStandardItemModel; the isinstance guard is
        # the typed way to say so, and keeps a foreign model from being walked.
        if isinstance(model, QStandardItemModel):
            self._filter_tree_rows(model.invisibleRootItem(), self.data_tree.rootIndex(), query)

    def _filter_tree_rows(self, parent, parent_index, query: str) -> bool:
        """Hide rows with no match in their cells or anywhere beneath them.

        Returns True when any row at this level stayed visible, so a parent whose
        only match is a descendant keeps its row instead of hiding its children.
        """
        visible = False
        for row in range(parent.rowCount()):
            key_item = parent.child(row, 0)
            value_item = parent.child(row, 1)
            cells = [item.text() for item in (key_item, value_item) if item is not None]
            own_text = " ".join(cells).lower()
            child_visible = False
            if key_item is not None and key_item.rowCount():
                child_visible = self._filter_tree_rows(key_item, key_item.index(), query)
            row_visible = (not query) or (query in own_text) or child_visible
            self.data_tree.setRowHidden(row, parent_index, not row_visible)
            visible = visible or row_visible
        return visible

    def clear(self) -> None:
        self.show_banner("Running...", COLORS["warning"])
        self._set_exports_enabled(False)
        self._last_export_path = None
        self._current_data = None
        self._tabular_records = None
        self._empty_label.setText("Run an action to see results here.")
        self._empty_label.setAccessibleName("No data")
        self._open_button.setEnabled(False)
        self._result_ok = False
        self._set_findings([])
        self._refresh_flag_enabled()
        self.mode_table_btn.setEnabled(False)
        self.search_filter.clear()
        model = QStandardItemModel(self.data_tree)
        model.setHorizontalHeaderLabels(["Key", "Value"])
        self.data_tree.setModel(model)
        self.data_table.clear()
        self.data_table.setRowCount(0)
        self.data_table.setColumnCount(0)
        self._set_grid_cap_note(0, 0)
        self.hex_view.clear()
        self._tree_stack.setCurrentIndex(0)
        self.log_stream.clear()
        self._switch_to_tree_view()

    def append_log(self, level: str, message: str) -> None:
        self.log_stream.appendPlainText(f"[{level.upper()}] {message}")

    def _set_findings(self, findings: list[str]) -> None:
        """Show one amber line per detection, and hide the row when there is none."""
        if not findings:
            self.finding_note.setText("")
            self.finding_note.setVisible(False)
            self.finding_note.setAccessibleName("Vulnerability finding")
            return
        self.finding_note.setText("\n".join(f"Finding — {finding}" for finding in findings))
        self.finding_note.setVisible(True)
        self.finding_note.setAccessibleName(
            f"Vulnerability finding: {len(findings)} detection"
            + ("" if len(findings) == 1 else "s")
        )

    def show_result(self, result: dict[str, Any]) -> None:
        ok = bool(result.get("ok", False))
        self._set_exports_enabled(ok)
        message = str(
            result.get("message") or result.get("error") or ("Completed" if ok else "Failed")
        )
        # A detection is amber rather than green: the check ran (``ok``), but the
        # run established that the target is exposed and gained nothing from it.
        findings = _exploit_findings(
            result.get("data") if result.get("data") is not None else result.get("data_json")
        )
        self._set_findings(findings)
        if findings:
            banner_text = (
                f"Finding — {findings[0]}"
                if len(findings) == 1
                else f"Finding — {len(findings)} checks found the target vulnerable; "
                "no access was obtained."
            )
            self.show_banner(banner_text, COLORS["warning"])
        else:
            self.show_banner(message, COLORS["success"] if ok else COLORS["error"])

        for log in result.get("logs", []) or []:
            if isinstance(log, dict):
                self.append_log(str(log.get("level", "info")), str(log.get("message", "")))

        data = result.get("data")
        if data is None and result.get("data_json"):
            raw_data = result["data_json"]
            try:
                data = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
            except (TypeError, ValueError, json.JSONDecodeError):
                data = {"data": str(raw_data)}
        if isinstance(data, dict) and isinstance(data.get("data"), (dict, list)):
            data = data["data"]

        self._current_data = data
        self._result_ok = ok
        self._refresh_flag_enabled()

        if data is not None:
            # 1. Populate Tree Model
            model = QStandardItemModel(self.data_tree)
            model.setHorizontalHeaderLabels(["Key", "Value"])
            self._populate_model(model.invisibleRootItem(), data)
            self.data_tree.setModel(model)
            self.data_tree.expandToDepth(1)

            # 2. Populate Tabular Grid (if records present)
            records = _extract_tabular_records(data)
            self._tabular_records = records
            if records:
                self._populate_table_grid(records)
                self.mode_table_btn.setEnabled(True)
            else:
                self.data_table.clear()
                self.data_table.setRowCount(0)
                self.data_table.setColumnCount(0)
                self._set_grid_cap_note(0, 0)
                self.mode_table_btn.setEnabled(False)

            # 3. Populate Forensic Hex Inspector
            self.hex_view.setPlainText(_format_hex_dump(data))

            self._tree_stack.setCurrentIndex(1)
            self._switch_to_tree_view()
        else:
            # A completed action with no rows is not "not run": say so.
            self._empty_label.setText(
                "Completed — the action returned no rows."
                if ok
                else "The action returned no data; see the status above."
            )
            # The accessible name follows the state, so the announcement says
            # the action finished rather than repeating the pre-run "No data".
            self._empty_label.setAccessibleName(
                "Completed with no rows" if ok else "No data returned"
            )
            self._tree_stack.setCurrentIndex(0)

    def _populate_table_grid(self, records: list[dict[str, Any]]) -> None:
        """Populate the QTableWidget with at most :data:`_GRID_ROW_CAP` rows.

        The cap bounds the widgets built on the UI thread, not the result: the
        caller keeps the whole list in ``_tabular_records``, which is what the
        export writes, and the note above the grid says how many rows it hides
        so a bounded page is never read as the complete set (PERF-4).
        """
        shown = records[:_GRID_ROW_CAP]
        self.data_table.setSortingEnabled(False)
        self.data_table.clear()

        # Extract unique ordered keys across all rows: a column that only appears
        # in a later record must still be offered, and the scan is cheap next to
        # the per-cell widgets the cap removes.
        headers: list[str] = []
        for r in records:
            for k in r.keys():
                if k not in headers:
                    headers.append(k)

        self.data_table.setColumnCount(len(headers))
        self.data_table.setHorizontalHeaderLabels([h.replace("_", " ").title() for h in headers])
        self.data_table.setRowCount(len(shown))

        for row_idx, record in enumerate(shown):
            for col_idx, header_key in enumerate(headers):
                item = QTableWidgetItem(_cell_text(record.get(header_key, "")))
                self.data_table.setItem(row_idx, col_idx, item)

        self.data_table.setSortingEnabled(True)
        self._set_grid_cap_note(len(shown), len(records))

    def _set_grid_cap_note(self, shown: int, total: int) -> None:
        """Say how many rows the grid hides, and hide the note when it hides none."""
        if total > shown:
            self.grid_cap_note.setText(f"showing {shown} of {total} rows — export for all rows")
            self.grid_cap_note.setVisible(True)
            self.grid_cap_note.setAccessibleName(f"Grid row cap: showing {shown} of {total} rows")
            return
        self.grid_cap_note.setText("")
        self.grid_cap_note.setVisible(False)
        self.grid_cap_note.setAccessibleName("Grid row cap")

    def _set_exports_enabled(self, enabled: bool) -> None:
        for button in self._export_buttons.values():
            button.setEnabled(enabled)

    @property
    def export_buttons(self) -> dict[str, QPushButton]:
        """Return export controls keyed by lowercase format."""
        return dict(self._export_buttons)

    def set_last_export(self, path: str | None) -> None:
        """Remember the most recent export output and arm the Open button."""
        self._last_export_path = str(path) if path else None
        self._open_button.setEnabled(self._last_export_path is not None)

    def set_bundle_cancel_mode(self, active: bool) -> None:
        """Turn the bundle button into the cancel for a running export.

        The export runs off the GUI thread, so the control that started it is the
        one the operator reaches for when they want it stopped — and it is the
        only affordance the export has while the dialog is gone.
        """
        if active:
            self._bundle_button.setText("Cancel export")
            self._bundle_button.setAccessibleName("Cancel export")
            self._bundle_button.setToolTip(
                "Stop the running bundle export. Nothing is published: the partial archive "
                "is discarded."
            )
            self._bundle_button.setEnabled(True)
            return
        self._bundle_button.setText("Export Bundle")
        self._bundle_button.setAccessibleName("Export case bundle")
        self._bundle_button.setToolTip(
            "Export a filtered bundle (ZIP) of case artifacts. Requires an active case."
        )
        self._bundle_button.setEnabled(self._case_active)

    def set_bundle_enabled(self, enabled: bool) -> None:
        """Enable or disable the Export Bundle button."""
        self._bundle_button.setEnabled(enabled)

    def set_case_active(self, active: bool) -> None:
        """Enable the evidence flag only when there is a case to file it in."""
        self._case_active = bool(active)
        self.flag_evidence_btn.setToolTip(
            "Bookmark this finding as case evidence."
            if self._case_active
            else "Open a case to bookmark evidence."
        )
        self.flag_evidence_btn.setAccessibleDescription(
            "Enabled: an action result can be filed in the active case."
            if self._case_active
            else "Disabled: no active case to file evidence in."
        )
        self._refresh_flag_enabled()

    def _refresh_flag_enabled(self) -> None:
        self.flag_evidence_btn.setEnabled(
            self._result_ok and self._current_data is not None and self._case_active
        )

    @property
    def bundle_button(self) -> QPushButton:
        """Return the Export Bundle button."""
        return self._bundle_button

    @property
    def open_button(self) -> QPushButton:
        """Return the Open Report button."""
        return self._open_button

    def show_banner(self, text: str, color: str) -> None:
        self.banner.setText(text)
        self.banner.setStyleSheet(
            f"color: {color}; font-size: {FONT_SIZE_SM}px; font-weight: bold;"
            f" padding: 6px 8px; border-radius: 3px;"
            f" background: {COLORS['bg_elevated']};"
        )

    def _populate_model(
        self,
        parent: QStandardItem,
        value: Any,
        key: str = "result",
        *,
        display_value: str = "",
    ) -> None:
        key_item = QStandardItem(key)
        value_item = QStandardItem(display_value)
        key_item.setForeground(QColor(COLORS["text_primary"]))
        value_item.setForeground(QColor(COLORS["text_secondary"]))
        parent.appendRow([key_item, value_item])

        if isinstance(value, dict):
            for child_key, child_value in value.items():
                self._populate_model(key_item, child_value, str(child_key))
        elif isinstance(value, list):
            # The tree is a view, not the payload: rendering every row of a
            # 50,000-record extraction built 400,000 items and froze the window
            # for ~9 s after the action finished (PERF-4). The page is bounded
            # like the grid's, and the extra row says where the rest is.
            shown = value[:_GRID_ROW_CAP]
            for index, child_value in enumerate(shown):
                label, summary = self._list_row_label(index, child_value)
                self._populate_model(key_item, child_value, label, display_value=summary)
            if len(value) > len(shown):
                self._populate_model(
                    key_item, f"{len(value) - len(shown)} more rows", "export for all rows"
                )
        else:
            value_item.setText(str(value))

    @staticmethod
    def _list_row_label(index: int, child: Any) -> tuple[str, str]:
        """Return (key label, summary) for a list row.

        Dict entries are labeled by their first identity field (job_id,
        artifact_id, ...) with an optional status/state summary in the
        Value column; anything else falls back to the bare index.
        """
        if isinstance(child, dict):
            for identity in _IDENTITY_KEYS:
                candidate = child.get(identity)
                if isinstance(candidate, str) and candidate.strip():
                    for summary_key in _SUMMARY_KEYS:
                        if summary_key == identity:
                            continue
                        summary = child.get(summary_key)
                        if isinstance(summary, str) and summary.strip():
                            return candidate, summary
                    return candidate, ""
        return str(index), ""
