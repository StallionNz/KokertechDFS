from __future__ import annotations

import gc
import threading
import time

from PySide6.QtWidgets import QApplication

app = QApplication([])

from kokertechdfs.ui.main_window import MainWindow  # noqa: E402


def probe_main_window() -> None:
    gate = threading.Event()

    def callback(action_id, _params):
        gate.wait(5)
        return {"ok": True}

    window = MainWindow(catalog={"modules": []}, callback=callback)
    window._handle_device_quick_action("logcat", "SERIAL-1")
    gate.set()
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        app.processEvents()
        if window._device_panel._quick_actions_widget.isEnabled():
            break
        time.sleep(0.01)
    print("reenabled", window._device_panel._quick_actions_widget.isEnabled())
    window.shutdown()
    window.close()
    del window
    gc.collect()
    print("threads after quick window:", [(t.name, t.is_alive()) for t in threading.enumerate()])


probe_main_window()

from kokertechdfs.ui.module_window import ModuleWindow  # noqa: E402

for round_index in range(20):
    calls = []

    def callback(action_id, params):
        calls.append(action_id)
        time.sleep(0.08)
        return {"ok": True, "message": "Inspection complete"}

    module = {
        "id": "probe",
        "actions": [
            {
                "id": "evidence.inspect",
                "label": "Inspect",
                "fields": [],
                "requires_device": False,
                "confirm": False,
                "hidden": False,
                "description": "Inspect evidence",
            }
        ],
    }
    window = ModuleWindow(module, callback)
    window.run_selected()
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        app.processEvents()
        if "Inspection complete" in window.result_view.banner.text():
            break
        time.sleep(0.01)
    window.close()
    del window
    gc.collect()
    print("round", round_index, "threads:", [(t.name, t.is_alive()) for t in threading.enumerate()])
print("done")
