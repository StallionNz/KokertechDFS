"""Cancelling a running job has to produce the state the model already promised.

The job record reserved ``cancelled`` (terminal, and resumable for retry) and
the reports counted it, but nothing could ever set it.  These tests pin the
producer, the resume handoff, and the guard that stops a late completion from
resurrecting a job the operator stopped.
"""

from __future__ import annotations

import pathlib

import pytest

from dfs.core._case_common import create_case_workspace
from dfs.core._case_jobs import (
    _job_resumable_status,
    cancel_case_job,
    case_job_rerun_context,
    complete_case_job,
    fail_case_job,
    start_case_job,
)


def _running_job(tmp_path: pathlib.Path):
    case_dir = create_case_workspace(
        case_dir=tmp_path / "case",
        case_id="CASE-CANCEL-1",
        examiner="examiner@example.com",
        title="Cancel",
    )
    job = start_case_job(
        case_dir,
        action_id="forensics.snapshot",
        action_label="Snapshot",
        params={"case_dir": str(case_dir)},
    )
    return case_dir, job


def test_cancel_marks_the_job_terminal_and_resumable(tmp_path: pathlib.Path) -> None:
    case_dir, job = _running_job(tmp_path)

    cancelled = cancel_case_job(case_dir, job_id=job.job_id, reason="operator stopped it")

    assert cancelled.status == "cancelled"
    assert cancelled.latest_message == "operator stopped it"
    assert _job_resumable_status(cancelled) is True
    assert cancelled.recovery_hint


def test_resume_after_cancel_is_offered(tmp_path: pathlib.Path) -> None:
    case_dir, job = _running_job(tmp_path)
    cancel_case_job(case_dir, job_id=job.job_id)

    payload = case_job_rerun_context(case_dir, job_id=job.job_id, mode="resume")

    assert payload is not None
    assert payload["action_id"] == "forensics.snapshot"


def test_a_late_completion_cannot_resurrect_a_cancelled_job(tmp_path: pathlib.Path) -> None:
    case_dir, job = _running_job(tmp_path)
    cancelled = cancel_case_job(case_dir, job_id=job.job_id)

    completed = complete_case_job(case_dir, job_id=job.job_id, message="finished late")
    failed = fail_case_job(case_dir, job_id=job.job_id, error_message="also late")

    assert completed.status == "cancelled"
    assert failed.status == "cancelled"
    assert cancelled.job_id == completed.job_id
    stored = case_job_rerun_context(case_dir, job_id=job.job_id, mode="resume")
    assert stored is not None
    assert stored["job"]["status"] == "cancelled"


def test_cancelling_is_idempotent_but_refuses_a_finished_job(tmp_path: pathlib.Path) -> None:
    case_dir, job = _running_job(tmp_path)
    first = cancel_case_job(case_dir, job_id=job.job_id)
    second = cancel_case_job(case_dir, job_id=job.job_id)
    assert second == first

    other = start_case_job(
        case_dir,
        action_id="forensics.snapshot",
        action_label="Snapshot",
        params={"case_dir": str(case_dir)},
    )
    complete_case_job(case_dir, job_id=other.job_id, message="done")
    with pytest.raises(ValueError, match="already succeeded"):
        cancel_case_job(case_dir, job_id=other.job_id)


def test_cancelling_an_unknown_job_raises(tmp_path: pathlib.Path) -> None:
    case_dir, _job = _running_job(tmp_path)
    with pytest.raises(ValueError, match="not found"):
        cancel_case_job(case_dir, job_id="JOB-does-not-exist")


class _StubCallback:
    """Minimal object exposing the helpers ``_tui_callback_case.handle`` binds."""

    import dataclasses as dataclasses
    import json as json
    import pathlib as pathlib
    import time as time

    _asdict = staticmethod(dataclasses.asdict)

    def __getattr__(self, name: str):
        if name == "_require":
            return lambda params, key: params[key]
        if name == "_opt":
            return lambda value: value
        if name == "_ok":
            return lambda data, message: {"ok": True, "message": message, "data": data}
        if name == "_err":
            return lambda message: {"ok": False, "message": message}
        return lambda *args, **kwargs: None


def test_the_tui_handler_cancels_a_job(tmp_path: pathlib.Path) -> None:
    """The action reaches the engine through the shared handler, not just tests."""
    from dfs_headless_cli._tui_callback_case import handle

    case_dir, job = _running_job(tmp_path)

    result = handle(
        None,
        "case.cancel_job",
        {"case_dir": str(case_dir), "job_id": job.job_id, "reason": "stop"},
        cb=_StubCallback(),
    )

    assert result is not None and result["ok"] is True
    assert "Cancelled job" in result["message"]
    assert result["data"]["status"] == "cancelled"
