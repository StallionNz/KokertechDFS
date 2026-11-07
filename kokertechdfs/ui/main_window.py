"""Main window for KokertechDFS.

The central application window that hosts the header, device panel,
module grid, and status bar.  It manages:

- **Catalog display** — a scrollable grid of :class:`ModuleCard`
widgets, one per public catalog module, with a search filter.

- **Module popups** — clicking a card opens an independent
:class:`ModuleWindow` for that module's actions.

- **Device panel** — a docked :class:`DevicePanel` that polls
connected devices and provides selection context to module windows.

- **Project switching** — a preset picker that filters the catalog
to a focused workspace (e.g. Device Forensics, APK Analysis).

- **Case context** — manages the active case and persists it through
the engine config.

Layout (PRD §7.1):

    MainWindow
    ├── _HeaderBar (brand label + project name + matrix rain band)
    ├── QDockWidget → DevicePanel (left dock, movable)
    ├── _ModuleGrid (center, scrollable)
    │   ├── _SearchBar
    │   └── QScrollArea → ModuleCard × N
    └── StatusBar (bottom, terminal-style)

Key classes:

- :class:`_HeaderBar` — brand + project label + rain accent band.
- :class:`_SearchBar` — matrix-styled filter input.
- :class:`_ModuleGrid` — responsive card grid with empty-state.
- :class:`MainWindow` — the QMainWindow.

Usage::

    from kokertechdfs.ui.main_window import MainWindow

    window = MainWindow(catalog=full_catalog)
    window.set_callback(engine_callback)
    window.set_device_provider(device_manager)
    window.show()

The launcher (:mod:`kokertechdfs.launcher`) is responsible for
creating and wiring the MainWindow — this module does not run standalone.
"""

from __future__ import annotations

import json
import sys
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QDockWidget,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from kokertechdfs.matrix.rain import MatrixRainWidget
from kokertechdfs.presets import UNIVERSAL_CATALOG, ProjectPreset, filter_catalog
from kokertechdfs.theme.tokens import (
    COLORS,
    FONT_FAMILY_MONO,
    FONT_SIZE_SM,
    FONT_SIZE_TITLE,
    GRID_COLUMNS_MAX,
    GRID_COLUMNS_MIN,
    GRID_GAP,
    HEADER_HEIGHT,
    SPACING_MD,
    SPACING_XL,
    badge_style,
)
from kokertechdfs.ui.adb_setup_dialog import AdbSetupDialog
from kokertechdfs.ui.app_context import AppContext
from kokertechdfs.ui.case_context_dialog import ActiveCase, CaseContextChoice, CaseContextDialog
from kokertechdfs.ui.device_panel import DevicePanel
from kokertechdfs.ui.job_monitor import JobMonitorDock
from kokertechdfs.ui.module_card import ModuleCard
from kokertechdfs.ui.module_window import ModuleWindow
from kokertechdfs.ui.record_verifier import RecordVerifier
from kokertechdfs.ui.status_bar import StatusBar
from kokertechdfs.workers import WorkerScheduler


def write_evidence_bookmark(case_dir: Path, case_id: str, evidence: dict[str, Any]) -> str:
    """Write one evidence bookmark into *case_dir* and register it as an artifact.

    Returns the artifact's stored path so the caller can name what was filed.
    Raises on failure: a bookmark that could not be registered must never be
    reported as one that was.
    """
    from dfs.core._case_artifacts import register_case_artifact

    bookmark_id = f"{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}"
    directory = case_dir / "derived"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"evidence-bookmark-{bookmark_id}.json"
    payload = {
        "bookmark_id": bookmark_id,
        "case_id": case_id,
        "created_at_utc": datetime.now(UTC).isoformat(),
        "status": evidence.get("status", "unknown"),
        "result_banner": evidence.get("message"),
        "evidence": evidence.get("data"),
    }
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str),
        encoding="utf-8",
    )
    artifact = register_case_artifact(
        case_dir=case_dir,
        path=path,
        category="evidence-bookmark",
        source_command="gui.evidence.flag",
        description=(
            f"Bookmarked evidence from the result view (result: {evidence.get('message') or 'no message'})"
        ),
        metadata={"case_id": case_id, "bookmark_id": bookmark_id, "status": payload["status"]},
    )
    return artifact.path


# ---------------------------------------------------------------------------
# Header widget
# ---------------------------------------------------------------------------


