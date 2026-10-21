from __future__ import annotations

import dataclasses
import json
import pathlib
import sqlite3

from dfs.core.case import (
    CaseStore,
    add_case_runtime_session_script,
    complete_case_job,
    create_case_workspace,
    load_case_manifest,
    record_case_runtime_session_event,
    register_case_artifact,
    register_case_artifact_with_status,
    start_case_job,
    start_case_runtime_session,
    update_case_runtime_session,
)


class _CountingConnection:
    """Delegating proxy that records every schema DDL run made on a connection."""

    def __init__(self, connection: sqlite3.Connection, runs: list[str]) -> None:
        self._connection = connection
        self._runs = runs

    def __getattr__(self, name: str):
        return getattr(self._connection, name)

    def executescript(self, script: str):
        self._runs.append(script)
        return self._connection.executescript(script)


def test_reopening_a_case_does_not_rebuild_the_schema(tmp_path: pathlib.Path, monkeypatch) -> None:
    """The schema is created once per store, not on every open.

    One artifact registration opens the case store three times (conflict check,
    id allocation, persist), and every open used to re-run the whole DDL block
    and commit it: measured at ~3 ms and one fsync per open, i.e. ~9 ms of a
    ~48 ms registration spent re-creating tables that already exist.
    """
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir,
        case_id="CASE-SCHEMA",
        examiner="Examiner",
        title="Schema Case",
    )

    ddl_runs: list[str] = []
    real_connect = CaseStore._connect

    def counting_connect(store: CaseStore):
        return _CountingConnection(real_connect(store), ddl_runs)

    monkeypatch.setattr(CaseStore, "_connect", counting_connect)

    for index in range(4):
        artifact_file = case_dir / "derived" / f"schema-{index}.json"
        artifact_file.write_text("{}", encoding="utf-8")
        register_case_artifact(
            case_dir=case_dir,
            path=artifact_file,
            category="case-enrichment",
            source_command="bench",
        )

    assert ddl_runs == [], "an existing store must not re-create its tables"


def test_manifest_snapshot_carries_every_registration_immediately(
    tmp_path: pathlib.Path,
) -> None:
    """``case_manifest.json`` is read back by the GUI and the report writers.

    It therefore has to be current the moment a registration returns: never a
    version behind the store, and an update has to replace its row rather than
    duplicate it.
    """
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir,
        case_id="CASE-SNAPSHOT",
        examiner="Examiner",
        title="Snapshot Case",
    )
    snapshot_path = case_dir / "case_manifest.json"

    artifact_ids = []
    for index in range(3):
        artifact_file = case_dir / "derived" / f"snapshot-{index}.json"
        artifact_file.write_text("{}", encoding="utf-8")
        artifact_ids.append(
            register_case_artifact(
                case_dir=case_dir,
                path=artifact_file,
                category="case-enrichment",
                source_command="bench",
            ).artifact_id
        )

    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    assert [item["artifact_id"] for item in snapshot["artifacts"]] == artifact_ids

    register_case_artifact(
        case_dir=case_dir,
        path=case_dir / "derived" / "snapshot-0.json",
        category="case-enrichment",
        source_command="bench",
        description="re-registered with a new description",
        on_conflict="replace",
    )

    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    assert len(snapshot["artifacts"]) == 3, "an update must replace, not duplicate"
    assert snapshot["artifacts"][0]["description"] == "re-registered with a new description"


def test_case_workspace_creates_sqlite_store_and_manifest_snapshot(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir,
        case_id="CASE-SQLITE",
        examiner="Examiner",
        title="SQLite Case",
    )

    assert (case_dir / "case_store.sqlite3").exists()
    assert (case_dir / "case_manifest.json").exists()
    assert load_case_manifest(case_dir).case_id == "CASE-SQLITE"


