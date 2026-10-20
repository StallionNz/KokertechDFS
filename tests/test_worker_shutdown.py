"""Worker scheduler shutdown behavior."""

from __future__ import annotations

import threading

from kokertechdfs.workers import WorkerScheduler


def test_shutdown_marks_queued_actions_complete(qapp) -> None:
    started = threading.Event()
    release = threading.Event()

    def callback(action_id: str, params: dict[str, object]) -> dict[str, object]:
        started.set()
        release.wait(2)
        return {"ok": True}

    scheduler = WorkerScheduler(callback)
    first = scheduler.enqueue("first", {})
    second = scheduler.enqueue("second", {})
    try:
        assert started.wait(1)
        scheduler.shutdown()
        assert second.is_set()
        release.set()
        assert first.wait(1)
    finally:
        release.set()
        scheduler.shutdown()
