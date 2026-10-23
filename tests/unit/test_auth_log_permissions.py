"""The authorization log is private by default, not by umask.

A record carries the action id, the redacted device serial and the operator
name. On POSIX ``open()`` created the file 0644 under the default umask and
``mkdir`` left the directory at 0755, while the neighbouring case stores are
0700 — the security audit carried this as needs-validation, and the safe
direction is unambiguous.

Mode bits are only meaningful on POSIX, so those assertions are skipped on
Windows; the append itself is exercised everywhere.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from kokertechdfs.auth_log import append_auth_record, read_auth_records


def test_append_returns_the_path_and_keeps_the_chain_verifiable(tmp_path: Path) -> None:
    log = tmp_path / "logs" / "auth.jsonl"

    returned = append_auth_record("exploit.test", result={"ok": True}, log_path=log)
    append_auth_record("exploit.test", result={"ok": True}, log_path=log)

    assert returned == log
    outcome = read_auth_records(log_path=log)
    assert outcome.status == "ok"
    assert len(outcome.records) == 2


@pytest.mark.skipif(os.name == "nt", reason="POSIX mode bits")
def test_a_new_log_and_its_directory_are_private(tmp_path: Path) -> None:
    log = tmp_path / "case" / "logs" / "auth.jsonl"

    append_auth_record("exploit.test", result={"ok": True}, log_path=log)

    assert stat.S_IMODE(log.stat().st_mode) == 0o600
    assert stat.S_IMODE(log.parent.stat().st_mode) == 0o700


@pytest.mark.skipif(os.name == "nt", reason="POSIX mode bits")
def test_an_existing_log_keeps_the_mode_it_was_given(tmp_path: Path) -> None:
    log = tmp_path / "auth.jsonl"
    log.write_text("", encoding="utf-8")
    os.chmod(log, 0o640)

    append_auth_record("exploit.test", result={"ok": True}, log_path=log)

    assert stat.S_IMODE(log.stat().st_mode) == 0o640
