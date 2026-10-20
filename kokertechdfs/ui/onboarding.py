"""First-run onboarding dialog for KokertechDFS.

Shows a concise, skippable walkthrough after the initial mode choice.
Covers five topics (one per page):

1. **Identity** — what KokertechDFS is and what it does.
2. **Mode Safety** — the difference between Live and Demo mode.
3. **ADB Setup** — how to connect a device via USB or network.
4. **Project Picker** — how to switch between project workspaces.
5. **Quickstart** — a first investigation in ten minutes, with a
   clickable link that opens ``docs/USER_MANUAL.md`` in the browser.

The dialog is shown once per installation.  The "don't show again" flag
is persisted in ``~/.config/dfs/dfs.toml`` as ``onboarding_completed``.

Usage::

    from kokertechdfs.ui.onboarding import should_show_onboarding, OnboardingDialog

    if should_show_onboarding(config):
        dialog = OnboardingDialog(parent=main_window)
        if dialog.exec() == QDialog.Accepted:
            mark_onboarding_completed(config)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from kokertechdfs.theme.tokens import COLORS, FONT_FAMILY_MONO, FONT_SIZE_SM
from kokertechdfs.ui.diagnostic_worker import DiagnosticWorker, stop_diagnostic_worker
from kokertechdfs.ui.fade_in_dialog import FadeInDialogMixin

_MONO = f"font-family: {FONT_FAMILY_MONO};"

#: 0-indexed page that carries the USER_MANUAL.md link (the quickstart).
_QUICKSTART_PAGE = 4


def _user_manual_path() -> Path | None:
    """Locate ``docs/USER_MANUAL.md`` in source and frozen layouts.

    Mirrors ``kokertechdfs.ui.main_window._module_reference_path``: the
    merged repository keeps ``docs/`` beside ``kokertechdfs/`` (frozen
    builds find it under ``_MEIPASS/docs``). Returns None when the doc
    is not bundled, in which case the quickstart link is not rendered.
    """
    import sys

    if getattr(sys, "frozen", False):
        candidates = [
            Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "docs" / "USER_MANUAL.md",
        ]
    else:
        repo_root = Path(__file__).resolve().parents[1]
        candidates = [
            repo_root / "docs" / "USER_MANUAL.md",
            repo_root.parent / "docs" / "USER_MANUAL.md",
        ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


# -----------------------------------------------------------------------
# Pages — each page is a (title, body) tuple.
# -----------------------------------------------------------------------

_PAGES: list[tuple[str, str]] = [
    (
        "Welcome to KokertechDFS",
        "KokertechDFS is a forensic device analysis toolkit.\n\n"
        "It connects to Android devices via ADB and runs inspection "
        "actions — device inventory, credential extraction, security "
        "auditing, and more.\n\n"
        "This walkthrough covers the basics. You can skip it at any time.",
    ),
    (
        "Live vs Demo Mode",
        "On each launch you choose between two modes:\n\n"
        "• LIVE MODE — connects to real devices. Actions execute against "
        "actual hardware. Results can be attached to cases.\n\n"
        "• DEMO MODE — uses simulated device data. No real device is "
        "accessed. Results are marked DEMO and never attach to live cases.\n\n"
        "You can switch projects, but Demo Mode prevents case operations "
        "to keep your evidence safe.",
    ),
    (
        "Connecting a Device",
        "KokertechDFS discovers devices automatically via ADB.\n\n"
        "USB:  Enable Developer Options → USB Debugging → plug in → "
        "accept the RSA prompt on the device.\n\n"
        "Network:  Use 'ADB Setup' in the device panel to connect "
        "wirelessly. The device and computer must be on the same network.\n\n"
        "If no devices appear, check that the ADB server is running and "
        "the USB driver is installed (Device Manager → no yellow warnings).",
    ),
    (
        "Projects and Cases",
        "The default view is the Universal Catalog — all public modules.\n\n"
        "Click 'New Project' to switch to a focused workspace (e.g. "
        "Device Forensics, APK Analysis). Project presets filter the "
        "module grid to relevant actions.\n\n"
        "When entering a non-universal project, you'll be prompted to:\n"
        "  • Reuse an existing case\n"
        "  • Create a new case workspace\n"
        "  • Continue without a case (case-neutral)\n\n"
        "Cases are optional — you can run actions without attaching "
        "them to any case.",
    ),
    (
        "First Investigation in 10 Minutes",
        "A complete end-to-end pass, start to finish:\n\n"
        "1. CHECK  — Core module → run Health, then Doctor.\n"
        "2. DEVICE — Plug in via USB, accept the ADB prompt on the phone. "
        "The device panel lists it automatically.\n"
        "3. CASE  — Case module → Init workspace: pick a folder, fill "
        "Case ID + examiner. Reuse this folder everywhere.\n"
        "4. EXTRACT — Extraction module → run SMS, Media, or All. Keep "
        "the Case directory set so evidence registers itself.\n"
        "5. ANALYZE — Forensics module → Timeline, or Analyze module → "
        "Evidence for one-shot triage.\n"
        "6. REPORT — Report module → Generate (executive template). "
        "Open the HTML: export PDF/JSON/CSV from inside the report.\n\n"
        "Press F1 for the full module reference.",
    ),
]


# -----------------------------------------------------------------------
# Persistence helpers
# -----------------------------------------------------------------------


def _config_path() -> Path:
    return Path.home() / ".config" / "dfs" / "dfs.toml"


def should_show_onboarding(loaded: Any | None = None) -> bool:
    """Return True if onboarding has not been completed yet.

    Checks the ``onboarding_completed`` field in the engine config.
    If the config can't be read, onboarding is shown (safe default).
    """
    if loaded is not None:
        config = getattr(loaded, "config", None)
        if config is not None and getattr(config, "onboarding_completed", False):
            return False
    # Fallback: check the TOML file directly
    path = _config_path()
    if path.is_file():
        try:
            text = path.read_text(encoding="utf-8")
            return "onboarding_completed = true" not in text
        except OSError:
            return True
    return True


def mark_onboarding_completed(loaded: Any | None = None) -> None:
    """Persist the onboarding-completed flag in the engine config."""
    path = _config_path()
    if path.is_file():
        try:
            text = path.read_text(encoding="utf-8")
            if "onboarding_completed" not in text:
                text += "\nonboarding_completed = true\n"
            else:
                text = text.replace(
                    "onboarding_completed = false",
                    "onboarding_completed = true",
                )
            path.write_text(text, encoding="utf-8")
            return
        except OSError:
            pass
    # Create the config file with just the flag
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("onboarding_completed = true\n", encoding="utf-8")


# -----------------------------------------------------------------------
# Dialog
# -----------------------------------------------------------------------


class OnboardingDialog(FadeInDialogMixin, QDialog):
    """Skippable first-run walkthrough with five pages.

    Shows one page at a time with Previous/Next/Skip buttons.
    Completing the last page or clicking Skip closes the dialog.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("KokertechDFS — Getting Started")
        self.setMinimumSize(560, 420)
        self.resize(600, 450)
        self._page_index = 0
        self._diag_worker: DiagnosticWorker | None = None
        self._build_ui()
        self._show_page(0)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(24, 24, 24, 24)

        # Page counter
        self._counter = QLabel("")
        self._counter.setAccessibleName("Page counter")
        self._counter.setStyleSheet(
            f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px; {_MONO}"
        )
        root.addWidget(self._counter)

        # Title
        self._title = QLabel("")
        self._title.setAccessibleName("Page title")
        self._title.setStyleSheet(
            f"color: {COLORS['accent']}; font-size: 18px; font-weight: bold; {_MONO}"
        )
        root.addWidget(self._title)

        # Body — a QTextBrowser so the quickstart page can embed a real,
        # clickable link to docs/USER_MANUAL.md (opened in the browser
        # exactly like the F1 module reference).
        self._body = QTextBrowser()
        self._body.setReadOnly(True)
        self._body.setOpenLinks(False)
        self._body.setAccessibleName("Page content")
        self._body.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 13px; "
            f"{_MONO} background: transparent; border: none;"
        )
        self._body.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._body.anchorClicked.connect(self._open_manual_link)
        root.addWidget(self._body, 1)

        # --- Status line (reports manual-link failures) ---
        # The link must never be removed as a side effect of its own failure, so
        # the reason is reported here instead of by rewriting the body.
        self._status = QLabel("")
        self._status.setAccessibleName("Manual link status")
        self._status.setWordWrap(True)
        self._status.setStyleSheet(f"color: {COLORS['error']}; font-size: 11px; {_MONO}")
        self._status.setVisible(False)
        root.addWidget(self._status)

        # --- ADB Diagnostic panel (shown on the "Connecting a Device" page) ---
        self._diag_container = QFrame()
        self._diag_container.setStyleSheet(
            f"QFrame {{ background: {COLORS['bg_surface']}; "
            f"border: 1px solid {COLORS['border']}; border-radius: 6px; }}"
        )
        diag_layout = QVBoxLayout(self._diag_container)
        diag_layout.setSpacing(6)
        diag_layout.setContentsMargins(12, 10, 12, 10)

        self._diag_title = QLabel("ADB Diagnostics")
        self._diag_title.setAccessibleName("Diagnostics section")
        self._diag_title.setStyleSheet(
            f"color: {COLORS['accent']}; font-size: 13px; font-weight: bold; {_MONO}"
        )
        diag_layout.addWidget(self._diag_title)

        self._diag_results = QLabel("")
        self._diag_results.setWordWrap(True)
        self._diag_results.setAccessibleName("Diagnostic results")
        self._diag_results.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 12px; {_MONO}"
        )
        diag_layout.addWidget(self._diag_results)

        self._diag_hint = QLabel("")
        self._diag_hint.setWordWrap(True)
        self._diag_hint.setAccessibleName("Diagnostic hints")
        self._diag_hint.setStyleSheet(f"color: {COLORS['warning']}; font-size: 11px; {_MONO}")
        diag_layout.addWidget(self._diag_hint)

        self._diag_button = QPushButton("Run Diagnostics")
        self._diag_button.setAccessibleName("Run ADB diagnostics")
        self._diag_button.setStyleSheet(
            f"QPushButton {{ color: {COLORS['accent']}; background: transparent; "
            f"border: 1px solid {COLORS['accent']}; border-radius: 4px; "
            f"padding: 4px 12px; font-size: 12px; {_MONO} }} "
            f"QPushButton:hover {{ background: {COLORS['accent']}22; }}"
        )
        self._diag_button.clicked.connect(self._run_diagnostics)
        diag_layout.addWidget(self._diag_button, alignment=Qt.AlignmentFlag.AlignLeft)

        self._diag_container.setVisible(False)
        root.addWidget(self._diag_container)

        # --- Navigation buttons ---
        nav = QHBoxLayout()
        nav.addStretch()

        self._skip_button = QPushButton("Skip")
        self._skip_button.setAccessibleName("Skip onboarding")
        self._skip_button.setToolTip("Close the walkthrough without completing it.")
        self._skip_button.clicked.connect(self.reject)
        nav.addWidget(self._skip_button)

        self._prev_button = QPushButton("← Previous")
        self._prev_button.setAccessibleName("Previous page")
        self._prev_button.clicked.connect(self._prev_page)
        nav.addWidget(self._prev_button)

        self._next_button = QPushButton("Next →")
        self._next_button.setDefault(True)
        self._next_button.setAccessibleName("Next page")
        self._next_button.clicked.connect(self._next_page)
        nav.addWidget(self._next_button)

        root.addLayout(nav)

    def closeEvent(self, event: Any) -> None:
        """Stop the diagnostic worker thread before closing."""
        stop_diagnostic_worker(self._diag_worker)
        super().closeEvent(event)

    # Page index for the "Connecting a Device" page (0-indexed)
    _ADB_PAGE = 2

    def _show_page(self, index: int) -> None:
        self._page_index = index
        title, body = _PAGES[index]
        self._counter.setText(f"Step {index + 1} of {len(_PAGES)}")
        self._title.setText(title)
        self._body.setPlainText(body)
        if index == _QUICKSTART_PAGE:
            self._append_manual_link()
        self._prev_button.setEnabled(index > 0)
        if index == len(_PAGES) - 1:
            self._next_button.setText("Finish ✓")
            self._next_button.setAccessibleName("Finish onboarding")
        else:
            self._next_button.setText("Next →")
            self._next_button.setAccessibleName("Next page")

        # Show diagnostic panel only on the ADB page
        self._diag_container.setVisible(index == self._ADB_PAGE)
        if index == self._ADB_PAGE and not self._diag_results.text():
            self._run_diagnostics()

    def _append_manual_link(self) -> None:
        """Append a clickable USER_MANUAL.md link to the quickstart page.

        Rendered only when the manual is actually resolvable (bundled in
        frozen builds, present in the repo for source runs) so the page
        never shows a dead link.
        """
        path = _user_manual_path()
        if path is None:
            return
        self._set_status("", error=False)
        accent = COLORS["accent"]
        self._body.append(
            f'<br><a href="{path.resolve().as_uri()}" '
            f'style="color: {accent}; text-decoration: underline;">'
            f"Open the complete user manual (docs/USER_MANUAL.md) →</a>"
        )

    def _open_manual_link(self, url: QUrl) -> None:
        """Open the linked manual in the desktop browser (same path as F1).

        On failure the reason is reported and the link is **kept**, so the user
        can retry: removing the control as the error handler leaves no way back.
        """
        from kokertechdfs.exports import open_exported_file

        target = url.toLocalFile()
        opened = bool(target) and open_exported_file(target)
        if opened:
            self._set_status("", error=False)
            return

        reason = (
            "the link carried no file path" if not target else f"could not open {Path(target).name}"
        )
        self._set_status(
            f"Could not open the user manual ({reason}). The link above is still available.",
            error=True,
        )

    def _set_status(self, text: str, *, error: bool) -> None:
        """Show or clear the manual-link status line."""
        color = COLORS["error"] if error else COLORS["success"]
        self._status.setStyleSheet(f"color: {color}; font-size: 11px; {_MONO}")
        self._status.setText(text)
        self._status.setVisible(bool(text))

    def _next_page(self) -> None:
        if self._page_index < len(_PAGES) - 1:
            self._show_page(self._page_index + 1)
        else:
            self.accept()

    def _prev_page(self) -> None:
        if self._page_index > 0:
            self._show_page(self._page_index - 1)

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    def _run_diagnostics(self) -> None:
        """Run ADB diagnostics in a background thread."""
        self._diag_button.setEnabled(False)
        self._diag_button.setText("Checking…")
        self._diag_results.setText("Running diagnostics…")
        self._diag_hint.setText("")
        # A previous pass may still be in flight (the button can be re-enabled
        # between passes). Rebinding the attribute would drop the last
        # reference to a running QThread, which aborts the process.
        self._detach_diagnostics_worker()
        self._diag_worker = DiagnosticWorker()
        self._diag_worker.finished.connect(self._on_diagnostics_finished)
        self._diag_worker.start()

    def _detach_diagnostics_worker(self) -> None:
        """Stop the current worker so a superseded pass cannot paint results."""
        worker = self._diag_worker
        if worker is None:
            return
        try:
            worker.finished.disconnect(self._on_diagnostics_finished)
        except RuntimeError:
            pass  # never connected, or already disconnected
        stop_diagnostic_worker(worker, timeout_ms=2000)

    def _on_diagnostics_finished(self, suite: object) -> None:
        """Display diagnostic results."""
        from kokertechdfs.adb_diagnostics import DiagnosticSuite

        if not isinstance(suite, DiagnosticSuite):
            self._diag_results.setText("Diagnostics failed to run.")
            self._diag_button.setEnabled(True)
            self._diag_button.setText("Retry Diagnostics")
            return

        # Build results text
        lines: list[str] = []
        hints: list[str] = []
        for r in suite.results:
            lines.append(f"{r.icon} {r.label}: {r.message}")
            if not r.ok and r.hint:
                hints.append(f"→ {r.label}: {r.hint}")

        self._diag_results.setText("\n".join(lines))

        if hints:
            self._diag_hint.setText("\n".join(hints))
        elif suite.all_ok:
            self._diag_hint.setText("All checks passed. You're ready to connect a device.")
            self._diag_hint.setStyleSheet(f"color: {COLORS['success']}; font-size: 11px; {_MONO}")
        else:
            self._diag_hint.setStyleSheet(f"color: {COLORS['warning']}; font-size: 11px; {_MONO}")

        self._diag_button.setEnabled(True)
        self._diag_button.setText("Re-run Diagnostics")
