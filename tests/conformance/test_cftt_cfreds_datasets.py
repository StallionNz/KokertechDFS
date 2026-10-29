"""The CFTT SQLite cases re-run against NIST's own cfreds data sets.

The first suite (`test_cftt_sqlite_recovery.py`) generates its fixtures with the
parameters each test action names, because NIST's data sets were not downloaded
when the self-run report was written. They are downloadable: the readme inside
`FedTest.zip` points at three public folders, and

    https://cfreds.nist.gov/api/datasets

lists each data set with its folder URL. The three relevant ones are

* `SQLite Databases (Header and Table info)` — **header/**
* `SQLite Data Recovery (deleted and modified records)` — **recovery/**
* `SQLite Database containing BLOB data` — **blob/** (two files, 196 MiB each)

Each folder carries `SQLiteDocumentation.rtf`; the expectations below are
transcribed from it, not inferred from the tool. The data is deliberately not in
the repository — one file is 196 MiB — so each test skips, with the reason, when
its folder is absent. Set `DFS_CFREDS_SQLITE` to a directory holding those three
folders to run them; see §5 of
`docs/CONFORMANCE_CFTT_sqlite_recovery_20261030.md` for the fetch.

What these tests are for: the generated fixtures plant text markers, and a
content scan can find text. NIST's recovery data set deletes rows from
`invoice_items`, whose columns are all numeric — so the same scan recovers none
of them. That difference is the point of running against the real data, and
`test_sft03_nists_deleted_rows_are_not_recovered` pins it rather than hiding it.
Its complement, `test_sft03_nists_deleted_rows_are_still_in_the_evidence`, reads
the same rows out of the page images, so the two together say "present in the
evidence, invisible to the scanner" instead of leaving "not recovered" open to
being read as "not there".
"""

from __future__ import annotations

import os
import pathlib

import pytest

# The page-level reader beside this file; pytest puts this directory on the path.
from _sqlite_cell_probe import rows_present

from dfs.modules.forensics.recovery import recover_deleted_records
from dfs.modules.forensics.sqlite_analyzer import analyze_sqlite

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
DATASET_ROOT = pathlib.Path(
    os.environ.get("DFS_CFREDS_SQLITE") or REPO_ROOT / ".scratch" / "cftt" / "nist"
)
REPORT = REPO_ROOT / "docs" / "CONFORMANCE_CFTT_sqlite_recovery_20261030.md"

#: Transcribed from `header/SQLiteDocumentation.rtf`: page size, encoding and the
#: journal mode each variation was created with. NIST states the mode as a
#: PRAGMA; the header can only say `wal` or `rollback`, because DELETE, PERSIST,
#: TRUNCATE and OFF all record format version 1.
HEADER_VARIATIONS: dict[str, dict[str, object]] = {
    "sft-01_utf8_wal": {
        "page_size": 4096,
        "encoding": "UTF-8",
        "header_journal_mode": "wal",
        "versions": (2, 2),
    },
    "sft-01_utf16be_persist": {
        "page_size": 1024,
        "encoding": "UTF-16be",
        "header_journal_mode": "rollback",
        "versions": (1, 1),
    },
    "sft-01_utf16le_off": {
        "page_size": 8192,
        "encoding": "UTF-16le",
        "header_journal_mode": "rollback",
        "versions": (1, 1),
    },
}

#: The recovery variations, as the folders name them.
RECOVERY_VARIATIONS = ("sft-03-WAL", "SFT-03_PERSIST")

#: Chinook's `invoice_items` holds 2240 rows; NIST deletes 100 of them, and
#: modifies `Quantity` on another 100.
INVOICE_ITEMS_AFTER_DELETION = 2140