def test_case_store_persists_artifact_description_round_trip(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir,
        case_id="CASE-DESC-STORE",
        examiner="Examiner",
        title="Description Case",
    )
    artifact_file = case_dir / "derived" / "desc.json"
    artifact_file.write_text("{}", encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir,
        path=artifact_file,
        category="case-enrichment",
        source_command="case enrich",
        description="Derived enrichment dataset for CASE-DESC-STORE.",
    )

    # SQLite row carries the description column.
    with sqlite3.connect(case_dir / "case_store.sqlite3") as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT description FROM artifacts WHERE category = ?", ("case-enrichment",)
        ).fetchone()
    assert row is not None
    assert row["description"] == "Derived enrichment dataset for CASE-DESC-STORE."

    # Manifest snapshot and store round-trip preserve it.
    manifest = load_case_manifest(case_dir)
    assert manifest.artifacts[0].description == "Derived enrichment dataset for CASE-DESC-STORE."
    snapshot = json.loads((case_dir / "case_manifest.json").read_text(encoding="utf-8"))
    assert (
        snapshot["artifacts"][0]["description"] == "Derived enrichment dataset for CASE-DESC-STORE."
    )


def test_case_store_migrates_pre_description_artifacts_table(tmp_path: pathlib.Path) -> None:
    """Old stores without the description column get it added in place."""
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir,
        case_id="CASE-OLD-DESC",
        examiner="Examiner",
        title="Old Schema Case",
    )
    with sqlite3.connect(case_dir / "case_store.sqlite3") as conn:
        conn.execute("ALTER TABLE artifacts DROP COLUMN description")

    artifact_file = case_dir / "derived" / "migrated.json"
    artifact_file.write_text("{}", encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir,
        path=artifact_file,
        category="intel-ioc",
        source_command="intel ioc",
    )

    manifest = load_case_manifest(case_dir)
    assert manifest.artifacts[0].description == (
        "Threat-intelligence lookup result (IOC/CVE/VT/OTX/STIX/TAXII)."
    )
    with sqlite3.connect(case_dir / "case_store.sqlite3") as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(artifacts)").fetchall()}
    assert "description" in columns


def test_a_manifest_read_does_not_create_the_store(tmp_path: pathlib.Path) -> None:
    """Reading a case must not migrate it into a new store.

    The read path used ``CaseStore.open``, which creates the store and migrates
    ``case_manifest.json`` into it — so deleting ``case_store.sqlite3`` and then
    reading recreated it, and the integrity report verified the trail it had just
    written (D-1). The JSON is written on every manifest save, so the read can
    answer from it; migration still happens when something opens the store for
    real, which the second half of this test checks.
    """
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir,
        case_id="CASE-MIGRATE",
        examiner="Examiner",
        title="Migration Case",
    )
    artifact_file = case_dir / "evidence" / "sample.txt"
    artifact_file.parent.mkdir(parents=True, exist_ok=True)
    artifact_file.write_text("sample", encoding="utf-8")
    artifact = register_case_artifact(
        case_dir=case_dir,
        path=artifact_file,
        category="sample",
        source_command="test",
    )
    (case_dir / "case_store.sqlite3").unlink()

    manifest = load_case_manifest(case_dir)

    assert not (case_dir / "case_store.sqlite3").exists()
    assert [item.artifact_id for item in manifest.artifacts] == [artifact.artifact_id]

    store = CaseStore.open(case_dir)

    assert (case_dir / "case_store.sqlite3").exists()
    assert [item.artifact_id for item in store.load_manifest().artifacts] == [artifact.artifact_id]


def test_case_store_allocates_monotonic_ids_and_appends_hash_chain(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir,
        case_id="CASE-AUDIT",
        examiner="Examiner",
        title="Audit Case",
    )
    store = CaseStore.open(case_dir)

    assert store.allocate_id("artifact", prefix="artifact") == "artifact-0001"
    assert store.allocate_id("artifact", prefix="artifact") == "artifact-0002"

    first = store.append_event("case", "CASE-AUDIT", "test.first", {"n": 1}, actor="Tester")
    second = store.append_event("case", "CASE-AUDIT", "test.second", {"n": 2}, actor="Tester")

    chain = store.event_chain()
    assert len(chain) >= 3
    assert second.previous_hash == first.event_hash
    assert dataclasses.asdict(chain[-1])["event_hash"] == second.event_hash


