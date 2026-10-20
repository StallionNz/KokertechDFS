"""Record quickstart walkthrough frames by driving the real KokertechDFS GUI.

Renders the actual Qt UI offscreen (``QT_QPA_PLATFORM=offscreen``), walks the
10-minute quickstart flow — CHECK → CASE → EXTRACT (device permitting) →
ANALYZE → REPORT — and captures a timed frame manifest of PNG grabs. The
companion script :mod:`scripts.assemble_gif` turns the manifest into the
animated GIF embedded in ``kokertechdfs/README.md``.

Every action shown is executed through the live engine callback, so the
captured results are real (a case workspace is created, artifacts register,
a report generates). Device-dependent steps (Extraction) are skipped
automatically when no ADB device is attached.

Usage (project venv)::

    .venv/Scripts/python.exe scripts/record_quickstart_gif.py \
        --out "$TEMP/quickstart_frames"

Then assemble (any Python with Pillow)::

    /tmp/pw-env/Scripts/python.exe scripts/assemble_gif.py \
        --frames "$TEMP/quickstart_frames" \
        --out kokertechdfs/resources/quickstart_walkthrough.gif
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_PROJECT_ROOT),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from kokertechdfs.ui.onboarding import _QUICKSTART_PAGE  # noqa: E402

#: Fallback wait after show, so fade-in effects settle before a grab.
_SETTLE_S = 0.5


class FrameRecorder:
    """Capture timed PNG grabs of the active Qt window."""

    def __init__(self, out_dir: Path) -> None:
        self.out_dir = out_dir
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.frames: list[dict[str, object]] = []
        self._seq = 0

    def snap(self, tag: str, duration_ms: int, widget: QWidget | None = None) -> None:
        """Grab *widget* (default: active window) as a timed frame."""
        QCoreApplication.processEvents()
        if widget is None:
            app = QApplication.instance()
            assert app is not None
            widget = app.activeWindow()
            assert widget is not None, "no active window to capture"
        pix = widget.grab()
        self._seq += 1
        name = f"{self._seq:03d}_{tag}.png"
        pix.save(str(self.out_dir / name))
        self.frames.append({"file": name, "tag": tag, "ms": duration_ms})
        # Keep the event loop fresh between captures.
        self.settle(0.05)

    @staticmethod
    def settle(seconds: float) -> None:
        """Process Qt events for *seconds* so animations and signals land."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            QCoreApplication.processEvents()
            time.sleep(0.01)

    def write_manifest(self) -> Path:
        manifest = self.out_dir / "manifest.json"
        manifest.write_text(json.dumps({"frames": self.frames}, indent=2), encoding="utf-8")
        return manifest


def _wait_result(module_window: QWidget, timeout_s: float = 45.0) -> None:
    """Block (processing events) until the module window's run finishes."""
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        QCoreApplication.processEvents()
        last = getattr(module_window, "_last_result", None)
        run_enabled = module_window._run_button.isEnabled()  # noqa: SLF001
        if last is not None and run_enabled:
            return
        time.sleep(0.03)
    raise TimeoutError("module action did not finish in time")


def _select_action(module_window: QWidget, action_id: str) -> None:
    """Select *action_id* in the module window's action list."""
    action_list = module_window._action_list  # noqa: SLF001
    for row in range(action_list.count()):
        action = action_list.item(row).data(Qt.ItemDataRole.UserRole)
        if action and action.get("id") == action_id:
            action_list.setCurrentRow(row)
            FrameRecorder.settle(0.35)
            return
    raise LookupError(f"action {action_id!r} not listed in module window")


def _fill_form(module_window: QWidget, values: dict[str, str]) -> None:
    """Programmatically fill named fields on the module window's form."""
    form = module_window._form  # noqa: SLF001
    by_key = {c.key: c for c in form._controls}  # noqa: SLF001
    for key, value in values.items():
        if key not in by_key:
            raise LookupError(f"field {key!r} not on form")
        by_key[key].set_value(value)
    FrameRecorder.settle(0.15)


def _open_module(window: QWidget, module_id: str) -> QWidget:
    """Open a module window through the main window exactly as a click does."""
    before = len(window._module_windows)  # noqa: SLF001
    window._on_module_clicked(module_id)  # noqa: SLF001
    FrameRecorder.settle(_SETTLE_S)
    opened = window._module_windows[before]  # noqa: SLF001
    opened.resize(1000, 700)
    return opened