#: Transcribed from `recovery/SQLiteDocumentation.rtf`, `SFT-03-PERSIST`.
#: The WAL section of the same document lists these ids too, except that it
#: writes 2144 twice and never 2145 — the one documented id of the 100 that
#: would drop out. This set is the one that matches the file: the rows absent
#: from the main database are exactly these.
_DOCUMENTED_DELETION = (
    "253;1285;1154;1413;515;1794;1947;367;1693;274;855;1510;1451;1092;545;"
    "2188;1783;1590;131;1396;2144;1781;1098;201;263;981;2003;1727;922;347;"
    "2227;1274;365;329;521;772;2145;1374;1457;1253;366;1538;1390;615;1219;"
    "1653;1256;340;1982;1356;1943;1708;1532;1468;817;833;959;167;97;1902;"
    "1097;697;830;1927;381;136;2136;2239;2084;1585;1883;43;738;1410;525;"
    "1810;1591;598;2025;631;357;828;172;1864;1732;717;197;1131;1710;2115;"
    "1283;1225;963;1609;1076;1099;1201;1717;1546;961"
)
DELETED_INVOICE_LINE_IDS = frozenset(map(int, _DOCUMENTED_DELETION.split(";")))


def _dataset_path(folder: str, name: str) -> pathlib.Path:
    directory = DATASET_ROOT / folder
    path = directory / name
    if not path.is_file():
        pytest.skip(
            f"NIST {folder} data set file {name!r} not present at {directory}; "
            "set DFS_CFREDS_SQLITE (report §5.1)"
        )
    return path


@pytest.mark.parametrize("platform", ["android", "ios"])
@pytest.mark.parametrize("stem", sorted(HEADER_VARIATIONS))
def test_sft01_the_nist_header_dataset_matches_its_documentation(stem: str, platform: str) -> None:
    """SFT-01 on NIST's own files: page size, encoding, journal version, rows.

    The expectation table is transcribed from NIST's documentation, and the page
    count is checked against the file's size rather than against a number in the
    worksheet — the worksheet says "Number of Pages 100" for all three actions
    while the files hold 15, 6 and 6 pages at their differing page sizes, so the
    header is the only self-consistent source for that field.
    """
    path = _dataset_path("header", f"{stem}_{platform}.sqlite")
    expected = HEADER_VARIATIONS[stem]
    page_size = expected["page_size"]
    assert isinstance(page_size, int), "the expectation table carries an int"

    analysis = analyze_sqlite(path, count_rows=True)
    pragma = analysis.pragma

    assert pragma["page_size"] == str(page_size)
    assert pragma["encoding"] == expected["encoding"]
    assert pragma["header_journal_mode"] == expected["header_journal_mode"]
    assert (pragma["write_version"], pragma["read_version"]) == expected["versions"]
    assert int(pragma["page_count"]) * page_size == path.stat().st_size
    assert {table.name: table.row_count for table in analysis.tables} == {
        "Albums": 100,
        "Weekly_Ratings": 100,
    }


@pytest.mark.parametrize("platform", ["android", "ios"])
@pytest.mark.parametrize("variation", RECOVERY_VARIATIONS)
def test_sft03_nists_deleted_rows_are_not_recovered(variation: str, platform: str) -> None:
    """SFT-03 on NIST's own files: the deleted rows are numeric, and they are lost.

    NIST deletes 100 `invoice_items` rows and sets `Quantity = 200` on 100 more.
    Every column in that table is an integer or a real, so there is no printable
    run for a content scan to recover: the `-wal` frames and the `-journal` are
    listed and scanned, and produce nothing, and the payload is the live text of
    the other tables. A page/cell parser recovers all 100 of them
    (`test_sft03_nists_deleted_rows_are_still_in_the_evidence`); this engine is
    not one (gaps G-3 and G-4).

    The test therefore pins the limitation: if a fragment ever comes from the
    sidecar, SFT-03's verdict on NIST data has changed and the report must say so.
    """
    path = _dataset_path("recovery", f"{variation}_{platform}.sqlite")

    payload = recover_deleted_records(path, max_fragments=200_000)
    summary = payload["summary"]
    analysis = analyze_sqlite(path, count_rows=True)
    invoice_items = next(table for table in analysis.tables if table.name == "invoice_items")

    assert invoice_items.row_count == INVOICE_ITEMS_AFTER_DELETION
    assert not any(
        (column.declared_type or "").upper() == "TEXT" for column in invoice_items.columns
    ), "the deleted table has a text column; the claim below no longer follows"
    sidecar_kinds = {str(source["source_kind"]) for source in payload["sources"]}
    assert sidecar_kinds & {"wal-frame", "rollback-journal"}, "the sidecar was not scanned"
    assert summary["source_counts"] == {"main-db": summary["fragment_count"]}, (
        "a fragment came from the sidecar; update the report's SFT-03 verdict on NIST data"
    )
    assert summary["fragment_cap_reached"] is False


