"""Opening evidence databases, and naming their objects safely.

Two rules live here because every evidence reader needs both and a local copy of
either drifts:

* **Read-only, and nothing written beside it.** An evidence copy opened
  read-write can be rewritten by SQLite itself (journal recovery, a stray
  ``-wal``), after which it no longer hashes to what was logged for it. A
  database that will not open read-only is an acquisition failure, not a reason
  to open it for writing. ``mode=ro`` alone is not enough: SQLite creates ``-wal``
  and ``-shm`` beside a WAL-mode database as it opens it, so the evidence
  directory gains files the case never recorded. ``open_evidence_db`` reads a
  private copy whenever a log has to be consulted.
* **Quoted identifiers.** Table and column names in a device database are
  attacker-supplied. Interpolating one between double quotes lets it break out.
"""

from __future__ import annotations

import pathlib
import shutil
import sqlite3
import tempfile

_SQLITE_HEADER = b"SQLite format 3\x00"
_SIDECARS = ("-wal", "-shm", "-journal")


def read_only_uri(path: pathlib.Path) -> str:
    """Return a ``mode=ro`` SQLite URI for *path*.

    ``Path.as_uri()`` percent-encodes ``?``, ``#`` and spaces, so a case path
    containing one cannot turn into URI parameters — which a hand-built
    ``f"file:{...}?mode=ro"`` allows.

    ``immutable=1`` is deliberately *not* added: it tells SQLite to ignore a
    ``-wal`` beside the file, and a WAL holds committed data, not stale data.
    Ignoring it would report fewer rows than the evidence contains.

    Evidence readers should call :func:`open_evidence_db` instead: this URI keeps
    the bytes safe, but SQLite still writes its ``-wal`` and ``-shm`` beside a
    WAL-mode database as it opens it.
    """
    return f"{path.resolve().as_uri()}?mode=ro"


class _PrivateCopyConnection(sqlite3.Connection):
    """A connection that deletes the private copy it was opened from.

    Callers already close a connection in a ``finally`` block; hanging the
    cleanup off ``close`` keeps that contract and stops a temporary copy of the
    evidence outliving the read that needed it.
    """

    private_copy: pathlib.Path | None = None

    def close(self) -> None:
        try:
            super().close()
        finally:
            copy_dir = self.private_copy
            self.private_copy = None
            if copy_dir is not None:
                shutil.rmtree(copy_dir, ignore_errors=True)


def _sidecar(path: pathlib.Path, suffix: str) -> pathlib.Path:
    return pathlib.Path(str(path) + suffix)


def _is_wal_database(path: pathlib.Path) -> bool:
    """True when the file header says the write format is a write-ahead log."""
    try:
        with path.open("rb") as handle:
            header = handle.read(20)
    except OSError:
        return False
    return len(header) >= 20 and header[:16] == _SQLITE_HEADER and header[18] == 2


def open_evidence_db(path: pathlib.Path) -> sqlite3.Connection:
    """Open evidence read-only without creating a file beside it.

    SQLite writes two sidecars — ``-wal`` and ``-shm`` — beside a database whose
    header declares the WAL format, even when the connection is read-only, and it
    cannot map a log that is present without the ``-shm``. So when a log or
    journal exists the read happens on a private copy in a temporary directory,
    which the returned connection deletes when it is closed. Otherwise
    ``immutable=1`` is safe: a checkpointed log is committed data, so there is
    nothing left to ignore, and the flag keeps SQLite from creating the pair.

    The evidence file's bytes are never touched either way; a database that will
    not open this way still raises, which the caller records as an acquisition
    failure. A WAL read costs the database's size again in temporary space while
    the connection is open, which is the price of not writing the index into the
    case directory.
    """
    if any(_sidecar(path, suffix).exists() for suffix in _SIDECARS):
        copy_dir = pathlib.Path(tempfile.mkdtemp(prefix="dfs-evidence-"))
        copy = copy_dir / path.name
        try:
            shutil.copyfile(path, copy)
            # The shm is an index rebuilt from the log; copying a stale one would
            # import lock state from another process.
            for suffix in ("-wal", "-journal"):
                if _sidecar(path, suffix).exists():
                    shutil.copyfile(_sidecar(path, suffix), _sidecar(copy, suffix))
            connection = sqlite3.connect(
                read_only_uri(copy), uri=True, factory=_PrivateCopyConnection
            )
        except BaseException:
            shutil.rmtree(copy_dir, ignore_errors=True)
            raise
        connection.private_copy = copy_dir
        return connection

    uri = read_only_uri(path)
    if _is_wal_database(path):
        uri += "&immutable=1"
    return sqlite3.connect(uri, uri=True)


def quote_identifier(name: str) -> str:
    """Return *name* as a SQLite identifier, safe to interpolate into SQL.

    Doubles any embedded double quote (the SQLite escape) and rejects a NUL
    byte, which SQLite cannot represent in an identifier at all.
    """
    if "\x00" in name:
        raise ValueError("SQLite identifier contains NUL byte")
    return '"' + name.replace('"', '""') + '"'