def _hover_card(window: QWidget, module_id: str, rec: FrameRecorder) -> None:
    """Flash the hover highlight on a module card and capture it."""
    for card in window.findChildren(QWidget):  # noqa: SLF001
        if type(card).__name__ == "ModuleCard" and getattr(card, "_module_id", None) == module_id:
            card.enterEvent(None)  # type: ignore[arg-type]
            rec.settle(0.15)
            rec.snap(f"hover_{module_id}", 350, widget=window)
            card.leaveEvent(None)  # type: ignore[arg-type]
            rec.settle(0.1)
            return
    # Card not found (filtered preset, layout change) — skip the hover shot.


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="directory for PNG frames + manifest")
    parser.add_argument(
        "--case-root",
        default=str(Path(os.environ.get("TEMP", _PROJECT_ROOT)) / "dfs-gif-case"),
        help="root directory for the demo case workspace",
    )
    args = parser.parse_args()

    case_root = Path(args.case_root)
    case_dir = case_root / "CASE-WALKTHRU"

    from kokertechdfs.app import create_app
    from kokertechdfs.case_flow import create_case_creator
    from kokertechdfs.ui.case_context_dialog import ActiveCase
    from kokertechdfs.ui.main_window import MainWindow

    app = create_app([])

    rec = FrameRecorder(Path(args.out))

    window = MainWindow(
        case_creator=create_case_creator(base_dir=case_root, examiner="A. Examiner"),
        case_persistor=lambda _case: None,
    )
    window.resize(1180, 760)
    window.move(0, 0)
    window.show()
    rec.settle(_SETTLE_S)
    rec.snap("main_empty", 400, widget=window)

    from kokertechdfs.bridge import load_catalog, make_app_context, make_live_callback

    context = make_app_context()
    callback = make_live_callback(context)
    catalog = load_catalog()
    window.set_full_catalog(catalog)
    window.set_callback(callback)
    rec.settle(0.8)
    rec.snap("main_loaded", 1000, widget=window)

    has_device = bool(window._device_panel.rows)  # noqa: SLF001

    # ── 1. CHECK — Core module: health, then doctor ─────────────────────
    _hover_card(window, "core", rec)
    core = _open_module(window, "core")
    _select_action(core, "core.health")
    rec.snap("core_health_form", 700, widget=core)
    core._run_button.click()  # noqa: SLF001
    _wait_result(core)
    rec.settle(0.4)
    rec.snap("core_health_result", 1000, widget=core)

    _select_action(core, "core.doctor")
    core._run_button.click()  # noqa: SLF001
    _wait_result(core)
    rec.settle(0.4)
    rec.snap("core_doctor_result", 1000, widget=core)
    core.close()
    rec.settle(0.3)

    # ── 2. CASE — Case module: init workspace, then attach it ───────────
    _hover_card(window, "case", rec)
    case = _open_module(window, "case")
    _select_action(case, "case.init")
    _fill_form(
        case,
        {
            "case_dir": str(case_dir),
            "case_id": "CASE-WALKTHRU",
            "examiner": "A. Examiner",
            "title": "Walkthrough Case",
        },
    )
    rec.snap("case_init_form", 1000, widget=case)
    case._run_button.click()  # noqa: SLF001
    _wait_result(case)
    rec.settle(0.4)
    rec.snap("case_init_result", 1000, widget=case)

    window.set_active_case(
        ActiveCase(case_id="CASE-WALKTHRU", label="Walkthrough Case", case_dir=case_dir)
    )
    rec.settle(0.4)
    rec.snap("case_attached", 1000, widget=window)
    case.close()
    rec.settle(0.3)

    # ── 3. EXTRACT — Extraction module (only with a live device) ────────
    if has_device:
        _hover_card(window, "extraction", rec)
        extraction = _open_module(window, "extraction")
        _select_action(extraction, "extraction.sms")
        rec.snap("extraction_form", 800, widget=extraction)
        extraction._run_button.click()  # noqa: SLF001
        _wait_result(extraction, timeout_s=90.0)
        rec.settle(0.4)
        rec.snap("extraction_result", 1000, widget=extraction)
        extraction.close()
        rec.settle(0.3)

    # ── 4. ANALYZE — Forensics timeline, then one-shot triage ───────────
    _hover_card(window, "forensics", rec)
    forensics = _open_module(window, "forensics")
    _select_action(forensics, "forensics.timeline")
    _fill_form(forensics, {"case_dir": str(case_dir)})
    rec.snap("timeline_form", 800, widget=forensics)
    forensics._run_button.click()  # noqa: SLF001
    _wait_result(forensics, timeout_s=60.0)
    rec.settle(0.4)
    rec.snap("timeline_result", 1000, widget=forensics)
    forensics.close()
    rec.settle(0.3)

    _hover_card(window, "analyze", rec)
    analyze = _open_module(window, "analyze")
    _select_action(analyze, "analyze.evidence")
    _fill_form(analyze, {"input_dir": str(case_dir)})
    rec.snap("analyze_form", 800, widget=analyze)
    analyze._run_button.click()  # noqa: SLF001
    _wait_result(analyze, timeout_s=90.0)
    rec.settle(0.4)
    rec.snap("analyze_result", 1000, widget=analyze)
    analyze.close()
    rec.settle(0.3)

    # ── 5. REPORT — Generate the executive report ────────────────────────
    _hover_card(window, "report", rec)
    report = _open_module(window, "report")
    _select_action(report, "report.generate")
    rec.snap("report_form", 800, widget=report)
    report._run_button.click()  # noqa: SLF001
    _wait_result(report, timeout_s=120.0)
    rec.settle(0.5)
    rec.snap("report_result", 1500, widget=report)
    report.close()
    rec.settle(0.3)

    # ── Closing shot — the onboarding quickstart page ────────────────────
    from kokertechdfs.ui.onboarding import OnboardingDialog

    dialog = OnboardingDialog()
    dialog._show_page(_QUICKSTART_PAGE)  # noqa: SLF001
    dialog.show()
    rec.settle(_SETTLE_S)
    rec.snap("onboarding_quickstart", 1500, widget=dialog)
    dialog.close()

    manifest = rec.write_manifest()
    total_ms = sum(int(f["ms"]) for f in rec.frames)
    print(f"frames: {len(rec.frames)}  total: {total_ms / 1000:.1f}s  device: {has_device}")
    print(f"manifest: {manifest}")
    app.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
