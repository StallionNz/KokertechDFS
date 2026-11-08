"""One stray ``.tsv`` must not decide what the rest of a dump is worth reading.

``parse_directory_as_aleapp`` read the ALEAPP import *or* the registered parsers:
``rows = imported.get("artifacts") or iter_registered_artifacts(...)``. Any single
``.tsv`` anywhere makes ``looks_like_aleapp_output`` true, and the TSV import
returns one row for that file, so the registry never ran. A dump holding
``sms.json``, ``contacts.json`` and one unrelated ``.tsv`` therefore lost both
Android families from ``artifacts`` and from ``failed_files``.

``parse_app_data_artifacts`` short-circuited on the same guess, so the dump's
unregistered JSON, XML and protobufs vanished with it.

Covers: dfs.modules.forensics.artifacts, dfs.modules.forensics._artifact_registry
"""

from __future__ import annotations

import json
import pathlib
import sqlite3

import pytest

from dfs.modules.forensics.artifacts import (
    parse_directory_as_aleapp,
    parse_forensics_directory,
)


def _dump(tmp_path: pathlib.Path) -> pathlib.Path:
    """An Android dump with two readable families and one unrelated table."""
    (tmp_path / "sms.json").write_text(
        json.dumps([{"body": "hello", "address": "+15550100", "date": 1710000000000}]),
        encoding="utf-8",
    )
    (tmp_path / "contacts.json").write_text(
        json.dumps([{"name": "Alice", "number": "+15550100"}]), encoding="utf-8"
    )
    (tmp_path / "export.tsv").write_text("alpha\tbeta\n1\t2\n", encoding="utf-8")
    return tmp_path


def _lava_dump(tmp_path: pathlib.Path) -> pathlib.Path:
    """A genuine ALEAPP export that also carries one unregistered preference file."""
    (tmp_path / "_lava_data.json").write_text(json.dumps({"artifacts": {}}), encoding="utf-8")
    connection = sqlite3.connect(tmp_path / "_lava_artifacts.db")
    connection.execute("CREATE TABLE placeholder (value TEXT)")
    connection.commit()
    connection.close()
    (tmp_path / "prefs.xml").write_text(
        "<map><string name='theme'>dark</string></map>", encoding="utf-8"
    )
    return tmp_path


def test_a_stray_tsv_does_not_hide_a_registered_aleapp_family(
    tmp_path: pathlib.Path,
) -> None:
    artifacts = parse_directory_as_aleapp(_dump(tmp_path))

    families = {artifact.artifact_family for artifact in artifacts}
    assert {"sms", "contacts"} <= families
    assert any(artifact.parser_id == "aleapp:tsv:export" for artifact in artifacts)


def test_the_summary_names_both_channels(tmp_path: pathlib.Path) -> None:
    summary = parse_forensics_directory(_dump(tmp_path)).summary

    assert summary["registry_artifact_count"] == 2
    assert summary["aleapp_imported_count"] == 1
    assert summary["artifact_count"] == 3


def test_a_broken_registered_file_is_named_beside_a_stray_tsv(
    tmp_path: pathlib.Path,
) -> None:
    (tmp_path / "sms.json").write_text('[{"body":', encoding="utf-8")
    (tmp_path / "contacts.json").write_text('[{"name": "Alice"}]', encoding="utf-8")
    (tmp_path / "export.tsv").write_text("alpha\tbeta\n1\t2\n", encoding="utf-8")

    report = parse_forensics_directory(tmp_path)

    assert [pathlib.Path(item["path"]).name for item in report.summary["failed_files"]] == [
        "sms.json"
    ]
    assert report.summary["failed_files"][0]["error"]


def test_a_lava_dump_still_yields_its_app_data(tmp_path: pathlib.Path) -> None:
    report = parse_forensics_directory(_lava_dump(tmp_path))

    sources = {pathlib.Path(item.source_file).name for item in report.app_data}
    assert "prefs.xml" in sources
    # ALEAPP's own metadata describes the export; it is not app data to preview.
    assert "_lava_data.json" not in sources


@pytest.mark.parametrize("name", ["_lava_data.json", "lava_data.json"])
def test_the_lava_metadata_is_skipped_whatever_its_name(tmp_path: pathlib.Path, name: str) -> None:
    (tmp_path / "export.tsv").write_text("alpha\tbeta\n1\t2\n", encoding="utf-8")
    (tmp_path / name).write_text(json.dumps({"artifacts": {}}), encoding="utf-8")

    report = parse_forensics_directory(tmp_path)

    assert report.app_data == []
