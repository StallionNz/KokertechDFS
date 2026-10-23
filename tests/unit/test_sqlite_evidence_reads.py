"""Every evidence database is opened read-only.

The rule is written once, in ``dfs/core/sqlite_io.py``: a read-write open lets
SQLite checkpoint a WAL or roll back a hot journal, after which the file no longer
hashes to what the case recorded and the custody verdict reports tampering on
evidence nobody touched. Two behavioural tests pin the outcome on a WAL copy
(`test_forensics_sqlite_analyzer.py`, `test_extraction_browser.py`); this one
keeps the rest of the tree on the same rule, including a parser written later.

Tool-owned databases are the exception, and only these: the IOC cache and the
case store are written by design.
"""

from __future__ import annotations

import pathlib

# covers: dfs.core.sqlite_io

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_EVIDENCE_PACKAGES = ("dfs/modules/extraction", "dfs/modules/forensics", "dfs/modules/credentials")
_TOOL_OWNED = {"dfs/modules/intelligence/ioc_db.py", "dfs/core/_case_store.py"}


def _source_files() -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for package in _EVIDENCE_PACKAGES:
        files.extend(sorted((_ROOT / package).rglob("*.py")))
    return files


def test_every_reader_in_the_evidence_packages_opens_read_only() -> None:
    """A ``sqlite3.connect`` on evidence must go through ``read_only_uri``."""
    offenders: list[str] = []
    checked = 0
    for path in _source_files():
        relative = path.relative_to(_ROOT).as_posix()
        if relative in _TOOL_OWNED:
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            if "sqlite3.connect(" not in line:
                continue
            checked += 1
            # A formatted call may wrap onto the next lines; read a small window
            # rather than demand the argument sit on the same line.
            window = " ".join(lines[index : index + 3])
            if "read_only_uri(" not in window:
                offenders.append(f"{relative}:{index + 1}: {line.strip()}")

    assert checked, "no sqlite3.connect call sites found — the scan is broken"
    assert offenders == []
