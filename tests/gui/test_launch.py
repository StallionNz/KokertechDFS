"""Smoke tests for QApplication bootstrap and theme application.

These tests verify that the app can be created, the theme loads,
and the stylesheet is applied — without needing the engine.
"""

from __future__ import annotations

import os
import subprocess
import sys

import pytest

pytestmark = pytest.mark.gui


# The launcher test that drives a real 1.5 s app event loop crashes native
# Qt in different places on session-less Windows CI runners (onboarding
# modal, exec internals, loop body) while passing locally and on Linux CI.
# Skip only on that platform; the loop-free assertions above still cover
# catalog application and startup behavior everywhere.
_windows_ci = sys.platform == "win32" and os.environ.get("CI") == "true"
_requires_gui_loop = pytest.mark.skipif(
    _windows_ci,
    reason="real Qt event loop in-process crashes session-less Windows CI",
)

# Ensure offscreen rendering for CI
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication


class TestThemeLoading:
    """Verify the matrix theme loads and applies correctly."""

    def test_stylesheet_builds(self, qapp):
        """build_stylesheet() returns a non-empty QSS string."""
        from kokertechdfs.theme.qss import build_stylesheet

        qss = build_stylesheet()
        assert isinstance(qss, str)
        assert len(qss) > 100
        # Must contain key markers
        assert "QMainWindow" in qss
        assert "QPushButton" in qss

    def test_stylesheet_applied(self, qapp):
        """Applying the stylesheet doesn't crash and sticks."""
        from kokertechdfs.theme.qss import build_stylesheet

        qss = build_stylesheet()
        qapp.setStyleSheet(qss)
        assert qapp.styleSheet() == qss

    def test_tokens_accessible(self):
        """TOKENS dict is importable and has expected keys."""
        from kokertechdfs.theme.tokens import COLORS, TOKENS

        assert "colors" in TOKENS
        assert "bg_base" in COLORS
        assert "accent" in COLORS
        assert COLORS["accent"].startswith("#")

    def test_font_loader_runs(self, qapp):
        """load_fonts() returns a string without crashing."""
        from kokertechdfs.theme.fonts import load_fonts

        family = load_fonts()
        assert isinstance(family, str)
        assert len(family) > 0


class TestQtRuntime:
    """Verify Qt starts with bundled runtime assets available."""

    def test_bundled_font_directory_prevents_qt_font_warning(self):
        """A clean process configures Qt before its first GUI application."""
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        env.pop("QT_QPA_FONTDIR", None)
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "from kokertechdfs.app import create_app; create_app(['--test-fontdir'])",
            ],
            cwd=os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

        assert result.returncode == 0, result.stderr
        assert "Cannot find font directory" not in result.stderr


class TestLauncherArguments:
    """Verify launcher flags are handled without starting Qt."""

    def test_direct_file_version_works(self):
        """Running launcher.py directly works from an editor."""
        launcher = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "kokertechdfs", "launcher.py")
        )
        result = subprocess.run(
            [sys.executable, launcher, "--version"],
            cwd=os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            capture_output=True,
            text=True,
            check=False,
        )

        assert result.returncode == 0, result.stderr
        from kokertechdfs import __version__ as gui_version

        assert result.stdout.strip() == f"KokertechDFS {gui_version}"

    def test_help_returns_without_starting_gui(self, capsys):
        """--help prints usage and exits before QApplication creation."""
        from kokertechdfs.launcher import _parse_args

        with pytest.raises(SystemExit) as exc_info:
            _parse_args(["--help"])

        assert exc_info.value.code == 0
        assert "usage: kokertechdfs" in capsys.readouterr().out

    def test_version_returns_without_starting_gui(self, capsys):
        """--version prints the product version and exits cleanly."""
        from kokertechdfs.launcher import _parse_args

        with pytest.raises(SystemExit) as exc_info:
            _parse_args(["--version"])

        assert exc_info.value.code == 0
        from kokertechdfs import __version__ as gui_version

        assert capsys.readouterr().out.strip() == f"KokertechDFS {gui_version}"


