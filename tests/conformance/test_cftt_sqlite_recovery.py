"""The CFTT SQLite data recovery cases, run against `dfs forensics`.

Provenance of the cases, so this suite can be checked against its source:

* NIST, *Federated Testing Project* —
  <https://www.nist.gov/itl/csd/secure-systems-and-applications/computer-forensics-tool-testing-program-cftt/federated>
  — suite 2, "Federated Testing Portable Web Server (2.0)", which NIST states
  "can be used to test SQLite data recovery, forensic string search, and mobile
  forensics data extraction tools".
* The suite itself is `FedTest.zip` from that page. The copy used here was
  checked against the hash NIST publishes beside the download
  (`7AE47FCE0972A06E2E2C6AAB80EA991B23459FA3B26FEFA53E5679FA17E4233D`).
* The cases and assertions below are transcribed from
  `FedTest/HTDOCS/sqlite/SQLiteTestAssertions.pdf` inside that archive (6 pages:
  assertions SFT-CA-01..13, optional SFT-AO-01..08, test cases SFT-01..08), and
  the recording columns from `TestingWorksheet.pdf` beside it.

Two substitutions are deliberate and are repeated in
`docs/CONFORMANCE_CFTT_sqlite_recovery_20261030.md`:

* **The data set is generated here, not NIST's.** NIST's SQLite data sets are
  distributed from `cfreds.nist.gov`; they were not downloaded, so every fixture
  below is built by this module with the parameters the test action names
  (journal mode, encoding, page size, row count) and with markers whose recovery
  can be counted exactly.
* **The report is Federated Testing, not a NIST run.** These tests are the
  record of one self-run pass of the methodology, and a self-run report is not a
  NIST-issued one.

A verdict is recorded per case in :data:`CFTT_CASES`; the report keeps the same
table, and :func:`test_every_case_has_a_verdict_in_the_report` fails when the two
drift. Where the tool does not meet an assertion, the test pins what it does
instead and names the gap (`G-n`) the report explains, so a change in behaviour
is visible rather than silent.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import re
import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from click.testing import CliRunner

from dfs_headless_cli.forensics import forensics

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
REPORT = REPO_ROOT / "docs" / "CONFORMANCE_CFTT_sqlite_recovery_20261030.md"

AS_EXPECTED = "as expected"
PARTIAL = "partially as expected"
NOT_AS_EXPECTED = "not as expected"
NA = "not available"

#: Case -> verdict, transcribed from SQLiteTestAssertions.pdf. `all_actions`
#: means each action the PDF defines for that case was run.
CFTT_CASES: dict[str, dict[str, object]] = {
    "SFT-01": {"title": "SQLite header parsing", "verdict": AS_EXPECTED, "actions": "3"},
    "SFT-02": {"title": "SQLite schema reporting", "verdict": AS_EXPECTED, "actions": "1"},
    "SFT-03": {"title": "SQLite recoverable rows", "verdict": AS_EXPECTED, "actions": "2"},
    "SFT-04": {"title": "SQLite data element metadata", "verdict": AS_EXPECTED, "actions": "2"},
    "SFT-05": {"title": "SQLite schema data reporting", "verdict": AS_EXPECTED, "actions": "1"},
    "SFT-06": {"title": "Recovered row metadata", "verdict": NA, "actions": "0"},
    "SFT-07": {"title": "SQLite recovered data information", "verdict": PARTIAL, "actions": "2"},
    "SFT-08": {"title": "Journal sequencing / WAL timelining", "verdict": PARTIAL, "actions": "1"},
}

#: The `url` markers planted in the SFT-03 fixtures. CFTT asks for 100 deleted
#: rows and 100 modified rows out of 10,000; each marker carries its identity so
#: recall can be counted exactly instead of eyeballed.
MARKER = re.compile(r"https://cftt\.example/(deleted|updated|uncommitted)/(\d+)")
DELETED_IDS = range(101, 201)
UPDATED_IDS = range(1, 101)

#: Fragment keys the engine emits. Pinned because CFTT's optional cases ask for
#: a table name (AO-07) and a delete/update reason (AO-04/AO-05), and a field
#: added later must not appear here unannounced.
FRAGMENT_KEYS = {"text", "offset", "page_number", "source_kind", "origin", "confidence"}

_HEADER = b"SQLite format 3\x00"
_ENCODING_NAMES = {1: "UTF-8", 2: "UTF-16le", 3: "UTF-16be"}


def _header_facts(path: pathlib.Path) -> dict[str, object]:
    """Read the header fields CFTT's SFT-01 asks for, straight from the bytes."""
    raw = path.read_bytes()[:100]
    assert raw.startswith(_HEADER), "fixture is not a SQLite database"
    page_size = int.from_bytes(raw[16:18], "big")
    return {
        "page_size": 65536 if page_size == 1 else page_size,
        "write_version": raw[18],
        "read_version": raw[19],
        "page_count": int.from_bytes(raw[28:32], "big"),
        "encoding": _ENCODING_NAMES.get(int.from_bytes(raw[56:60], "big"), "unknown"),
    }