def test_case_mutations_persist_direct_sqlite_rows_and_manifest_snapshot(
    tmp_path: pathlib.Path,
) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir,
        case_id="CASE-MUTATE",
        examiner="Examiner",
        title="Mutation Case",
    )

    artifact_file = case_dir / "derived" / "artifact.json"
    artifact_file.write_text("{}", encoding="utf-8")
    artifact = register_case_artifact(
        case_dir=case_dir,
        path=artifact_file,
        category="analysis-output",
        source_command="analysis run",
        metadata={"version": 1},
    )
    artifact_file.write_text('{"updated": true}', encoding="utf-8")
    updated_artifact = register_case_artifact_with_status(
        case_dir=case_dir,
        path=artifact_file,
        category="analysis-output",
        source_command="analysis run",
        metadata={"version": 2},
    ).artifact

    job = start_case_job(
        case_dir,
        action_id="analysis.run",
        action_label="Analysis Run",
        params={"case_dir": case_dir, "artifact_id": artifact.artifact_id},
    )
    completed_job = complete_case_job(
        case_dir,
        job_id=job.job_id,
        message="Analysis complete",
        payload={"artifact_id": artifact.artifact_id},
    )

    script_path = tmp_path / "hook.js"
    script_path.write_text("send('hook');", encoding="utf-8")
    session = start_case_runtime_session(
        case_dir,
        name="Hook",
        app_id="com.example.app",
        session_kind="hook",
        attach_mode="spawn",
        metadata={"preflight": {"status": "ok"}},
    )
    session = add_case_runtime_session_script(
        case_dir,
        session_id=session.session_id,
        label="Hook Script",
        path=str(script_path),
        source_command="runtime.hook",
    )
    session = update_case_runtime_session(
        case_dir,
        session_id=session.session_id,
        status="active",
        connect_increment=1,
        result_artifact_ids_append=[artifact.artifact_id],
    )
    session = record_case_runtime_session_event(
        case_dir,
        session_id=session.session_id,
        event={"timestamp_utc": "2026-05-10T00:00:00+00:00", "message": "loaded"},
    )

    manifest = load_case_manifest(case_dir)
    snapshot = json.loads((case_dir / "case_manifest.json").read_text(encoding="utf-8"))
    assert manifest.artifacts[0] == updated_artifact
    assert snapshot["artifacts"][0]["metadata"] == {"version": 2}
    assert snapshot["jobs"][0]["status"] == completed_job.status == "succeeded"
    assert snapshot["runtime_sessions"][0]["event_count"] == session.event_count == 1

    with sqlite3.connect(case_dir / "case_store.sqlite3") as conn:
        conn.row_factory = sqlite3.Row
        artifact_row = conn.execute(
            "SELECT metadata_json FROM artifacts WHERE artifact_id = ?",
            (updated_artifact.artifact_id,),
        ).fetchone()
        job_row = conn.execute(
            "SELECT status, result_artifact_ids_json FROM jobs WHERE job_id = ?",
            (completed_job.job_id,),
        ).fetchone()
        session_row = conn.execute(
            """
            SELECT status, connect_count, event_count, script_inventory_json
            FROM runtime_sessions
            WHERE session_id = ?
            """,
            (session.session_id,),
        ).fetchone()

    assert artifact_row is not None
    assert json.loads(artifact_row["metadata_json"]) == {"version": 2}
    assert job_row is not None
    assert job_row["status"] == "succeeded"
    assert json.loads(job_row["result_artifact_ids_json"]) == [artifact.artifact_id]
    assert session_row is not None
    assert session_row["status"] == "active"
    assert session_row["connect_count"] == 1
    assert session_row["event_count"] == 1
    assert len(json.loads(session_row["script_inventory_json"])) == 1