class TestCatalogPollStops:
    """The catalog-ready poll must apply the catalog once, then stop.

    Regression: the poll timer previously kept firing every 50 ms forever,
    re-applying the catalog and rebuilding the whole grid each tick — an
    endless loop that cycled popup windows after startup.
    """

    @staticmethod
    def _stub_bridge(monkeypatch):
        """Replace the engine bridge with deterministic fakes."""
        import types

        import kokertechdfs.bridge as bridge_mod

        # Hermetic: the launcher must never open the modal onboarding dialog
        # inside a test process (crashes session-less Windows CI runners).
        monkeypatch.setenv("KOKERTECHDFS_SKIP_ONBOARDING", "1")

        monkeypatch.setattr(
            bridge_mod,
            "load_catalog",
            lambda: {"modules": [{"id": "m1", "label": "M1", "actions": []}]},
        )
        monkeypatch.setattr(
            bridge_mod,
            "make_app_context",
            lambda: types.SimpleNamespace(loaded=None, devices=None),
        )
        monkeypatch.setattr(
            bridge_mod,
            "make_live_callback",
            lambda ctx: lambda action_id, params: {"ok": True},
        )

    def test_catalog_applied_exactly_once(self, qapp, monkeypatch):
        from PySide6.QtCore import QTimer

        import kokertechdfs.ui.main_window as mw_mod
        from kokertechdfs.launcher import main

        self._stub_bridge(monkeypatch)

        calls: list = []
        original = mw_mod.MainWindow.set_full_catalog

        def spy(self, catalog):
            calls.append(catalog)
            return original(self, catalog)

        monkeypatch.setattr(mw_mod.MainWindow, "set_full_catalog", spy)

        # A repeating timer, not `singleShot`: under load the launcher's own
        # startup can outlast the deadline, so a one-shot quit fires while no
        # event loop is running yet and is discarded — `main([])` then blocks in
        # `app.exec()` forever, which is how this test hung whole-tree runs.
        # Timer ticks are delivered by the loop, so the next one lands inside it.
        quit_timer = QTimer(qapp)
        quit_timer.timeout.connect(qapp.quit)
        quit_timer.start(1500)
        try:
            main([])
        finally:
            quit_timer.stop()

        # With the fix the poll applies the catalog once and stops; the old
        # loop called set_full_catalog ~20x/s for as long as the app ran.
        assert len(calls) == 1

    @_requires_gui_loop
    def test_launcher_idles_after_startup(self, qapp, monkeypatch):
        """After the catalog applies, the launcher must not burn CPU.

        Regression guard for the same loop: the poll timer used to rebuild
        the whole grid every 50 ms forever, keeping the main thread near
        100% CPU. An idle launcher should consume a small fraction of the
        wall time (measured ~0.2 CPU/wall ratio; the rebuild loop ~0.7+).
        """
        import time

        from PySide6.QtCore import QTimer

        from kokertechdfs.launcher import main

        self._stub_bridge(monkeypatch)

        QTimer.singleShot(1500, qapp.quit)
        cpu_start = time.process_time()
        wall_start = time.monotonic()
        main([])
        cpu_used = time.process_time() - cpu_start
        wall_used = time.monotonic() - wall_start

        assert cpu_used < wall_used * 0.75, (
            f"launcher not idle after startup: cpu={cpu_used:.2f}s "
            f"wall={wall_used:.2f}s (rebuild-loop regression?)"
        )


class TestAppCreation:
    """Verify QApplication bootstrap."""

    def test_create_app(self):
        """create_app() returns a QApplication with the theme applied."""
        from kokertechdfs.app import create_app

        app = create_app(["--test"])
        assert app is not None
        assert app.applicationName() == "KokertechDFS"
        # Theme should be applied
        assert "QMainWindow" in app.styleSheet()

    def test_create_app_sets_bundled_icon(self):
        """create_app() loads the bundled ICO as the application icon."""
        from kokertechdfs.app import create_app, icon_path

        app = create_app(["--test-icon"])
        assert icon_path().name == "icon.ico"
        assert icon_path().is_file()
        assert not app.windowIcon().isNull()

    def test_create_app_reuses_existing(self):
        """create_app() reuses an existing QApplication instance."""
        from kokertechdfs.app import create_app

        app1 = create_app()
        app2 = create_app()
        assert app1 is app2


