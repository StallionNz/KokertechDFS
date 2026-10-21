"""A case record must keep its logs when the case moves or is imported.

Job and runtime-session log locations used to be stored as absolute paths, so
moving a case made every log pointer stale and a bundle carried the exporter's
paths. Stored paths are now case-relative, and anything that escapes the
workspace is refused instead of being read or written.
"""

from __future__ import annotations

import dataclasses
import pathlib
import shutil

from dfs.core._case_common import _utc_now
from dfs.core._case_runtime import (
    _runtime_session_events,
    record_case_runtime_session_event,
    start_case_runtime_session,
)
from dfs.core._case_store import CaseStore
from dfs.core.case import (
    case_job_details,
    complete_case_job,
    create_case_workspace,
    load_case_manifest,
    start_case_job,
)


def _case(tmp_path: pathlib.Path, case_id: str = "CASE-MOVE") -> pathlib.Path:
    case_dir = tmp_path / "caseA"
    create_case_workspace(case_dir=case_dir, case_id=case_id, examiner="Examiner", title="Move")
    return case_dir


def _completed_job(case_dir: pathlib.Path) -> str:
    job = start_case_job(case_dir, action_id="case.demo", action_label="demo", params={})
    complete_case_job(case_dir, job_id=job.job_id, message="finished")
    return job.job_id


def test_job_log_path_is_stored_relative_to_the_case(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    _completed_job(case_dir)

    stored = load_case_manifest(case_dir).jobs[0].logs_path
    assert stored is not None
    assert not pathlib.Path(stored).is_absolute()
    assert (case_dir / stored).is_file()


def test_a_moved_case_still_shows_its_job_log(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    job_id = _completed_job(case_dir)

    moved = tmp_path / "caseB"
    shutil.move(str(case_dir), str(moved))

    tail = case_job_details(moved, job_id=job_id)["job"]["logs_tail"]
    assert len(tail) == 2
    assert tail[-1]["message"] == "finished"


def test_a_zero_limit_returns_no_lines(tmp_path: pathlib.Path) -> None:
    """``limit=0`` means zero lines, not "every line" (the old ``[-0:]`` bug)."""
    from dfs.core._case_jobs import _job_logs_tail

    case_dir = _case(tmp_path)
    _completed_job(case_dir)

    logs = _job_logs_tail(case_dir, load_case_manifest(case_dir).jobs[0], limit=0)

    assert logs.tail == []
    assert logs.status == "empty"


def test_a_job_log_path_outside_the_case_is_refused(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    job_id = _completed_job(case_dir)
    outside = tmp_path / "outside.txt"
    outside.write_text("not part of the case\n", encoding="utf-8")

    store = CaseStore.open(case_dir)
    manifest = store.load_manifest()
    store.persist_job(
        dataclasses.replace(manifest.jobs[0], logs_path=str(outside)),
        case_updated_at_utc=_utc_now(),
        event_type="job.updated",
    )

    detail = case_job_details(case_dir, job_id=job_id)["job"]
    # The refusal is a verdict beside the tail, never a fabricated log line:
    # an operator must not read an entry the job never wrote (F-4 R1/R2).
    assert detail["logs_tail"] == []
    assert detail["logs_status"] == "unavailable"
    assert "outside the case workspace" in (detail["logs_error"] or "")
    assert "not part of the case" not in str(detail)


def test_runtime_session_log_is_relative_and_records_events(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    session = start_case_runtime_session(
        case_dir,
        name="hook",
        app_id="app",
        session_kind="hook",
        attach_mode="spawn",
    )
    assert not pathlib.Path(session.logs_path or "").is_absolute()
    assert not pathlib.Path(session.summary_path or "").is_absolute()

    record_case_runtime_session_event(
        case_dir,
        session_id=session.session_id,
        event={"event_type": "message", "message": "hello"},
    )

    reloaded = load_case_manifest(case_dir).runtime_sessions[0]
    events = _runtime_session_events(case_dir, reloaded, limit=10)
    assert events
    assert events[0]["event"]["message"] == "hello"