@pytest.mark.parametrize("platform", ["android", "ios"])
@pytest.mark.parametrize("variation", RECOVERY_VARIATIONS)
def test_sft03_nists_deleted_rows_are_still_in_the_evidence(variation: str, platform: str) -> None:
    """The complement of the test above: the 100 rows are there, as cells.

    Nothing is wrong with NIST's data. Decoding `invoice_items` from the page
    images says where the deleted rows went, and the answer differs by journal
    mode:

    * `SFT-03_PERSIST` — the database file is post-delete (2140 live rows) and
      the `-journal` holds full page images taken before the commit, so all
      2240 rows are in the journal and the 100 deleted ones among them.
    * `sft-03-WAL` — the delete lives only in the `-wal`, and a `-wal` is not
      part of the database image a reader scans, so the file still holds all
      2240 rows including the 100 "deleted" ones.

    Either way the rows never left the evidence. What SFT-03 measures is the
    reader: a content scan sees no printable run in integer columns, so it
    reports none of them. That is G-3 and G-4, not a data set limitation, and
    it is why this test and the one above must both pass.
    """
    path = _dataset_path("recovery", f"{variation}_{platform}.sqlite")
    found = rows_present(path, DELETED_INVOICE_LINE_IDS)

    assert set(found) == {"main-db", "journal"}
    if "WAL" in variation:
        assert found["main-db"] == DELETED_INVOICE_LINE_IDS, (
            "a deleted row is missing from the WAL variation's database file"
        )
        assert found["journal"] == set(), "a WAL variation grew a rollback journal"
    else:
        assert found["journal"] == DELETED_INVOICE_LINE_IDS, (
            "the journal's pre-image pages do not carry every deleted row"
        )
        assert found["main-db"] == set(), "a deleted row is still a live cell"
    assert len(found["main-db"] | found["journal"]) == len(DELETED_INVOICE_LINE_IDS)


@pytest.mark.parametrize("platform", ["android", "ios"])
def test_sft05_the_nist_blob_dataset_reports_every_declared_type(platform: str) -> None:
    """SFT-05 on NIST's own files: primary key, INT, FLOAT, TEXT, BLOB, BOOLEAN.

    NIST's documentation for this data set lists exactly these columns and 100
    rows. The BLOB column carries graphic files; the analyzer renders every BLOB
    as hex, truncated to 24 bytes, so the first sample is checked for the JPEG
    magic rather than for a whole image.
    """
    path = _dataset_path("blob", f"SFT-05_{platform}.sqlite")

    analysis = analyze_sqlite(path, count_rows=True)
    table = analysis.tables[0]
    columns = {column.name: column for column in table.columns}

    assert table.name == "new_students"
    assert table.row_count == 100
    assert {name: column.declared_type for name, column in columns.items()} == {
        "id": "INT",
        "name": "TEXT",
        "photo": "BLOB",
        "gpa": "FLOAT",
        "has_covid_vaccine": "BOOLEAN",
        "year_graduated": "INT",
    }
    assert columns["id"].primary_key is True
    assert sum(1 for column in columns.values() if column.primary_key) == 1
    sample = table.sample_rows[0]
    assert str(sample["photo"]).startswith("ffd8ff"), "the first sample BLOB is not a JPEG"
    assert sample["has_covid_vaccine"] in (0, 1), "a BOOLEAN column holds a 0/1 integer"


def test_the_report_records_the_nist_dataset_run() -> None:
    """The written report must name this run, or the two artifacts disagree."""
    text = REPORT.read_text(encoding="utf-8")
    assert "cfreds" in text.lower()
    assert "SQLiteDocumentation.rtf" in text
    assert "DFS_CFREDS_SQLITE" in text
    # The section's headline verdicts, so a run that changes them fails here.
    assert "SFT-01 — as expected" in text
    assert "SFT-03 — not as expected" in text
    assert "SFT-05 — as expected" in text