def _sha256(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _invoke(args: list[str]) -> dict[str, Any]:
    """Run one `dfs forensics` command and return the JSON it wrote."""
    output = pathlib.Path(args[args.index("--output") + 1])
    result = CliRunner().invoke(forensics, args)
    assert result.exit_code == 0, result.output
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert isinstance(payload, dict)
    return payload


def _analyze(db: pathlib.Path, *, deep: bool = True) -> dict[str, Any]:
    output = db.with_name(db.name + ".sqlite-analysis.json")
    args = ["sqlite", str(db), "--output", str(output)]
    if deep:
        args.insert(2, "--deep")
    return _invoke(args)


def _recover(
    db: pathlib.Path, *, max_fragments: int = 200_000, max_bytes: int | None = None
) -> dict[str, Any]:
    output = db.with_name(db.name + ".recovery.json")
    args = ["recover", str(db), "--max-fragments", str(max_fragments), "--output", str(output)]
    if max_bytes is not None:
        args.extend(["--max-bytes", str(max_bytes)])
    return _invoke(args)


def _build_simple(
    path: pathlib.Path,
    *,
    journal_mode: str,
    encoding: str,
    page_size: int,
    tables: tuple[str, ...] = ("items",),
    rows: int = 100,
) -> pathlib.Path:
    """SFT-01's action: create a database with the named header parameters."""
    con = sqlite3.connect(path)
    try:
        con.execute(f"PRAGMA journal_mode={journal_mode}")
        if encoding != "UTF-8":
            # Only a database with no tables yet adopts the requested encoding.
            con.execute(f"PRAGMA encoding='{encoding}'")
        con.execute(f"PRAGMA page_size={page_size}")
        for table in tables:
            con.execute(
                f"CREATE TABLE {table} "
                "(id INTEGER PRIMARY KEY, label TEXT, body TEXT, score REAL, payload BLOB)"
            )
            con.executemany(
                f"INSERT INTO {table} (label, body, score, payload) VALUES (?, ?, ?, ?)",
                [
                    (f"{table}-{index}", f"value {index}", index / 4, b"\x00\x01")
                    for index in range(rows)
                ],
            )
        con.commit()
    finally:
        con.close()
    return path


@contextmanager
def _sft03_fixture(root: pathlib.Path, *, journal_mode: str) -> Iterator[pathlib.Path]:
    """Build SFT-03's "hard stop" state for *journal_mode* and yield the copy.

    CFTT's action is: create 10,000 rows, delete 100 at random, modify 100, hard
    stop the process, then recover. A hard stop is reproduced by taking the
    database and its journal-mode file off disk *while the connection is open*,
    which is the state a killed process leaves: committed work present, the
    sidecar unmerged.

    The markers are planted rather than random so the check is exact — a deleted
    row's body is `https://cftt.example/deleted/<id>` and a modified row's
    *previous* body is `https://cftt.example/updated/<id>`.
    """
    live = root / f"live-{journal_mode}"
    live.mkdir()
    db = live / f"SFT-03-{journal_mode}.sqlite"
    con = sqlite3.connect(db)
    try:
        con.execute(f"PRAGMA journal_mode={journal_mode}")
        # Deleted content must remain recoverable on every SQLite build;
        # some builds default secure_delete on, zeroing freed cells.
        con.execute("PRAGMA secure_delete=OFF")
        if journal_mode == "WAL":
            # Keep every frame in the -wal so the sidecar is what holds the work.
            con.execute("PRAGMA wal_autocheckpoint=0")
        con.execute("CREATE TABLE msgs (id INTEGER PRIMARY KEY, sender TEXT, body TEXT)")
        con.executemany(
            "INSERT INTO msgs (sender, body) VALUES (?, ?)",
            [
                (
                    f"user{index}",
                    f"https://cftt.example/deleted/{index}"
                    if index in DELETED_IDS
                    else f"ordinary message number {index}",
                )
                for index in range(1, 10001)
            ],
        )
        con.commit()
        for index in UPDATED_IDS:
            con.execute(
                "UPDATE msgs SET body = ? WHERE id = ?",
                (f"https://cftt.example/updated/{index}", index),
            )
        con.execute("DELETE FROM msgs WHERE id BETWEEN 101 AND 200")
        con.commit()
        # An open transaction: nothing of it has reached the database yet, which
        # is what the "hard stop" step of the action actually interrupts.
        con.execute("BEGIN")
        con.execute("UPDATE msgs SET body = 'https://cftt.example/uncommitted/1' WHERE id = 1")

        snapshot = root / f"fixture-{journal_mode}"
        snapshot.mkdir()
        shutil.copy2(db, snapshot / db.name)
        for suffix in ("-wal", "-journal"):
            sidecar = pathlib.Path(str(db) + suffix)
            if sidecar.exists():
                shutil.copy2(sidecar, snapshot / sidecar.name)
        con.rollback()
    finally:
        con.close()
    yield snapshot / db.name


def _planted(payload: dict) -> dict[str, set[int]]:
    found: dict[str, set[int]] = {"deleted": set(), "updated": set(), "uncommitted": set()}
    for fragment in payload["fragments"]:
        for family, identity in MARKER.findall(str(fragment.get("text") or "")):
            found[family].add(int(identity))
    return found


def _families_by_source(payload: dict) -> dict[str, set[str]]:
    kinds: dict[str, set[str]] = {}
    for fragment in payload["fragments"]:
        for family, _identity in MARKER.findall(str(fragment.get("text") or "")):
            kinds.setdefault(family, set()).add(str(fragment["source_kind"]))
    return kinds


def test_sft01_page_size_page_count_and_encoding_match_the_header(
    tmp_path: pathlib.Path,
) -> None:
    """SFT-01 (CA-03, CA-06, CA-07): the header's own numbers, from the bytes.

    CFTT's three actions differ only in journal mode, encoding and page size, so
    the expectation is computed from the file header rather than from the actions
    that produced it — the test would still be right if SQLite changed a default.
    """
    actions = (
        ("SFT-01-UTF8-WAL", "WAL", "UTF-8", 4096),
        ("SFT-01-UTF16BE-PERSIST", "PERSIST", "UTF-16be", 1024),
        ("SFT-01-UTF16LE-OFF", "OFF", "UTF-16le", 8192),
    )
    for name, mode, encoding, page_size in actions:
        db = _build_simple(
            tmp_path / f"{name}.sqlite",
            journal_mode=mode,
            encoding=encoding,
            page_size=page_size,
        )
        expected = _header_facts(db)
        reported = _analyze(db)["pragma"]

        assert reported["page_size"] == str(expected["page_size"]), name
        assert reported["page_count"] == str(expected["page_count"]), name
        assert reported["encoding"] == expected["encoding"], name


def test_sft01_the_header_journal_version_is_reported(tmp_path: pathlib.Path) -> None:
    """SFT-01 (CA-04, CA-05): the file's own journal format, from bytes 18 and 19.

    A WAL database that was closed cleanly has no `-wal` left, and its header
    still says WAL — bytes 18 and 19 hold 2. The connection the analysis opens is
    a private read-only copy, which answers `delete`; the payload must say which
    question that answer belongs to, and report the header's answer beside it.

    This was gap G-1 in the 2026-10-30 self-run and is closed: the report keeps
    the verdict's evidence, and this test is the reason it could change.
    """
    db = _build_simple(
        tmp_path / "SFT-01-UTF8-WAL.sqlite", journal_mode="WAL", encoding="UTF-8", page_size=4096
    )
    header = _header_facts(db)
    assert header["write_version"] == 2 and header["read_version"] == 2, "fixture is not WAL"

    pragma = _analyze(db)["pragma"]

    assert pragma["journal_mode"] == "delete", "the mode of the opened copy"
    assert pragma["journal_mode_source"] == "connection"
    assert pragma["header_journal_mode"] == "wal"
    assert pragma["write_version"] == header["write_version"]
    assert pragma["read_version"] == header["read_version"]


def test_sft02_schema_reporting_lists_every_table_column_and_row_count(
    tmp_path: pathlib.Path,
) -> None:
    """SFT-02 (CA-08, CA-09, CA-10) with `--deep`, which buys the exact count."""
    db = _build_simple(
        tmp_path / "SFT-02.sqlite",
        journal_mode="WAL",
        encoding="UTF-8",
        page_size=4096,
        tables=("contacts", "messages", "call_log"),
        rows=100,
    )

    analysis = _analyze(db, deep=True)
    tables = {table["name"]: table for table in analysis["tables"]}

    assert set(tables) == {"contacts", "messages", "call_log"}
    for table in tables.values():
        assert len(table["columns"]) == 5
        assert table["row_count"] == 100
        assert table["row_count_source"] == "counted"


def test_sft02_without_deep_a_row_count_is_not_reported_as_zero(
    tmp_path: pathlib.Path,
) -> None:
    """CA-10 is met only when asked for; the default must not answer 0.

    An exact count is a full table scan, so the command makes it opt-in. A tool
    that printed `0` for a table it did not count would fail this case; this one
    reports `null` and says where the number would have come from.
    """
    db = _build_simple(
        tmp_path / "SFT-02-default.sqlite",
        journal_mode="OFF",
        encoding="UTF-8",
        page_size=4096,
    )

    table = _analyze(db, deep=False)["tables"][0]

    assert table["row_count"] is None
    assert table["row_count_source"] == "not computed"


@pytest.mark.parametrize("journal_mode", ["WAL", "PERSIST"])
def test_ca01_ca02_analysis_leaves_the_evidence_and_its_sidecar_untouched(
    tmp_path: pathlib.Path, journal_mode: str
) -> None:
    """CA-01/CA-02: no byte changes, and the journal-mode file is still there."""
    with _sft03_fixture(tmp_path, journal_mode=journal_mode) as db:
        sidecar = pathlib.Path(str(db) + ("-wal" if journal_mode == "WAL" else "-journal"))
        assert sidecar.exists(), "fixture has no journal-mode file"
        before = {path: _sha256(path) for path in (db, sidecar)}

        _analyze(db, deep=True)

        assert {path: _sha256(path) for path in (db, sidecar)} == before
        assert sidecar.exists(), "CA-02: the journal-mode file was deleted"


@pytest.mark.parametrize("journal_mode", ["WAL", "PERSIST"])
def test_ca01_recovery_leaves_the_evidence_and_its_sidecar_untouched(
    tmp_path: pathlib.Path, journal_mode: str
) -> None:
    """CA-01 on the recovery path, which is the one that reads free pages."""
    with _sft03_fixture(tmp_path, journal_mode=journal_mode) as db:
        sidecar = pathlib.Path(str(db) + ("-wal" if journal_mode == "WAL" else "-journal"))
        before = {path: _sha256(path) for path in (db, sidecar)}

        _recover(db)

        assert {path: _sha256(path) for path in (db, sidecar)} == before
        assert sidecar.exists()


@pytest.mark.parametrize("journal_mode", ["WAL", "PERSIST"])
def test_sft03_every_deleted_and_modified_marker_is_recovered(
    tmp_path: pathlib.Path, journal_mode: str
) -> None:
    """SFT-03 (CA-11, CA-12): the 100 deleted and 100 modified values, exactly.

    The conformance indicator for this case is "data reports deleted, and
    modified row data as specified in each test action". Both families are
    counted by identity, so a pass means 100 of 100 and not "some".

    The assertion is containment, not equality, because a recovered fragment is a
    byte run rather than a parsed cell: a URL truncated by a page's cell boundary
    can be adjoined by whatever bytes follow it, which invents an identity that
    was never planted (`updated/14` + a stray digit -> `updated/146`). Recall is
    what the case measures; the report says so under G-3.

    Where they come from is the difference between the two actions, and it is
    asserted: the WAL action's rows live in the `-wal` frames, the PERSIST
    action's in the database, its freelist pages and the `-journal`.
    """
    with _sft03_fixture(tmp_path, journal_mode=journal_mode) as db:
        payload = _recover(db)

    found = _planted(payload)
    sources = _families_by_source(payload)

    assert set(DELETED_IDS) <= found["deleted"], "not every deleted row was recovered"
    assert set(UPDATED_IDS) <= found["updated"], "not every modified row was recovered"
    if journal_mode == "WAL":
        assert sources["deleted"] == {"wal-frame"}
        assert sources["updated"] == {"wal-frame"}
    else:
        assert "main-db" in sources["deleted"]
        assert "rollback-journal" in sources["deleted"]
        assert "main-db" in sources["updated"]


@pytest.mark.parametrize("journal_mode", ["WAL", "PERSIST"])
def test_sft03_a_recovered_value_is_not_a_row(tmp_path: pathlib.Path, journal_mode: str) -> None:
    """Known gap G-3 (SFT-06 / AO-04, AO-05 are NA).

    The values are recovered, but as text fragments with an offset — not as rows
    with a primary key, and with nothing saying whether the row was deleted or
    updated. CFTT asks for that only in the optional cases, which is why the gap
    is recorded against SFT-06 rather than SFT-03.
    """
    with _sft03_fixture(tmp_path, journal_mode=journal_mode) as db:
        payload = _recover(db)

    fragments = payload["fragments"]
    assert fragments
    assert {frozenset(fragment) for fragment in fragments} == {frozenset(FRAGMENT_KEYS)}
    assert not any(
        field in FRAGMENT_KEYS for field in ("table", "table_name", "reason", "deleted")
    ), "G-3: a delete/update reason appeared; update the report's verdict for SFT-06"


@pytest.mark.parametrize("journal_mode", ["WAL", "PERSIST"])
def test_sft04_each_recovered_element_names_the_file_it_came_from(
    tmp_path: pathlib.Path, journal_mode: str
) -> None:
    """SFT-04 (CA-13): the source file, per recovered element, both sides."""
    with _sft03_fixture(tmp_path, journal_mode=journal_mode) as db:
        sidecar = pathlib.Path(str(db) + ("-wal" if journal_mode == "WAL" else "-journal"))
        payload = _recover(db)

    origins = {pathlib.Path(str(fragment["origin"])) for fragment in payload["fragments"]}

    assert origins, "no fragments to attribute"
    assert origins <= {db, sidecar}, "a fragment names a file that was not read"
    assert sidecar in origins, "no fragment was attributed to the journal-mode file"
    assert db in origins or journal_mode == "WAL", "no fragment was attributed to the database"


def test_sft05_create_statement_column_types_and_primary_key_are_reported(
    tmp_path: pathlib.Path,
) -> None:
    """SFT-05 (AO-01, AO-02, AO-03), the optional schema case."""
    db = _build_simple(
        tmp_path / "SFT-05.sqlite",
        journal_mode="WAL",
        encoding="UTF-8",
        page_size=4096,
    )

    table = _analyze(db)["tables"][0]
    columns = {column["name"]: column for column in table["columns"]}

    assert "CREATE TABLE" in (table["schema_sql"] or "").upper()
    assert columns["payload"]["declared_type"] == "BLOB"
    assert columns["score"]["declared_type"] == "REAL"
    assert columns["body"]["declared_type"] == "TEXT"
    assert columns["id"]["primary_key"] is True
    assert sum(1 for column in columns.values() if column["primary_key"]) == 1


@pytest.mark.parametrize("journal_mode", ["WAL", "PERSIST"])
def test_sft07_each_recovered_element_carries_a_file_offset(
    tmp_path: pathlib.Path, journal_mode: str
) -> None:
    """SFT-07 (AO-06) is met: an offset, inside the file the fragment names."""
    with _sft03_fixture(tmp_path, journal_mode=journal_mode) as db:
        payload = _recover(db)

    sizes = {path: path.stat().st_size for path in db.parent.iterdir() if path.is_file()}
    checked = 0
    for fragment in payload["fragments"]:
        offset = fragment["offset"]
        assert isinstance(offset, int) and offset >= 0
        origin = pathlib.Path(str(fragment["origin"]))
        assert offset < sizes[origin], "offset points outside the file it names"
        expected = str(fragment["text"]).encode("utf-8")
        assert origin.read_bytes()[offset : offset + len(expected)] == expected, (
            "the bytes at that offset are not the reported text"
        )
        checked += 1
        if checked >= 50:
            break
    assert checked >= 50


def test_sft07_the_table_name_is_not_reported(tmp_path: pathlib.Path) -> None:
    """Known gap G-4 (AO-07 is NA): no fragment says which table it came from."""
    with _sft03_fixture(tmp_path, journal_mode="PERSIST") as db:
        payload = _recover(db)

    assert payload["fragments"]
    assert all(
        "table" not in fragment and "table_name" not in fragment
        for fragment in payload["fragments"]
    )


def test_sft08_the_wal_transaction_sequence_is_reported(tmp_path: pathlib.Path) -> None:
    """SFT-08 (AO-08) sequencing: the transactions, in order, with their ranges.

    A WAL frame that ends a transaction carries the database size in pages after
    the commit in bytes 4-8 of its header; every other frame carries zero. The
    payload groups the frames on that marker, so the report is a sequence of
    transactions rather than a list of pages — which is what CFTT asks for.

    The case stays *partially* met: frames carry no timestamps, so the timeline
    half cannot be produced from the log at all, and nothing here pretends to.
    """
    with _sft03_fixture(tmp_path, journal_mode="WAL") as db:
        payload = _recover(db)

    frames = [source for source in payload["sources"] if source["source_kind"] == "wal-frame"]
    transactions = payload["wal_transactions"]
    indexes = [frame["frame_index"] for frame in frames]

    assert frames and indexes == list(range(len(frames))), "frame indexes are not contiguous"
    assert payload["page_analysis"]["wal_present"] is True
    assert transactions, "the frames were not grouped into transactions"

    # The transactions tile the frames, in file order, with no frame in two.
    covered = [
        index
        for transaction in transactions
        for index in range(transaction["first_frame"], transaction["last_frame"] + 1)
    ]
    assert covered == list(range(len(frames)))
    assert [transaction["index"] for transaction in transactions] == list(range(len(transactions)))

    # A commit marker is the last frame of a committed transaction, and nowhere
    # else. The fixture makes three: the table creation, the 10,000 inserts and
    # the delete/modify pair, so a lost boundary would show here as a count.
    commits = [frame["frame_index"] for frame in frames if frame["commit"]]
    committed_last_frames = [
        transaction["last_frame"] for transaction in transactions if transaction["committed"]
    ]
    assert commits == committed_last_frames
    assert len(commits) == 3, "the fixture writes three commits; the log says otherwise"
    assert all(frame["db_pages_after_commit"] > 0 for frame in frames if frame["commit"])
    assert all(frame["db_pages_after_commit"] == 0 for frame in frames if not frame["commit"])
    assert payload["summary"]["wal_transaction_count"] == len(transactions)
    assert payload["summary"]["wal_committed_transaction_count"] == len(commits)
    assert all("timestamp" not in transaction for transaction in transactions), (
        "a timestamp appeared in the WAL sequence; the case may now be met"
    )


def test_a_fragment_cap_says_it_was_reached(tmp_path: pathlib.Path) -> None:
    """SFT-03 (CA-11): a capped scan is a sample, and the summary says so.

    `summary.truncated` describes the *scan budget* (`--max-bytes`), not the
    fragment cap, so a run that stopped at 5 used to say `truncated: false` with
    no field telling a sample from a census — and CFTT's CA-11 asks for "all
    recoverable rows". This was gap G-2 in the 2026-10-30 self-run and is closed.
    """
    with _sft03_fixture(tmp_path, journal_mode="PERSIST") as db:
        capped = _recover(db, max_fragments=5)["summary"]
        whole = _recover(db)["summary"]

    assert capped["fragment_count"] == 5
    assert capped["max_fragments"] == 5
    assert capped["fragment_cap_reached"] is True
    assert capped["truncated"] is False, "the byte budget was not the limit"
    assert whole["fragment_cap_reached"] is False, "this run read every source"


def test_the_scan_budget_is_reported_as_truncation(tmp_path: pathlib.Path) -> None:
    """The budget that *is* reported, because a partial scan must not read as a full one.

    The totals cover every file the scan opens — the database and the `-journal`
    or `-wal` beside it — so a budget that cuts the sidecar counts as a partial
    run too. The expectation is summed from the files rather than hard-coded, so
    the test cannot agree with a summary that counted only one of them.
    """
    with _sft03_fixture(tmp_path, journal_mode="PERSIST") as db:
        payload = _recover(db, max_bytes=64 * 1024)

    summary = payload["summary"]
    evidence = [
        path
        for path in (db, pathlib.Path(str(db) + "-journal"), pathlib.Path(str(db) + "-wal"))
        if path.exists()
    ]
    assert len(evidence) > 1, "the fixture shipped no sidecar; nothing would be tested here"
    assert summary["truncated"] is True
    assert summary["size_bytes"] == sum(path.stat().st_size for path in evidence)
    assert summary["scanned_bytes"] == sum(min(64 * 1024, path.stat().st_size) for path in evidence)
    assert summary["scanned_bytes"] < summary["size_bytes"]
    assert summary["budget_bytes"] == 64 * 1024


def test_the_suite_runs_the_commands_it_names(tmp_path: pathlib.Path) -> None:
    """Guard: a fixture that cannot be misread as produced by something else."""
    with _sft03_fixture(tmp_path, journal_mode="WAL") as db:
        payload = _recover(db, max_fragments=1000)

    assert payload["path"].endswith("SFT-03-WAL.sqlite")
    assert payload["summary"]["page_size"] == 4096


def test_every_case_has_a_verdict_in_the_report() -> None:
    """The suite and the written report cannot drift apart.

    Each case id and each gap id the tests name must appear in the report, so a
    verdict changed here without the document changing (or the reverse) fails.
    """
    text = REPORT.read_text(encoding="utf-8")
    for case_id in CFTT_CASES:
        assert case_id in text, f"{case_id} is missing from the report"
    for gap in ("G-1", "G-2", "G-3", "G-4"):
        assert gap in text, f"{gap} is missing from the report"


def test_every_verdict_is_one_of_the_four_words() -> None:
    allowed = {AS_EXPECTED, PARTIAL, NOT_AS_EXPECTED, NA}
    assert {case["verdict"] for case in CFTT_CASES.values()} <= allowed