class _HeaderBar(QWidget):
    """Top header bar with brand text, project label, and picker button."""

    new_project_requested = Signal()
    settings_requested = Signal()
    help_requested = Signal()
    triage_requested = Signal()

    def __init__(
        self,
        project_name: str = UNIVERSAL_CATALOG.name,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setFixedHeight(HEADER_HEIGHT)
        self._rain = MatrixRainWidget(self, opacity=0.06, fps=12, column_width=18, seed=11)
        self._rain.setGeometry(self.rect())
        self._rain.lower()
        self.setStyleSheet(f"""
            QWidget {{
                background: {COLORS["bg_elevated"]};
                border-bottom: 1px solid {COLORS["border"]};
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, SPACING_XL, 0)

        # Brand label — the identity moment
        brand = QLabel("KokertechDFS$")
        brand.setStyleSheet(f"""
            font-size: {FONT_SIZE_TITLE + 2}px;
            font-weight: bold;
            color: {COLORS["accent"]};
            font-family: {FONT_FAMILY_MONO};
            background: transparent;
            letter-spacing: 2px;
        """)
        layout.addWidget(brand)

        layout.addStretch()

        self.project_label = QLabel(f"PROJECT: {project_name}")
        self.project_label.setStyleSheet(f"""
            font-size: {FONT_SIZE_SM}px;
            color: {COLORS["text_primary"]};
            font-family: {FONT_FAMILY_MONO};
            background: transparent;
        """)
        layout.addWidget(self.project_label)

        self.demo_label = QLabel("DEMO")
        self.demo_label.setObjectName("demoLabel")
        self.demo_label.setStyleSheet(badge_style(COLORS["error"]))
        self.demo_label.setVisible(False)
        layout.addWidget(self.demo_label)

        self.triage_button = QPushButton("⚡ Rapid Triage")
        self.triage_button.setObjectName("rapidTriageButton")
        self.triage_button.setAccessibleName("Open rapid forensic triage wizard")
        self.triage_button.setToolTip(
            "One-click batch acquisition and triage for the selected device"
        )
        self.triage_button.clicked.connect(self.triage_requested.emit)
        layout.addWidget(self.triage_button)

        self.settings_button = QPushButton("Settings")
        self.settings_button.setAccessibleName("Open application settings")
        self.settings_button.clicked.connect(self.settings_requested.emit)
        layout.addWidget(self.settings_button)

        self.help_button = QPushButton("Help")
        self.help_button.setAccessibleName("Open module reference documentation")
        self.help_button.setToolTip(
            "Open docs/MODULES_REFERENCE.md — what each module does and when to use it (F1)"
        )
        self.help_button.clicked.connect(self.help_requested.emit)
        layout.addWidget(self.help_button)

        self.advanced_label = QLabel("ADVANCED")
        self.advanced_label.setObjectName("advancedLabel")
        self.advanced_label.setStyleSheet(badge_style(COLORS["warning"]))
        self.advanced_label.setVisible(False)
        layout.addWidget(self.advanced_label)

        self.new_project_button = QPushButton("New Project")
        self.new_project_button.setAccessibleName("Open project preset picker")
        self.new_project_button.clicked.connect(self.new_project_requested.emit)
        layout.addWidget(self.new_project_button)

        # Version / subtitle
        subtitle = QLabel("Devices · Forensics · Security")
        subtitle.setStyleSheet(f"""
            font-size: {FONT_SIZE_SM}px;
            color: {COLORS["text_secondary"]};
            font-family: {FONT_FAMILY_MONO};
            background: transparent;
        """)
        layout.addWidget(subtitle)

        # Thin accent stripe at the bottom (via a 2px frame)
        # This is done via the border-bottom above + the accent color
        # Subtle accent glow at the bottom edge
        self.setStyleSheet(f"""
            QWidget {{
                background: {COLORS["bg_elevated"]};
                border-bottom: 2px solid {COLORS["accent"]};
            }}
        """)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        self._rain.setGeometry(self.rect())


# ---------------------------------------------------------------------------
# Search box
# ---------------------------------------------------------------------------


class _SearchBar(QLineEdit):
    """Matrix-styled search input for filtering the module grid."""

    # NOTE: We do NOT declare textChanged here — QLineEdit already has
    # textChanged(str) built-in.  Declaring it again shadows the parent
    # and causes infinite recursion when _on_text_changed re-emits it.

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setPlaceholderText("🔍  Search modules...")
        self.setFixedHeight(32)
        self.setStyleSheet(f"""
            QLineEdit {{
                background: {COLORS["bg_input"]};
                border: 1px solid {COLORS["border"]};
                border-radius: 4px;
                padding: 4px 12px;
                color: {COLORS["text_primary"]};
                font-size: {FONT_SIZE_SM}px;
                font-family: {FONT_FAMILY_MONO};
            }}
            QLineEdit:focus {{
                border: 1px solid {COLORS["accent"]};
                background: {COLORS["bg_surface"]};
            }}
        """)


# ---------------------------------------------------------------------------
# Module grid
# ---------------------------------------------------------------------------


class _ModuleGrid(QWidget):
    """Scrollable grid of ModuleCard widgets, filterable by search text."""

    module_clicked = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._cards: list[ModuleCard] = []
        #: Module ids currently hidden by the search filter — lets
        #: _layout_cards toggle visibility only on actual state changes
        #: instead of calling setVisible on every card on every pass.
        self._hidden_by_filter: set[str] = set()
        #: Signature of the last completed layout pass; identical passes
        #: (same columns, filter, and card set) are skipped entirely.
        self._last_layout_sig: tuple[object, ...] | None = None

        # Outer layout
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        # Search bar
        workflow_title = QLabel("ANALYSIS WORKFLOWS")
        workflow_title.setObjectName("workflowTitle")
        workflow_title.setStyleSheet(f"""
            color: {COLORS["accent"]};
            font-size: {FONT_SIZE_SM}px;
            font-weight: bold;
            font-family: {FONT_FAMILY_MONO};
            padding: 8px 0 2px;
        """)
        workflow_title.setAccessibleName("Analysis workflows")
        outer.addWidget(workflow_title)

        workflow_hint = QLabel(
            "Select a module to inspect a device, collect evidence, or review a case."
        )
        workflow_hint.setObjectName("workflowHint")
        workflow_hint.setWordWrap(True)
        workflow_hint.setStyleSheet(f"""
            color: {COLORS["text_secondary"]};
            font-size: {FONT_SIZE_SM}px;
            font-family: {FONT_FAMILY_MONO};
            padding-bottom: 6px;
        """)
        outer.addWidget(workflow_hint)

        self._search = _SearchBar()
        self._search.setAccessibleName("Search analysis workflows")
        # QLineEdit.textChanged is a built-in signal — connect directly
        self._search.textChanged.connect(self._filter_cards)
        outer.addWidget(self._search)

        # Scroll area containing the grid
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        self._grid_container = QWidget()
        self._grid_container.setStyleSheet("background: transparent;")
        self._grid_layout = QGridLayout(self._grid_container)
        self._grid_layout.setSpacing(GRID_GAP)
        self._grid_layout.setContentsMargins(SPACING_MD, SPACING_MD, SPACING_MD, SPACING_MD)

        self._scroll.setWidget(self._grid_container)
        outer.addWidget(self._scroll, 1)

    def set_modules(self, modules: list[dict[str, Any]], *, include_hidden: bool = False) -> None:
        """Populate the grid with module cards from catalog data."""
        if include_hidden:
            visible = list(modules)
        else:
            visible = [m for m in modules if not m.get("hidden", False)]
        if [m.get("id") for m in visible] == [card.module_id for card in self._cards]:
            # Identical module set — keep the existing cards instead of
            # rebuilding. Rebuilding on every poll is what made the startup
            # loop spin (grid rebuilt ~20x/s, cards flashing as popups).
            return

        # Clear existing cards. deleteLater alone is enough — never
        # setParent(None) first, which briefly turns each card into a
        # top-level window (visible popup flash during rebuilds).
        for card in self._cards:
            card.deleteLater()
        self._cards.clear()

        # Remove all layout items
        while self._grid_layout.count():
            item = self._grid_layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.deleteLater()

        # Add new cards
        for module in visible:
            card = ModuleCard(module)
            card.clicked.connect(self.module_clicked.emit)
            self._cards.append(card)
        # Stale filter state belongs to the old cards; the next layout pass
        # recomputes visibility for the new set.
        self._hidden_by_filter.clear()

        self._layout_cards()

    def _layout_cards(self, filter_text: str = "") -> None:
        """Lay out visible cards in a responsive grid."""
        # Determine column count from container width.
        # Use 800 as fallback for offscreen/zero-width scenarios.
        width = self._grid_container.width()
        if width <= 0:
            width = 800
        from kokertechdfs.theme.tokens import CARD_MIN_WIDTH

        cols = max(GRID_COLUMNS_MIN, min(GRID_COLUMNS_MAX, width // (CARD_MIN_WIDTH + GRID_GAP)))

        # Skip redundant passes: identical columns + filter + card set means
        # the layout is already correct. Without this, every resize event
        # re-laid-out all cards (~1 ms each) even when nothing changed.
        sig = (cols, filter_text, tuple(card.module_id for card in self._cards))
        if sig == self._last_layout_sig:
            return

        # Clear the layout completely before re-populating.
        # QGridLayout.addWidget re-parents (moves) the widget, but
        # only removes the old item if the widget is added to a DIFFERENT
        # layout.  Since we reuse the same layout, we must clear first.
        # The widgets stay children of the container — do NOT setParent(None),
        # which briefly makes every card a top-level window.
        while self._grid_layout.count():
            self._grid_layout.takeAt(0)

        visible_idx = 0
        for card in self._cards:
            # Filter check — toggle visibility only on real state changes.
            # Cards added to a layout of a visible parent are shown
            # automatically, so fresh cards need no setVisible(True) call.
            if filter_text:
                match = filter_text.lower() in card.module_label.lower()
                if match:
                    if card.module_id in self._hidden_by_filter:
                        card.setVisible(True)
                        self._hidden_by_filter.discard(card.module_id)
                else:
                    if card.module_id not in self._hidden_by_filter:
                        card.setVisible(False)
                        self._hidden_by_filter.add(card.module_id)
                    continue
            elif card.module_id in self._hidden_by_filter:
                card.setVisible(True)
                self._hidden_by_filter.discard(card.module_id)

            row = visible_idx // cols
            col = visible_idx % cols
            self._grid_layout.addWidget(card, row, col)
            visible_idx += 1

        # Show empty state if no cards match
        if visible_idx == 0 and filter_text:
            self._show_empty(filter_text)
        else:
            self._hide_empty()

        self._last_layout_sig = sig

    def _show_empty(self, query: str) -> None:
        """Show a styled 'no results' message."""
        if not hasattr(self, "_empty_label"):
            self._empty_label = QLabel(f'No modules match "{query}"')
            self._empty_label.setAlignment(
                Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter
            )
            self._empty_label.setStyleSheet(f"""
                color: {COLORS["text_secondary"]};
                font-size: 14px;
                padding: 40px;
                border-left: 3px solid {COLORS["accent_dim"]};
                background: {COLORS["bg_surface"]};
                border-radius: 4px;
                margin: 20px 40px;
            """)
            self._grid_layout.addWidget(self._empty_label, 0, 0, 1, -1)
        else:
            self._empty_label.setText(f'No modules match "{query}"')
            self._empty_label.setVisible(True)

    def _hide_empty(self) -> None:
        if hasattr(self, "_empty_label"):
            self._empty_label.setVisible(False)

    def _filter_cards(self, text: str) -> None:
        self._layout_cards(filter_text=text)

    def resizeEvent(self, event) -> None:  # noqa: N802 — Qt naming
        super().resizeEvent(event)
        # Re-layout on resize for responsive columns
        search_text = self._search.text()
        self._layout_cards(filter_text=search_text)

    @property
    def search_bar(self) -> _SearchBar:
        return self._search


# ---------------------------------------------------------------------------
# Module reference doc location
# ---------------------------------------------------------------------------


def _module_reference_path() -> Path | None:
    """Locate ``docs/MODULES_REFERENCE.md`` in source and frozen layouts.

    Mirrors the template-root resolution in :mod:`kokertechdfs.exports`:
    the merged repository keeps ``docs/`` beside ``kokertechdfs/``, with a
    fallback for checkouts where the engine root sits one level up. Returns
    None when the doc is not bundled (e.g. an unpackaged frozen build).
    """
    if getattr(sys, "frozen", False):
        candidates = [
            Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
            / "docs"
            / "MODULES_REFERENCE.md",
        ]
    else:
        repo_root = Path(__file__).resolve().parents[1]
        candidates = [
            repo_root / "docs" / "MODULES_REFERENCE.md",
            repo_root.parent / "docs" / "MODULES_REFERENCE.md",
        ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


# ---------------------------------------------------------------------------
# Catalog safety
# ---------------------------------------------------------------------------


def _sanitize_catalog(catalog: dict[str, Any]) -> dict[str, Any]:
    """Remove frozen-build phantom actions before they reach the GUI.

    Some PyInstaller/inspect combinations can expose handler string
    constants as catalog entries even though they are output filenames, for
    example ``export.json``.  The engine registry is already hardened, but
    the GUI keeps this final boundary so a bad frozen catalog can never show
    an action that cannot execute.
    """
    modules: list[dict[str, Any]] = []
    for module in catalog.get("modules", []):
        raw_actions = module.get("actions", [])
        actions = [
            action
            for action in raw_actions
            if not str(action.get("id", "")).lower().endswith(".json")
        ]
        if actions or not raw_actions:
            cleaned = dict(module)
            cleaned["actions"] = actions
            modules.append(cleaned)
    cleaned_catalog = dict(catalog)
    cleaned_catalog["modules"] = modules
    return cleaned_catalog


# ---------------------------------------------------------------------------
# MainWindow
# ---------------------------------------------------------------------------


class MainWindow(QMainWindow):
    """The main KokertechDFS application window.

    Args:
        catalog: The catalog dict from ``bridge.load_catalog()``.
    """

    #: Emitted when a module card is clicked.  Args: module_id
    module_clicked = Signal(str)

    def __init__(
        self,
        catalog: dict[str, Any] | None = None,
        callback: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None,
        parent: QWidget | None = None,
        project_preset: ProjectPreset = UNIVERSAL_CATALOG,
        active_case: ActiveCase | None = None,
        case_creator: Callable[[], ActiveCase | None] | None = None,
        case_persistor: Callable[[ActiveCase | None], object] | None = None,
    ) -> None:
        super().__init__(parent)
        self._full_catalog = _sanitize_catalog(catalog or {"modules": []})
        self._project_preset = project_preset
        self._active_case = active_case
        self._case_creator = case_creator
        self._case_persistor = case_persistor
        self._catalog = filter_catalog(self._full_catalog, project_preset)
        self._callback = callback or self._unavailable_callback
        self._device_provider: Any | None = None
        self._module_windows: list[ModuleWindow] = []
        self._adb_setup_dialog: AdbSetupDialog | None = None
        self._shutdown_started = False
        self._advanced_mode = False
        self._advanced_warning_shown = False
        self._current_theme = "matrix"
        self._current_zoom = 1.0
        self._active_job_map: dict[str, str] = {}
        #: Distinguishes two runs of the same action id, which used to share one
        #: job row (`_active_job_map[action_id]`) and mark each other complete.
        self._job_seq = 0
        #: Quick-action runs still in flight, per action id, in dispatch order.
        #: The lane serialises one device, but two devices can run the same
        #: action, so one key per action would repeat the collision the job map
        #: was fixed for.
        self._quick_runs: dict[str, list[str]] = {}
        self._quick_seq = 0

        # Device-panel quick actions run on the same worker lane module actions
        # use: the slot used to call the engine callback directly, freezing the
        # window (and the poller) until ADB returned.
        # A proxy, not the bound value: ``set_callback`` replaces
        # ``self._callback`` after construction and the lane must follow it.
        self._quick_scheduler = WorkerScheduler(
            lambda action_id, params: self._callback(action_id, params), parent=self
        )
        self._quick_scheduler.signals.resultReady.connect(self._on_quick_action_result)
        self._quick_scheduler.signals.busyChanged.connect(self._on_quick_busy)
        self._quick_poll_timer = QTimer(self)
        self._quick_poll_timer.setInterval(25)
        self._quick_poll_timer.timeout.connect(self._quick_scheduler.check_idle)

        # The trail verdict is read off the event-loop thread: the read streams
        # and re-hashes the whole log, and doing it inline froze a case switch
        # for 106 ms on a 5,000-record trail.
        self._record_verifier = RecordVerifier(parent=self)
        self._record_verifier.verified.connect(self._on_record_verified)

        # Centralized state — emits change signals so widgets can subscribe.
        self._context = AppContext(self)
        self._context.deviceChanged.connect(self._propagate_device)
        self._context.caseChanged.connect(self._propagate_case)
        self._context.demoModeChanged.connect(self._propagate_demo)

        self.setWindowTitle("KokertechDFS — Devices · Forensics · Security")
        self.setMinimumSize(900, 600)
        self.resize(1200, 800)

        self._setup_ui()
        self._new_project_action = QAction("New Project", self)
        self._new_project_action.setShortcut(QKeySequence.StandardKey.New)
        self._new_project_action.setToolTip("Create or switch to a new project preset")
        self._new_project_action.triggered.connect(self.open_project_picker)
        self.addAction(self._new_project_action)

        self._triage_action = QAction("Rapid Triage", self)
        self._triage_action.setShortcut(QKeySequence("Ctrl+Shift+T"))
        self._triage_action.setToolTip("Launch automated one-click forensic rapid triage")
        self._triage_action.triggered.connect(self.open_triage_wizard)
        self.addAction(self._triage_action)

        self._open_case_action = QAction("Open Case", self)
        self._open_case_action.setShortcut(QKeySequence("Ctrl+Shift+O"))
        self._open_case_action.setToolTip("Browse and switch between existing forensic cases")
        self._open_case_action.triggered.connect(self._open_case_browser)
        self.addAction(self._open_case_action)

        self._view_manifest_action = QAction("View Manifest", self)
        self._view_manifest_action.setEnabled(False)
        self._view_manifest_action.setToolTip(
            "View the active case manifest: metadata, artifacts, jobs, integrity"
        )
        self._view_manifest_action.triggered.connect(self._open_manifest_viewer)
        self.addAction(self._view_manifest_action)

        self._settings_action = QAction("Settings", self)
        self._settings_action.setShortcut(QKeySequence("Ctrl+,"))
        self._settings_action.setToolTip("Open application settings")
        self._settings_action.triggered.connect(self._open_settings_dialog)
        self.addAction(self._settings_action)

        # F1 — open the module reference documentation
        self._help_action = QAction("Module Reference", self)
        self._help_action.setShortcut(QKeySequence.StandardKey.HelpContents)
        self._help_action.setToolTip(
            "Open the module reference: what each module does and when to use it"
        )
        self._help_action.triggered.connect(self._open_module_reference)
        self.addAction(self._help_action)

        self._advanced_action = QAction("Advanced Mode", self)
        self._advanced_action.setCheckable(True)
        self._advanced_action.setShortcut(QKeySequence("Ctrl+Shift+A"))
        self._advanced_action.setToolTip(
            "Reveal internal/hidden actions in the module grid (session only)"
        )
        self._advanced_action.triggered.connect(self.toggle_advanced_mode)
        self.addAction(self._advanced_action)

        # F5 — refresh device list
        self._refresh_action = QAction("Refresh Devices", self)
        self._refresh_action.setShortcut(QKeySequence("F5"))
        self._refresh_action.setToolTip(
            "Refresh the connected device list (same as the Refresh button)"
        )
        self._refresh_action.triggered.connect(self._device_panel.refresh)
        self.addAction(self._refresh_action)

        # Ctrl+F — focus the module search bar
        self._focus_search_action = QAction("Search Modules", self)
        self._focus_search_action.setShortcut(QKeySequence("Ctrl+F"))
        self._focus_search_action.setToolTip("Focus the module search filter")
        self._focus_search_action.triggered.connect(self._focus_search_bar)
        self.addAction(self._focus_search_action)

        # Ctrl+W — close the focused module window (or last opened)
        self._close_module_action = QAction("Close Module", self)
        self._close_module_action.setShortcut(QKeySequence("Ctrl+W"))
        self._close_module_action.setToolTip("Close the active module window")
        self._close_module_action.triggered.connect(self._close_active_module)
        self.addAction(self._close_module_action)

        # Ctrl+Q — quit application
        self._quit_action = QAction("Quit", self)
        self._quit_action.setShortcut(QKeySequence("Ctrl+Q"))
        self._quit_action.setToolTip("Exit KokertechDFS")
        self._quit_action.triggered.connect(self.close)
        self.addAction(self._quit_action)

        self._header.settings_requested.connect(self._open_settings_dialog)
        self._header.help_requested.connect(self._open_module_reference)
        self._populate_grid()

    def _setup_ui(self) -> None:
        """Build the main window layout."""
        # Central widget
        central = QWidget()
        central.setStyleSheet("background: transparent;")
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Header
        self._header = _HeaderBar(self._project_preset.name)
        self._header.new_project_requested.connect(self.open_project_picker)
        self._header.triage_requested.connect(self.open_triage_wizard)
        main_layout.addWidget(self._header)

        # Content area (device panel dock + grid)
        content = QWidget()
        content_layout = QHBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # Module grid (center)
        self._grid = _ModuleGrid()
        self._grid.module_clicked.connect(self._on_module_clicked)
        content_layout.addWidget(self._grid, 1)

        main_layout.addWidget(content, 1)

        # Status bar
        self._status_bar = StatusBar()
        self.setStatusBar(self._status_bar)

        # Device panel dock (left side)
        self._device_panel = DevicePanel(self._device_provider)
        self._device_panel.deviceSelected.connect(self._on_device_selected)
        self._device_panel.devicesChanged.connect(self._on_devices_changed)
        self._device_panel.demoModeChanged.connect(self._on_demo_mode_changed)
        self._device_panel.setupRequested.connect(self._open_adb_setup)
        self._device_panel.quickActionTriggered.connect(self._handle_device_quick_action)
        dock = QDockWidget("Devices", self)
        dock.setWidget(self._device_panel)
        dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable
            | QDockWidget.DockWidgetFeature.DockWidgetFloatable
        )
        dock.setStyleSheet(f"""
            QDockWidget {{
                color: {COLORS["text_primary"]};
                font-family: {FONT_FAMILY_MONO};
            }}
            QDockWidget::title {{
                background: {COLORS["bg_elevated"]};
                padding: 6px;
                border-bottom: 1px solid {COLORS["border"]};
                color: {COLORS["accent"]};
            }}
        """)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)

        # Job monitor dock (bottom)
        self._job_monitor_dock = JobMonitorDock(self)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self._job_monitor_dock)
        self._context.jobRegistered.connect(self._job_monitor_dock.monitor.register_job)
        self._context.jobFinished.connect(self._job_monitor_dock.monitor.update_job)

        # Set the background color for the main window
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {COLORS["bg_base"]};
            }}
        """)

    def _populate_grid(self) -> None:
        """Fill the module grid from the active project preset."""
        if self._advanced_mode:
            modules = self._full_catalog.get("modules", [])
        else:
            modules = self._catalog.get("modules", [])
        self._grid.set_modules(modules, include_hidden=self._advanced_mode)

        # Update status bar
        public_count = sum(1 for m in modules if not m.get("hidden", False))
        self._status_bar.update_device_count(len(self._device_panel.rows))
        self._status_bar.update_case(
            self._active_case.case_id if self._active_case is not None else None
        )
        self._refresh_case_record(self._active_case)
        self._status_bar.set_message(f"Loaded {public_count} modules", duration_ms=3000)

    def _on_module_clicked(self, module_id: str) -> None:
        """Open an independent popup for the clicked catalog module."""
        self.module_clicked.emit(module_id)
        module = next(
            (item for item in self._full_catalog.get("modules", []) if item.get("id") == module_id),
            None,
        )
        if module is None:
            return
        # Leave the popup unparented so Qt treats it as an independent
        # top-level window and it can outlive this main-window interaction.
        window = ModuleWindow(
            module,
            self._callback,
            device_serial=self._device_panel.selected_serial,
            case_id=self._active_case.case_id if self._active_case is not None else None,
            case_dir=str(self._active_case.case_dir)
            if self._active_case and self._active_case.case_dir
            else None,
            include_hidden=self._advanced_mode,
        )
        window.destroyed.connect(lambda: self._forget_module_window(window))
        # Carry the window identity with the signal: two windows can run the same
        # action id at once, and a map keyed by the action alone attributed both
        # results to whichever run registered last.
        window.action_started.connect(
            lambda action_id, w=window: self._on_job_started(action_id, str(id(w)))
        )
        window.action_finished.connect(
            lambda action_id, result, w=window: self._on_job_finished(action_id, result, str(id(w)))
        )
        window.result_view.evidenceFlagged.connect(self._on_evidence_flagged)
        self._module_windows.append(window)
        window.show()
        window.raise_()
        window.activateWindow()

    def _on_job_started(self, action_id: str, window_key: str | None = None) -> None:
        import time

        self._job_seq += 1
        job_id = f"{action_id.split('.')[-1]}_{int(time.time() * 1000) % 100000}_{self._job_seq}"
        self._active_job_map[self._job_run_key(action_id, window_key)] = job_id
        target = self._device_panel.selected_serial or "local"
        self._job_monitor_dock.monitor.register_job(job_id, action_id, target)
        self._context.register_job(job_id, action_id, target)

    def _on_job_finished(
        self, action_id: str, result: dict[str, Any], window_key: str | None = None
    ) -> None:
        key = self._job_run_key(action_id, window_key)
        job_id = self._active_job_map.pop(key, None)
        if job_id is None:
            # No row was registered for this run (a finished signal without a
            # start): never guess a job id, which used to pop the action id and
            # mark no row at all.
            return
        ok = bool(result.get("ok", False))
        self._job_monitor_dock.monitor.update_job(job_id, ok, result)
        self._context.finish_job(job_id, ok, result)

    @staticmethod
    def _job_run_key(action_id: str, window_key: str | None) -> str:
        """Identify one run: the window that dispatched it plus the action."""
        return action_id if window_key is None else f"{window_key}:{action_id}"

    def _on_evidence_flagged(self, evidence: dict[str, Any]) -> None:
        """File the flagged result in the active case, or say it was not filed."""
        active = self._active_case
        if active is None or active.case_dir is None:
            self._status_bar.set_message(
                "⭐ Evidence flag not filed: no active case. Open a case to bookmark evidence.",
                duration_ms=5000,
            )
            return
        try:
            stored_path = write_evidence_bookmark(Path(active.case_dir), active.case_id, evidence)
        except Exception as exc:  # the operator must learn the write failed
            self._status_bar.set_error(f"⭐ Evidence bookmark failed: {exc}", duration_ms=6000)
            return
        self._status_bar.set_message(
            f"⭐ Evidence bookmarked to case {active.case_id}: {stored_path}", duration_ms=5000
        )

    def open_triage_wizard(self) -> None:
        """Open the modal Rapid Triage Wizard for the selected device."""
        from kokertechdfs.ui.triage_wizard import TriageWizardDialog

        serial = self._device_panel.selected_serial
        if not serial:
            self._status_bar.set_error(
                "Select a connected device before starting triage", duration_ms=3500
            )
            return

        case_id = self._active_case.case_id if self._active_case else None
        case_dir = (
            str(self._active_case.case_dir)
            if self._active_case and self._active_case.case_dir
            else None
        )

        dlg = TriageWizardDialog(
            callback=self._callback,
            device_serial=serial,
            case_id=case_id,
            case_dir=case_dir,
            parent=self,
        )
        dlg.exec()

    #: Status text for the quick actions the device panel can trigger. The
    #: engine's own message wins when it has one, because it names the file it
    #: wrote; these are the fallbacks.
    _QUICK_ACTION_TEXT = {
        "device.screenshot": ("Screenshot saved", "Screenshot failed"),
        "device.logcat": ("Logcat snapshot dumped", "Logcat failed"),
        "device.reboot": ("Reboot requested", "Reboot failed"),
    }

    def _handle_device_quick_action(self, action_name: str, serial: str) -> None:
        """Dispatch a device-panel quick action to the worker lane.

        This slot used to call the engine callback directly, so a slow or
        unauthorised device froze the window, the poller and the job monitor
        until ADB returned. The confirmation dialog stays here — it is a UI
        question — but the work does not.
        """
        import time

        case_dir = (
            str(self._active_case.case_dir)
            if self._active_case is not None and self._active_case.case_dir
            else None
        )
        if action_name == "screenshot":
            params: dict[str, Any] = {"serial": serial}
            if case_dir:
                # Inside the case the engine chooses the evidence area and
                # registers the PNG in the manifest.
                params["case_dir"] = case_dir
            else:
                # No case to file it in: an absolute path the operator can find,
                # not a bare filename relative to the frozen executable.
                timestamp = int(time.time())
                params["output_path"] = str(
                    Path.home() / "DfsScreenshots" / f"screenshot_{serial}_{timestamp}.png"
                )
            self._start_quick_action("device.screenshot", params, serial)
        elif action_name == "logcat":
            params = {"serial": serial, "lines": 500}
            if case_dir:
                params["case_dir"] = case_dir
            else:
                timestamp = int(time.time())
                params["output_path"] = str(
                    Path.home() / "DfsLogs" / f"logcat_{serial}_{timestamp}.txt"
                )
            self._start_quick_action("device.logcat", params, serial)
        elif action_name.startswith("reboot_"):
            target = action_name.replace("reboot_", "")
            from PySide6.QtWidgets import QMessageBox

            ans = QMessageBox.question(
                self,
                "Confirm Device Reboot",
                f"Are you sure you want to reboot {serial} into '{target}' mode?\n\nActive operations will disconnect.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans == QMessageBox.StandardButton.Yes:
                self._start_quick_action(
                    "device.reboot", {"serial": serial, "target": target}, serial
                )

    def _start_quick_action(self, action_id: str, params: dict[str, Any], serial: str) -> None:
        """Enqueue one quick action and show that it is running.

        The run gets a job row and a busy indicator here. It used to get
        neither: the job monitor never saw a quick action, and the outcome was a
        three-second banner that erased itself whether the action worked or not.
        """
        label = action_id.split(".")[-1]
        self._quick_seq += 1
        run_key = f"quick:{serial}:{self._quick_seq}"
        self._quick_runs.setdefault(action_id, []).append(run_key)
        self._on_job_started(action_id, run_key)
        self._device_panel._quick_actions_widget.setEnabled(False)
        self._status_bar.set_busy(True)
        self._status_bar.set_message(f"{label.capitalize()} running…", duration_ms=0)
        if not self._quick_poll_timer.isActive():
            self._quick_poll_timer.start()
        self._quick_scheduler.enqueue(action_id, params, target_key=serial)

    def _on_quick_action_result(self, action_id: str, result: dict[str, Any]) -> None:
        """Report a quick action's outcome on the status bar and in the job row."""
        ok_text, fail_text = self._QUICK_ACTION_TEXT.get(
            action_id, ("Quick action finished", "Quick action failed")
        )
        runs = self._quick_runs.get(action_id) or []
        run_key = runs.pop(0) if runs else None
        self._on_job_finished(action_id, result, run_key)
        if result.get("ok"):
            # The engine's message names the absolute path it wrote; the label
            # alone left the operator to guess where the screenshot went.
            message = str(result.get("message") or ok_text)
            self._status_bar.set_message(message, duration_ms=6000)
        else:
            # duration_ms=0: a failure stays until something replaces it. A 3 s
            # banner meant the only record of a broken action was gone before
            # the examiner could read it.
            self._status_bar.set_error(
                f"{fail_text}: {result.get('error', 'unknown error')}", duration_ms=0
            )

    def _on_quick_busy(self, busy: bool) -> None:
        """Re-enable the quick actions when the lane drains."""
        if busy:
            return
        self._quick_poll_timer.stop()
        self._status_bar.set_busy(False)
        self._device_panel._quick_actions_widget.setEnabled(True)

    @staticmethod
    def _unavailable_callback(action_id: str, params: dict[str, Any]) -> dict[str, Any]:
        return {"ok": False, "error": f"Engine callback unavailable: {action_id}"}

    def open_project_picker(self) -> None:
        """Open the modal New Project preset picker."""
        from kokertechdfs.ui.project_picker import ProjectPicker

        picker = ProjectPicker(current_preset_id=self._project_preset.id, parent=self)
        if picker.exec() == picker.DialogCode.Accepted and picker.selected_preset is not None:
            self.switch_project(picker.selected_preset)

    def _open_case_browser(self) -> None:
        """Open the case browser dialog and handle selection."""
        from kokertechdfs.ui.case_browser import CaseBrowserDialog

        dlg = CaseBrowserDialog(parent=self)
        result = dlg.exec()
        if result != CaseBrowserDialog.DialogCode.Accepted:
            return

        if getattr(dlg, "_create_new", False):
            # Operator clicked "New Case" — trigger case creation
            if self._device_panel.demo_mode:
                return
            if self._case_creator is not None:
                created = self._case_creator()
                if created is not None:
                    self.set_active_case(created)
            return

        selected = dlg.selected_case
        if selected is None:
            return

        # Dirty-check: close open module windows first
        if self._module_windows:
            from PySide6.QtWidgets import QMessageBox

            # There is no save path for module-window results, so offering
            # "Save" promised an effect the dialog never had.
            ret = QMessageBox.warning(
                self,
                "Switch Case",
                f"Switch to {selected.case_id}?\n\n"
                "Open module windows will be closed and their results discarded.",
                QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if ret != QMessageBox.StandardButton.Discard:
                return
            self._close_module_windows()

        self.set_active_case(selected)

    def _open_manifest_viewer(self) -> None:
        """Open the read-only case manifest viewer."""
        if self._active_case is None or self._active_case.case_dir is None:
            return
        from kokertechdfs.ui.manifest_viewer import ManifestViewerDialog

        dlg = ManifestViewerDialog(case_dir=self._active_case.case_dir, parent=self)
        dlg.exec()

    def _open_settings_dialog(self) -> None:
        """Open Settings and apply accepted changes via existing state logic."""
        from kokertechdfs.ui.settings_dialog import SettingsDialog

        dialog = SettingsDialog(
            advanced_mode=self._advanced_mode,
            current_theme=self._current_theme,
            current_zoom=self._current_zoom,
            parent=self,
        )
        dialog.advancedModeRequested.connect(self.toggle_advanced_mode)
        dialog.themeChanged.connect(self.apply_theme)
        dialog.zoomChanged.connect(self.apply_zoom)
        dialog.exec()

    def apply_theme(self, theme_name: str) -> None:
        """Switch the visual theme dynamically across the entire application."""
        from PySide6.QtWidgets import QApplication

        from kokertechdfs.theme.qss import build_stylesheet
        from kokertechdfs.theme.tokens import set_theme

        set_theme(theme_name)
        self._current_theme = theme_name
        stylesheet = build_stylesheet(theme_name, zoom=self._current_zoom)
        app = QApplication.instance()
        # `instance()` is typed as QCoreApplication; only a QApplication owns a
        # stylesheet, and the fallback covers the (never expected) other case.
        if isinstance(app, QApplication):
            app.setStyleSheet(stylesheet)
        else:
            self.setStyleSheet(stylesheet)
        self._status_bar.set_message(
            f"Applied theme: {theme_name.replace('_', ' ').title()}", duration_ms=2500
        )

    def apply_zoom(self, zoom: float) -> None:
        """Adjust UI font scaling factor dynamically."""
        from PySide6.QtWidgets import QApplication

        from kokertechdfs.theme.qss import build_stylesheet

        self._current_zoom = zoom
        stylesheet = build_stylesheet(self._current_theme, zoom=zoom)
        app = QApplication.instance()
        # `instance()` is typed as QCoreApplication; only a QApplication owns a
        # stylesheet, and the fallback covers the (never expected) other case.
        if isinstance(app, QApplication):
            app.setStyleSheet(stylesheet)
        else:
            self.setStyleSheet(stylesheet)

    def _open_module_reference(self) -> None:
        """Open docs/MODULES_REFERENCE.md in the desktop browser (Help / F1)."""
        from kokertechdfs.exports import open_exported_file

        path = _module_reference_path()
        if path is None:
            self._status_bar.set_error("Module reference not found", duration_ms=3000)
            return
        if open_exported_file(path):
            self._status_bar.set_message("Opened module reference", duration_ms=2000)
        else:
            self._status_bar.set_error("Could not open module reference", duration_ms=3000)

    def toggle_advanced_mode(self, checked: bool | None = None) -> None:
        """Toggle Advanced Mode on or off.

        Shows a one-time warning dialog on first enable per session.
        Resets on every application launch (no persistence).
        """
        new_state = checked if checked is not None else not self._advanced_mode
        if new_state == self._advanced_mode:
            return

        if new_state and not self._advanced_warning_shown:
            from PySide6.QtWidgets import QMessageBox

            answer = QMessageBox.warning(
                self,
                "Advanced Mode",
                "Advanced Mode exposes internal actions that may modify device "
                "state. Use only if you understand the risks.",
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if answer != QMessageBox.StandardButton.Ok:
                self._advanced_action.setChecked(False)
                return
            self._advanced_warning_shown = True

        self._advanced_mode = new_state
        self._advanced_action.setChecked(new_state)
        self._header.advanced_label.setVisible(new_state)
        self._status_bar.set_advanced(new_state)
        self._populate_grid()
        self._status_bar.set_message(
            f"Advanced Mode {'enabled' if new_state else 'disabled'}",
            duration_ms=2000,
        )

    def switch_project(
        self,
        preset: ProjectPreset,
        *,
        confirm_close: Callable[[int], bool] | None = None,
        case_choice: CaseContextChoice | str | None = None,
    ) -> bool:
        """Switch workspace after popup and case-context consent.

        ``case_choice`` is an explicit automation seam. Normal GUI callers
        leave it unset so the modal case-context dialog is shown.

        Demo case safety: case operations (create, reuse) are blocked
        while demo mode is active. Only case-neutral switching is
        permitted — demo results must never attach to live cases.
        """
        if preset.id == self._project_preset.id:
            return False
        # Demo case safety: block case operations during demo mode.
        if self._device_panel.demo_mode and preset.id != UNIVERSAL_CATALOG.id:
            self._status_bar.set_message(
                "Cannot switch projects with case context in Demo Mode", duration_ms=3000
            )
            return False
        open_count = len(self._module_windows)
        if open_count:
            if confirm_close is None:
                from PySide6.QtWidgets import QMessageBox

                answer = QMessageBox.question(
                    self,
                    "Switch project",
                    f"Close {open_count} open module window(s) and switch to {preset.name}?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                allowed = answer == QMessageBox.StandardButton.Yes
            else:
                allowed = bool(confirm_close(open_count))
            if not allowed:
                return False

        choice = self._resolve_case_choice(preset, case_choice)
        if choice is None:
            return False
        if choice == CaseContextChoice.REUSE and self._active_case is None:
            self._status_bar.set_message("No active case is available to reuse", duration_ms=3000)
            return False
        # The case this switch settles on, and whether it is a change at all.
        # REUSE keeps the case the shell already presents, so it needs no apply.
        pending_case: ActiveCase | None = self._active_case
        case_changed = False
        if choice == CaseContextChoice.CREATE:
            if self._case_creator is None:
                self._status_bar.set_message("Case creation is not configured", duration_ms=3000)
                return False
            try:
                created_case = self._case_creator()
            except Exception as exc:
                self._status_bar.set_message(f"Case creation failed: {exc}", duration_ms=3000)
                return False
            if created_case is None:
                return False
            if not self._persist_case(created_case):
                return False
            pending_case = created_case
            case_changed = True
        elif choice == CaseContextChoice.NEUTRAL:
            if not self._persist_case(None):
                return False
            pending_case = None
            case_changed = True

        self._close_module_windows()

        if case_changed:
            # One apply path, the same one the case browser uses: assigning
            # ``_active_case`` alone left the status bar, the record verdict,
            # View Manifest and the action context naming the case the operator
            # had just detached (scan F-18). Applied after the windows close so
            # the context signal does not reach a window about to be destroyed.
            self._apply_active_case(pending_case)

        self._project_preset = preset
        self._catalog = filter_catalog(self._full_catalog, preset)
        self._header.project_label.setText(f"PROJECT: {preset.name}")
        self._populate_grid()
        self._status_bar.set_message(f"Opened {preset.name}", duration_ms=3000)
        return True

    def _resolve_case_choice(
        self,
        preset: ProjectPreset,
        choice: CaseContextChoice | str | None,
    ) -> CaseContextChoice | None:
        """Resolve an explicit or modal case-context decision."""
        if preset.id == UNIVERSAL_CATALOG.id:
            return CaseContextChoice.NEUTRAL
        if choice is not None:
            try:
                return CaseContextChoice(choice)
            except ValueError:
                self._status_bar.set_message("Invalid case-context choice", duration_ms=3000)
                return None

        dialog = CaseContextDialog(preset, self._active_case, parent=self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return None
        return dialog.choice

    def set_active_case(self, active_case: ActiveCase | None) -> None:
        """Set and persist case context explicitly; no case is created here.

        Demo case safety: case persistence is blocked while demo mode
        is active. Demo results must never attach to live cases.
        """
        if active_case is not None and self._device_panel.demo_mode:
            self._status_bar.set_message("Cannot attach a case in Demo Mode", duration_ms=3000)
            return
        if not self._persist_case(active_case):
            return
        self._apply_active_case(active_case)

    def restore_active_case(self, active_case: ActiveCase | None) -> None:
        """Attach validated startup state without writing the config back."""
        self._apply_active_case(active_case)

    def _apply_active_case(self, active_case: ActiveCase | None) -> None:
        self._active_case = active_case
        self._status_bar.update_case(active_case.case_id if active_case is not None else None)
        self._refresh_case_record(active_case)
        # Enable/disable the View Manifest action based on case state.
        self._view_manifest_action.setEnabled(active_case is not None)
        # Propagate through context — the signal handles module windows.
        case_id = active_case.case_id if active_case is not None else None
        case_dir = str(active_case.case_dir) if active_case is not None else None
        self._context.set_case(case_id, case_dir)

    def _refresh_case_record(self, active_case: ActiveCase | None) -> None:
        """Show the active case's audit-trail verdict, read off the UI thread.

        ``read_auth_records`` computes ``status`` and ``broken_at``; the label says
        ``checking`` until the worker answers, so a stale verdict from the previous
        case is never shown against the current one (scan F-11, track 2 limitation).
        """
        if active_case is None or active_case.case_dir is None:
            self._status_bar.update_case_record(None, None)
            return
        self._status_bar.update_case_record("checking", None)
        self._record_verifier.verify(active_case.case_dir)

    def _on_record_verified(self, case_dir: str, status: str | None, broken_at: int | None) -> None:
        """Apply a finished verdict, but only if it describes the active case."""
        active = self._active_case
        if active is None or active.case_dir is None:
            return
        if Path(case_dir).resolve() != Path(active.case_dir).resolve():
            return
        self._status_bar.update_case_record(status, broken_at)

    def _persist_case(self, active_case: ActiveCase | None) -> bool:
        """Persist case context when a persistence adapter is configured."""
        if self._case_persistor is None:
            return True
        try:
            self._case_persistor(active_case)
        except Exception as exc:
            self._status_bar.set_message(f"Case persistence failed: {exc}", duration_ms=4000)
            return False
        return True

    @property
    def active_case(self) -> ActiveCase | None:
        return self._active_case

    def set_full_catalog(self, catalog: dict[str, Any]) -> None:
        """Replace the source catalog while preserving the active preset."""
        self._full_catalog = _sanitize_catalog(catalog)
        self._catalog = filter_catalog(self._full_catalog, self._project_preset)
        self._populate_grid()

    def report_engine_failure(self, message: str) -> None:
        """Say that the engine failed to load, where an examiner is looking.

        The launcher still paints this window when the engine cannot be
        imported, so the grid is empty and every action answers "Engine
        callback unavailable".  Without this, an empty grid beside "Loaded 0
        modules" *was* the whole diagnosis (scan F-25).  Durable, because a
        broken install is not repaired by the next status message.
        """
        self._status_bar.set_error(f"Engine unavailable: {message}", duration_ms=0)

    def set_callback(self, callback: Callable[[str, dict[str, Any]], dict[str, Any]]) -> None:
        """Set the live engine callback used by newly opened module windows."""
        self._callback = callback

    def set_device_provider(self, provider: Any | None) -> None:
        """Attach the engine device manager or a test provider."""
        if provider is self._device_provider:
            return  # already attached — avoid rebuilding the panel on repeats
        self._device_provider = provider
        self._device_panel.stop()
        self._device_panel.setParent(None)
        self._device_panel.deleteLater()
        self._device_panel = DevicePanel(provider)
        self._device_panel.deviceSelected.connect(self._on_device_selected)
        self._device_panel.devicesChanged.connect(self._on_devices_changed)
        self._device_panel.demoModeChanged.connect(self._on_demo_mode_changed)
        self._device_panel.setupRequested.connect(self._open_adb_setup)
        self._device_panel.quickActionTriggered.connect(self._handle_device_quick_action)
        dock = next(iter(self.findChildren(QDockWidget)), None)
        if dock is not None:
            dock.setWidget(self._device_panel)

    def _on_device_selected(self, row: Any) -> None:
        serial = getattr(row, "serial", None) if row is not None else None
        self._context.set_device(serial)
        self._status_bar.update_device_count(len(self._device_panel.rows))
        self._status_bar.set_message(
            f"Selected {serial}" if serial else "No device selected", duration_ms=2000
        )

    def _on_devices_changed(self, rows: list[Any]) -> None:
        self._status_bar.update_device_count(len(rows))

    def _open_adb_setup(self) -> None:
        """Open the ADB setup dialog with live diagnostics."""
        if self._adb_setup_dialog is not None:
            if self._adb_setup_dialog.isVisible():
                self._adb_setup_dialog.raise_()
                self._adb_setup_dialog.activateWindow()
                return
            self._adb_setup_dialog.deleteLater()

        dlg = AdbSetupDialog(parent=self)
        self._adb_setup_dialog = dlg
        dlg.setWindowModality(Qt.WindowModality.ApplicationModal)
        dlg.finished.connect(self._on_adb_setup_finished)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _on_adb_setup_finished(self, _result: int) -> None:
        """Refresh devices after setup and release the completed dialog."""
        dialog = self._adb_setup_dialog
        self._adb_setup_dialog = None
        if dialog is not None:
            dialog.deleteLater()
        self._device_panel.refresh()

    def _on_demo_mode_changed(self, enabled: bool) -> None:
        """Update DEMO watermark across the UI when demo mode toggles."""
        self._header.demo_label.setVisible(enabled)
        self._status_bar.set_demo(enabled)
        self._context.set_demo_mode(enabled)

    def _propagate_device(self, serial: str | None) -> None:
        """Push device selection to all open module windows."""
        for popup in self._module_windows:
            popup.set_device_serial(serial)

    def _propagate_case(self, case_id: str | None, case_dir: str | None) -> None:
        """Push case context to all open module windows."""
        for popup in self._module_windows:
            popup.set_case_context(case_id, case_dir)

    def _propagate_demo(self, enabled: bool) -> None:
        """Push demo mode to all open module windows."""
        for popup in self._module_windows:
            popup.set_demo_mode(enabled)

    @property
    def context(self) -> AppContext:
        """Return the centralized application state."""
        return self._context

    def get_device_panel(self) -> DevicePanel:
        """Return the live device panel."""
        return self._device_panel

    def _forget_module_window(self, window: ModuleWindow) -> None:
        if window in self._module_windows:
            self._module_windows.remove(window)

    def _pump_events(self) -> None:
        """Run the loop once so a visible wait keeps painting."""
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance()
        if app is not None:
            app.processEvents()

    def _close_module_windows(self) -> None:
        """Close every popup through the visible finishing path.

        Quit and the case/project switch used to call ``close()`` in a loop and
        then drop the list; each close blocked the GUI thread for the full
        shutdown schedule, serially, with nothing on screen.  The popup now pumps
        its own wait, and the status bar names what is being waited for.  A popup
        whose lane outlives the wait keeps itself open and closes when the action
        returns, so nothing is dropped from the list while its thread runs.
        """
        closing = tuple(self._module_windows)
        for window in closing:
            summary = window.finishing_summary()
            if summary:
                self._status_bar.set_message(f"Finishing {summary}…", duration_ms=0)
            window.close()
            if not window.is_finishing:
                # The window is closed; the deferred delete still fires, and
                # ``_forget_module_window`` is idempotent.  A window that kept
                # itself open stays listed so quit can wait for its action.
                self._forget_module_window(window)
        if closing and not any(window.is_finishing for window in self._module_windows):
            self._status_bar.set_message("Ready", duration_ms=1500)

    # -- Public API for T5+ (module popups) --------------------------------

    def get_catalog(self) -> dict[str, Any]:
        """Return the loaded catalog."""
        return self._catalog

    def get_status_bar(self) -> StatusBar:
        """Return the status bar widget."""
        return self._status_bar

    def get_grid(self) -> _ModuleGrid:
        """Return the module grid widget."""
        return self._grid

    def shutdown(self) -> None:
        """Stop GUI-owned timers and workers before application teardown."""
        if self._shutdown_started:
            return
        self._shutdown_started = True
        self._record_verifier.stop()
        self._quick_poll_timer.stop()
        self._quick_scheduler.shutdown(pump=self._pump_events)
        self._device_panel.stop()
        self._close_module_windows()
        if hasattr(self, "_job_monitor_dock"):
            self._job_monitor_dock.monitor._timer.stop()
        header_rain = getattr(self._header, "_rain", None)
        if header_rain is not None:
            header_rain.hide()

    def closeEvent(self, event) -> None:  # noqa: N802 — Qt naming
        self.shutdown()
        super().closeEvent(event)

    def _focus_search_bar(self) -> None:
        """Focus the module grid search input and select all text."""
        bar = self._grid.search_bar
        bar.setFocus()
        bar.selectAll()

    def _close_active_module(self) -> None:
        """Close the focused module window, or the last opened one.

        Finds the module window that currently has keyboard focus.
        If none has focus (e.g. focus is in the main window), closes
        the most recently opened module window.
        If no module windows are open, closes the main window.
        """
        if not self._module_windows:
            self.close()
            return
        # Find the focused module window
        target = None
        for window in reversed(self._module_windows):
            if window.isActiveWindow():
                target = window
                break
        if target is None:
            target = self._module_windows[-1]
        target.close()
        # In offscreen/test mode the destroyed signal may not fire;
        # ensure the list stays consistent.
        self._forget_module_window(target)

    @property
    def module_windows(self) -> tuple[ModuleWindow, ...]:
        """Return currently open module popups."""
        return tuple(self._module_windows)
