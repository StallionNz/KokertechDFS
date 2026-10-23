"""An append reads the end of the auth log, not all of it.

``_last_entry_hash`` used to stream the whole file and parse every line to find
the last link. Measured on one file: 11.9 ms per append at 100 records and
16.0 ms at 800, on the GUI thread, so the audit-trail write got slower exactly as
the case got more valuable.

These tests are structural rather than timed: they count how many records one
append parses, which is the property that keeps the cost flat, and they prove
the tail read still finds the link when the final record is larger than one
window, when blank lines follow it, and when the file ends in a corrupt line.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kokertechdfs import auth_log
from kokertechdfs.auth_log import append_auth_record, read_auth_records


def _fill(path: Path, count: int) -> None:
    for index in range(count):
        append_auth_record(f"action.{index}", log_path=path, operator="examiner")


def test_an_append_parses_only_the_tail_of_a_long_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "auth.jsonl"
    _fill(path, 300)

    parsed: list[object] = []
    real_loads = auth_log.json.loads

    def counting_loads(payload, *args, **kwargs):
        parsed.append(payload)
        return real_loads(payload, *args, **kwargs)

    monkeypatch.setattr(auth_log.json, "loads", counting_loads)

    append_auth_record("exploit.adb_tcp.connect", log_path=path, operator="examiner")

    assert len(parsed) <= 3, f"one append parsed {len(parsed)} records"

    outcome = read_auth_records(log_path=path)
    assert outcome.status == "ok", outcome.error
    assert outcome.records[-1]["action_id"] == "exploit.adb_tcp.connect"


def test_a_final_record_larger_than_the_tail_window_is_still_found(tmp_path: Path) -> None:
    path = tmp_path / "auth.jsonl"
    append_auth_record(
        "big",
        result={"ok": True, "message": "x" * 200_000},
        log_path=path,
        operator="examiner",
    )
    append_auth_record("after", log_path=path, operator="examiner")

    outcome = read_auth_records(log_path=path)
    assert outcome.status == "ok", outcome.error
    assert outcome.records[1]["prev_hash"] == outcome.records[0]["entry_hash"]


def test_blank_lines_at_the_end_do_not_break_the_chain(tmp_path: Path) -> None:
    path = tmp_path / "auth.jsonl"
    append_auth_record("first", log_path=path, operator="examiner")
    with open(path, "a", encoding="utf-8") as handle:
        handle.write("\n\n   \n")

    append_auth_record("second", log_path=path, operator="examiner")

    outcome = read_auth_records(log_path=path)
    assert outcome.status == "ok", outcome.error
    assert outcome.records[1]["prev_hash"] == outcome.records[0]["entry_hash"]


def test_a_corrupt_trailing_line_falls_back_to_the_last_good_record(tmp_path: Path) -> None:
    path = tmp_path / "auth.jsonl"
    append_auth_record("first", log_path=path, operator="examiner")
    with open(path, "a", encoding="utf-8") as handle:
        handle.write("{not json\n")

    append_auth_record("second", log_path=path, operator="examiner")

    lines = path.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    last = json.loads(lines[-1])
    assert last["prev_hash"] == first["entry_hash"]
    # The corrupt line is still there and still reported by a full read: the
    # append must not rewrite or repair the trail.
    outcome = read_auth_records(log_path=path)
    assert outcome.status == "failed"
