"""GUI launcher for KokertechDFS.

This is the entry point for the ``kokertechdfs`` console command and
the ``python -m kokertechdfs`` invocation.  It orchestrates the entire
startup sequence.

Startup sequence (budget: window visible < 2 s)::

    t=0.00  QApplication + theme (no engine import — fast)
    t=0.05  MainWindow frame renders (empty grid placeholder)
    t=0.10  background: load_catalog() on a daemon thread
    t=0.3–1.5  catalog arrives → grid populates via QTimer poll

What it does:

1. Parses CLI args (currently only ``--version``).
2. Creates the QApplication via :func:`~kokertechdfs.app.create_app`.
3. Creates the MainWindow (no engine import yet — fast).
4. Shows the main window immediately, then overlays the
   :class:`~kokertechdfs.ui.splash.BootSplash`.
5. Spawns a daemon thread that loads the engine catalog, ADB client,
   device manager, and restores the active case.
6. A QTimer polls every 50 ms for catalog readiness.  On first
   arrival, it applies the catalog, callback, device provider, and
case to the main window — **exactly once** — then stops.
7. Registers ``aboutToQuit`` cleanup (stop timer, splash, window,
   join loader thread).

The poll timer must stop after the first apply — leaving it running
rebuilds the grid every 50 ms, causing the endless popup loop that
was fixed in a prior session.

Environment bootstrap:

When run as a standalone file (``__package__`` is empty), the launcher
adds the project root and sibling ``dfs`` engine root to
``sys.path`` so ``dfs.*`` imports resolve.

Usage::

    # From pyproject.toml [project.scripts]:
    kokertechdfs = "kokertechdfs.launcher:main"

    # Or directly:
    python -m kokertechdfs.launcher
    python -m kokertechdfs.launcher --version
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from kokertechdfs.ui.case_context_dialog import ActiveCase

if __package__ in {None, ""}:
    # Support VS Code/PyCharm's "run this file" action as well as the
    # installed console entry point and ``python -m`` execution.
    #
    # When the dfs engine is not installed as a package, fall back to
    # adding the sibling dfs directory to sys.path.
    # Set DFS_ROOT to override the engine location.
    _project_root = Path(__file__).resolve().parents[1]
    _workspace_root = _project_root.parent
    _env_engine = os.environ.get("DFS_ROOT")
    _engine_candidates = (
        (Path(_env_engine),)
        if _env_engine
        else (
            _project_root,
            _workspace_root / "dfs",
        )
    )
    _engine_root = next(
        (
            candidate
            for candidate in _engine_candidates
            if (candidate / "dfs").is_dir() and (candidate / "dfs_headless_cli").is_dir()
        ),
        _engine_candidates[0],
    )
    for _source_root in (_project_root, _engine_root):
        if _source_root.is_dir() and str(_source_root) not in sys.path:
            sys.path.insert(0, str(_source_root))

from kokertechdfs import __version__

log = logging.getLogger(__name__)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="kokertechdfs",
        description="Launch the KokertechDFS desktop application.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"KokertechDFS {__version__}",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Launch the KokertechDFS GUI.

    Startup sequence (budget: window visible < 2 s):
        t=0.00  QApplication + theme (no engine import)
        t=0.05  MainWindow frame renders (empty grid placeholder)
        t=0.10  background: load_catalog()
        t=0.3–1.5  catalog arrives → grid populates

    Returns:
        Exit code (0 for success).
    """
    _parse_args(argv)

    from kokertechdfs.app import create_app

    t0 = time.monotonic()

    # Create app + theme (no engine import — fast)
    app = create_app(argv)

    # Import main window (still no engine import)
    from kokertechdfs.case_flow import create_case_creator
    from kokertechdfs.ui.main_window import MainWindow
    from kokertechdfs.ui.splash import BootSplash

    _NO_PENDING_CASE = object()
    pending_case: ActiveCase | object = _NO_PENDING_CASE
    persistence_ready = False

    def _persist_case(active_case: ActiveCase | None) -> None:
        """Persist immediately when engine config is ready, otherwise queue it."""
        nonlocal pending_case
        if not persistence_ready or loaded_engine_config is None:
            pending_case = active_case
            return
        persist_active_case(loaded_engine_config, active_case)

    window = MainWindow(
        case_creator=create_case_creator(),
        case_persistor=_persist_case,
    )
    # Paint the usable window before the optional splash animation. Frozen
    # Windows builds must not depend on an animation/focus event to reveal UI.
    window.show()
    splash = BootSplash(duration_ms=1200)
    splash.show_main_window(window)
    splash.show()

    elapsed_frame = time.monotonic() - t0
    log.info("Window frame visible in %.0f ms", elapsed_frame * 1000)

    # Load catalog in a background thread to avoid blocking the UI
    def _load_catalog() -> None:
        nonlocal catalog, catalog_error, callback, device_provider
        nonlocal loaded_engine_config, restored_case
        try:
            from kokertechdfs.bridge import (
                load_catalog,
                make_app_context,
                make_live_callback,
            )

            app_context = make_app_context()
            loaded_engine_config = app_context.loaded
            from kokertechdfs.case_persistence import restore_active_case

            restored_case = restore_active_case(loaded_engine_config)
            device_provider = app_context.devices
            catalog = load_catalog()
            callback = make_live_callback(app_context)
        except Exception as exc:
            # The window must still appear, but an empty grid with no reason is
            # a diagnosis the operator has to guess at — and the apply step's
            # own "Loaded 0 modules" reads as a success.  Carry the reason to
            # the apply step, which has a window to tell (scan F-25).
            log.exception("Failed to load catalog or initialize engine")
            catalog_error = f"{type(exc).__name__}: {exc}"
            catalog = {"modules": []}
            callback = None

    catalog: dict = {"modules": []}
    catalog_error: str | None = None
    callback = None
    device_provider = None
    loaded_engine_config = None
    restored_case = None
    import threading

    loader = threading.Thread(target=_load_catalog, daemon=True)
    loader.start()

    # Poll for catalog readiness (every 50 ms, stops on first apply)
    from PySide6.QtCore import QTimer

    timer = QTimer(app)
    shutdown_started = False
    catalog_applied = False

    def _shutdown_background_work() -> None:
        """Stop launcher-owned activity before the Qt event loop exits."""
        nonlocal shutdown_started
        if shutdown_started:
            return
        shutdown_started = True
        timer.stop()
        splash.stop()
        window.shutdown()
        if loader.is_alive():
            loader.join(timeout=2.0)

    app.aboutToQuit.connect(_shutdown_background_work)

    def _check_catalog() -> None:
        nonlocal catalog, persistence_ready, pending_case, catalog_applied
        if loader.is_alive():
            return  # still loading
        if catalog_applied:
            timer.stop()
            return
        # Apply the loaded catalog exactly once, then stop polling. Leaving
        # this timer running rebuilds the whole grid every 50 ms, keeping the
        # UI thread busy and cycling popup windows in an endless loop.
        catalog_applied = True
        timer.stop()
        elapsed = time.monotonic() - t0
        log.info("Catalog loaded in %.0f ms", elapsed * 1000)
        window.set_full_catalog(catalog)  # populates the grid
        if catalog_error:
            window.report_engine_failure(catalog_error)
        if callback is not None:
            window.set_callback(callback)
        if device_provider is not None:
            window.set_device_provider(device_provider)
        if restored_case is not None:
            window.restore_active_case(restored_case)
        persistence_ready = True
        if pending_case is not _NO_PENDING_CASE and loaded_engine_config is not None:
            # The sentinel check above is what guarantees this is a case; the
            # cast only tells the checker what the guard already proved.
            persist_active_case(loaded_engine_config, cast("ActiveCase | None", pending_case))
            pending_case = _NO_PENDING_CASE
        # First-run onboarding: show the walkthrough once per installation.
        from kokertechdfs.ui.onboarding import (
            OnboardingDialog,
            mark_onboarding_completed,
            should_show_onboarding,
        )

        if should_show_onboarding(loaded_engine_config) and not os.environ.get(
            "KOKERTECHDFS_SKIP_ONBOARDING"
        ):
            dialog = OnboardingDialog(parent=window)
            if dialog.exec() == dialog.DialogCode.Accepted:
                mark_onboarding_completed(loaded_engine_config)

    from kokertechdfs.case_persistence import persist_active_case

    timer.timeout.connect(_check_catalog)
    timer.start(50)

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
