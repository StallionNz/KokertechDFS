"""One row is read with one query, not by rebuilding the whole case.

``CaseStore.get_job`` returned ``next(job for job in self.load_manifest().jobs ...)``
and ``get_runtime_session`` did the same, so a workflow step or a runtime metadata
write reconstructed every artifact, job and session in the case — three full table
scans — to touch one row. These tests fail on that implementation: the lookup is
wrapped so a manifest load is an error, not merely slower.
"""

from __future__ import annotations

import pathlib

import pytest

from dfs.core._case_store import CaseStore
from dfs.core.case import (
    create_case_workspace,
    register_case_artifact,
    start_case_job,
    start_case_runtime_session,
)


def _case(tmp_path: pathlib.Path) -> pathlib.Path:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-QUERY", examiner="Examiner", title="Queries"
    )
    artifact = case_dir / "evidence" / "capture.bin"
    artifact.write_bytes(b"evidence")
    register_case_artifact(
        case_dir=case_dir, path=artifact, category="forensics-dump", source_command="demo"
    )
    return case_dir


def _forbid_manifest_load(monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(self: CaseStore, *args: object, **kwargs: object) -> object:
        raise AssertionError("the lookup rebuilt the whole manifest")

    monkeypatch.setattr(CaseStore, "load_manifest", explode)


def test_get_job_reads_one_row_without_loading_the_manifest(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    case_dir = _case(tmp_path)
    job = start_case_job(
        case_dir,
        action_id="forensics.snapshot",
        action_label="Snapshot",
        params={"depth": 2},
    )

    _forbid_manifest_load(monkeypatch)
    read = CaseStore.open(case_dir).get_job(job.job_id)

    assert read is not None
    assert read.job_id == job.job_id
    assert read.status == "running"
    assert read.attempt_count == 1
    assert read.params == {"depth": 2}
    assert [step.step_id for step in read.steps] == [step.step_id for step in job.steps]


def test_get_job_matches_the_whole_manifest_mapping(tmp_path: pathlib.Path) -> None:
    """The one-row lookup and ``load_manifest`` must build the same job.

    Two hand-written column mappings drift; a resumed job then carries fields the
    list view shows differently. Equality against the full load is the guard.
    """
    case_dir = _case(tmp_path)
    job = start_case_job(
        case_dir,
        action_id="extraction.sms",
        action_label="SMS",
        params={"limit": 50},
        device_serial="SERIAL-1",
    )
    store = CaseStore.open(case_dir)

    listed = next(item for item in store.load_manifest().jobs if item.job_id == job.job_id)

    assert store.get_job(job.job_id) == listed


def test_get_runtime_session_reads_one_row_without_loading_the_manifest(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    case_dir = _case(tmp_path)
    session = start_case_runtime_session(
        case_dir,
        name="Attach to app",
        app_id="com.example.target",
        session_kind="attach",
        attach_mode="spawn",
        device_id="SERIAL-1",
    )

    _forbid_manifest_load(monkeypatch)
    read = CaseStore.open(case_dir).get_runtime_session(session.session_id)

    assert read is not None
    assert read.session_id == session.session_id
    assert read.app_id == "com.example.target"
    assert read.script_inventory == []


def test_get_runtime_session_matches_the_whole_manifest_mapping(
    tmp_path: pathlib.Path,
) -> None:
    case_dir = _case(tmp_path)
    session = start_case_runtime_session(
        case_dir,
        name="Attach to app",
        app_id="com.example.target",
        session_kind="attach",
        attach_mode="spawn",
    )
    store = CaseStore.open(case_dir)

    listed = next(
        item
        for item in store.load_manifest().runtime_sessions
        if item.session_id == session.session_id
    )

    assert store.get_runtime_session(session.session_id) == listed


def test_an_unknown_job_and_session_are_none_not_an_error(tmp_path: pathlib.Path) -> None:
    store = CaseStore.open(_case(tmp_path))

    assert store.get_job("job-9999") is None
    assert store.get_runtime_session("rt-9999") is None
