"""Opening evidence databases, and naming their objects safely.

Two rules live here because four parsers need both and a local copy of either
drifts:

* **Read-only.** An evidence copy opened read-write can be rewritten by SQLite
  itself (journal recovery, a stray ``-wal``), after which it no longer hashes to
  what was logged for it. A database that will not open read-only is an
  acquisition failure, not a reason to open it for writing.
* **Quoted identifiers.** Table and column names in a device database are
  attacker-supplied. Interpolating one between double quotes lets it break out.
"""

from __future__ import annotations

import pathlib


def read_only_uri(path: pathlib.Path) -> str:
    """Return a ``mode=ro`` SQLite URI for *path*.

    ``Path.as_uri()`` percent-encodes ``?``, ``#`` and spaces, so a case path
    containing one cannot turn into URI parameters — which a hand-built
    ``f"file:{...}?mode=ro"`` allows.

    ``immutable=1`` is deliberately *not* added: it tells SQLite to ignore a
    ``-wal`` beside the file, and a WAL holds committed data, not stale data.
    Ignoring it would report fewer rows than the evidence contains.
    """
    return f"{path.resolve().as_uri()}?mode=ro"


def quote_identifier(name: str) -> str:
    """Return *name* as a SQLite identifier, safe to interpolate into SQL.

    Doubles any embedded double quote (the SQLite escape) and rejects a NUL
    byte, which SQLite cannot represent in an identifier at all.
    """
    if "\x00" in name:
        raise ValueError("SQLite identifier contains NUL byte")
    return '"' + name.replace('"', '""') + '"'