class TestMainWindow:
    """Verify the main window renders with the theme."""

    def test_window_creates(self, qapp):
        """MainWindow can be created with a dummy catalog."""
        from kokertechdfs.ui.main_window import MainWindow

        catalog = {
            "modules": [
                {
                    "id": "test_mod",
                    "label": "Test Module",
                    "actions": [
                        {
                            "id": "test_mod.action1",
                            "label": "Action 1",
                            "fields": [],
                            "requires_device": False,
                            "confirm": False,
                            "hidden": False,
                            "capability": None,
                        }
                    ],
                }
            ]
        }
        window = MainWindow(catalog=catalog)
        assert window is not None
        assert window.windowTitle().startswith("KokertechDFS")
        # Grid should have 1 card
        assert len(window.get_grid()._cards) == 1

    def test_window_has_status_bar(self, qapp):
        """MainWindow has a StatusBar."""
        from kokertechdfs.ui.main_window import MainWindow
        from kokertechdfs.ui.status_bar import StatusBar

        window = MainWindow()
        sb = window.statusBar()
        assert isinstance(sb, StatusBar)

    def test_window_has_device_dock(self, qapp):
        """MainWindow has a device panel dock widget."""
        from PySide6.QtWidgets import QDockWidget

        from kokertechdfs.ui.main_window import MainWindow

        window = MainWindow()
        docks = window.findChildren(QDockWidget)
        assert len(docks) >= 1

    def test_window_has_header(self, qapp):
        """MainWindow header shows brand name."""
        from kokertechdfs.ui.main_window import MainWindow, _HeaderBar

        window = MainWindow()
        headers = window.findChildren(_HeaderBar)
        assert len(headers) == 1

    def test_workflow_cue_and_accessible_controls(self, qapp):
        """The main workflow and high-value controls are discoverable."""
        from PySide6.QtWidgets import QLabel

        from kokertechdfs.ui.main_window import MainWindow

        window = MainWindow(catalog={"modules": []})
        workflow_title = window.get_grid().findChild(QLabel, "workflowTitle")
        workflow_hint = window.get_grid().findChild(QLabel, "workflowHint")

        assert workflow_title is not None
        assert workflow_title.text() == "ANALYSIS WORKFLOWS"
        assert workflow_hint is not None
        assert "collect evidence" in workflow_hint.text()
        assert window.get_grid().search_bar.accessibleName() == "Search analysis workflows"
        assert window._header.settings_button.accessibleName() == "Open application settings"
        assert window._header.new_project_button.accessibleName() == "Open project preset picker"
        assert window._header.help_button.accessibleName() == "Open module reference documentation"

    def test_help_action_and_button_wired(self, qapp, monkeypatch):
        """Help button and F1 action both route to the module reference opener."""
        from PySide6.QtGui import QKeySequence

        from kokertechdfs.ui.main_window import MainWindow

        window = MainWindow(catalog={"modules": []})
        # F1 action exists with the help shortcut
        assert window._help_action.text() == "Module Reference"
        assert window._help_action.shortcut() == QKeySequence(QKeySequence.StandardKey.HelpContents)

        # Both the header button and the F1 action reach the opener handler.
        calls: list = []
        monkeypatch.setattr(window, "_open_module_reference", lambda: calls.append(True))
        window._header.help_button.click()
        assert calls == [True]
        window._help_action.trigger()
        assert calls == [True, True]


class TestModuleReference:
    """docs/MODULES_REFERENCE.md is linked from the GUI Help entry."""

    def test_reference_path_resolves_to_real_file(self):
        """The helper locates the committed module reference in the source tree."""
        from kokertechdfs.ui.main_window import _module_reference_path

        path = _module_reference_path()
        assert path is not None
        assert path.is_file()
        assert path.name == "MODULES_REFERENCE.md"
        assert path.parent.name == "docs"

    def test_open_module_reference_launches_browser(self, qapp, monkeypatch):
        """The handler opens the reference via the shared exported-file opener."""
        import kokertechdfs.exports as exports_mod
        from kokertechdfs.ui.main_window import MainWindow, _module_reference_path

        opened: list = []
        monkeypatch.setattr(
            exports_mod,
            "open_exported_file",
            lambda path: opened.append(path) or True,
        )
        window = MainWindow(catalog={"modules": []})
        window._open_module_reference()

        assert len(opened) == 1
        assert opened[0] == _module_reference_path()
        assert "module reference" in window._status_bar._msg_label.text().lower()

    def test_open_module_reference_missing_doc_reports_error(self, qapp, monkeypatch):
        """A missing reference shows a status error instead of crashing."""
        import kokertechdfs.exports as exports_mod
        import kokertechdfs.ui.main_window as mw_mod
        from kokertechdfs.ui.main_window import MainWindow

        opened: list = []
        monkeypatch.setattr(mw_mod, "_module_reference_path", lambda: None)
        monkeypatch.setattr(
            exports_mod,
            "open_exported_file",
            lambda path: opened.append(path) or True,
        )
        window = MainWindow(catalog={"modules": []})
        window._open_module_reference()

        assert opened == []
        assert "not found" in window._status_bar._msg_label.text().lower()


class TestStatusBarContract:
    """StatusBar state transitions and accessibility."""

    def test_device_count_updates(self, qapp) -> None:
        from kokertechdfs.ui.status_bar import StatusBar

        sb = StatusBar()
        sb.update_device_count(0)
        assert "0 devices" in sb._device_label.text()
        sb.update_device_count(1)
        assert "1 device" in sb._device_label.text()
        sb.update_device_count(3)
        assert "3 devices" in sb._device_label.text()
        sb.close()

    def test_device_count_skip_unchanged(self, qapp) -> None:
        from kokertechdfs.ui.status_bar import StatusBar

        sb = StatusBar()
        sb.update_device_count(2)
        original = sb._device_label.text()
        sb.update_device_count(2)  # should be skipped
        assert sb._device_label.text() == original
        sb.close()

    def test_case_label_updates(self, qapp) -> None:
        from kokertechdfs.ui.status_bar import StatusBar

        sb = StatusBar()
        sb.update_case(None)
        assert sb._case_label.text() == "no case"
        sb.update_case("CASE-001")
        assert "CASE-001" in sb._case_label.text()
        sb.close()

    def test_set_busy_uses_separate_label(self, qapp) -> None:
        from kokertechdfs.ui.status_bar import StatusBar

        sb = StatusBar()
        sb.update_device_count(2)
        device_text = sb._device_label.text()
        sb.set_busy(True)
        # Device label text must not change
        assert sb._device_label.text() == device_text
        assert not sb._busy_label.isHidden()
        sb.set_busy(False)
        assert sb._busy_label.isHidden()
        sb.close()

    def test_set_busy_idempotent(self, qapp) -> None:
        from kokertechdfs.ui.status_bar import StatusBar

        sb = StatusBar()
        sb.set_busy(True)
        sb.set_busy(True)  # no double append
        assert not sb._busy_label.isHidden()
        sb.set_busy(False)
        assert sb._busy_label.isHidden()
        sb.close()

    def test_set_message_and_clear(self, qapp) -> None:
        from kokertechdfs.ui.status_bar import StatusBar

        sb = StatusBar()
        sb.set_message("Loaded 12 modules", duration_ms=0)
        assert sb._msg_label.text() == "Loaded 12 modules"
        sb._clear_message()
        assert sb._msg_label.text() == ""
        sb.close()

    def test_set_error_uses_error_color(self, qapp) -> None:
        from kokertechdfs.ui.status_bar import StatusBar

        sb = StatusBar()
        sb.set_error("Export failed", duration_ms=0)
        assert sb._msg_label.text() == "Export failed"
        assert "error" in sb._msg_label.styleSheet().lower() or "#" in sb._msg_label.styleSheet()
        sb.close()

    def test_demo_badge_toggle(self, qapp) -> None:
        from kokertechdfs.ui.status_bar import StatusBar

        sb = StatusBar()
        assert sb._demo_label.isHidden()
        sb.set_demo(True)
        assert not sb._demo_label.isHidden()
        sb.set_demo(False)
        assert sb._demo_label.isHidden()
        sb.close()

    def test_accessible_names_present(self, qapp) -> None:
        from kokertechdfs.ui.status_bar import StatusBar

        sb = StatusBar()
        assert sb._device_label.accessibleName() == "Connected devices"
        assert sb._case_label.accessibleName() == "Active case"
        assert sb._demo_label.accessibleName() == "Demo mode active"
        assert sb._advanced_label.accessibleName() == "Advanced mode active"
        assert sb._shortcuts_label.accessibleName() == "Keyboard shortcuts"
        assert sb._msg_label.accessibleName() == "Status message"
        assert sb._busy_label.accessibleName() == "Processing indicator"
        sb.close()
