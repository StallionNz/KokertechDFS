"""The one definition of "this file's SHA-256".

There used to be four of these, with two signatures: ``dfs/core/custody.py`` and
``dfs/core/_case_common.py`` returned ``(digest, size)`` while
``dfs/modules/reporting/chain_of_custody.py`` and ``dfs/modules/runtime/booster.py``
returned a bare string. The first of them also returned the literal
``"unreadable"`` as a digest when the file could not be read, which string-compares
equal for any two unreadable files (SCAN_REPORT_Dfs_20261020.md, F-3).

Keeping one helper here is not tidiness for its own sake: the case integrity
verdict is built from whatever this function reports, so four answers to "what
is this file's hash" meant four answers to whether the evidence had changed.
"""

from __future__ import annotations

import hashlib
import pathlib

#: Read size. 1 MiB keeps the syscall count low on multi-GB evidence while
#: bounding memory per open file, which is what every former copy already did.
_CHUNK_BYTES = 1 << 20


def sha256_file(path: pathlib.Path) -> tuple[str, int]:
    """Return ``(hex_digest, size_bytes)`` for *path*.

    Raises :class:`OSError` when the file cannot be read. An unreadable file has
    no digest: a placeholder string would compare equal to every other
    unreadable file, and the caller that stores it in an audit record would be
    publishing a hash that verifies against anything.

    The size is counted from the bytes actually read rather than taken from
    ``stat()``, so it describes the content that was hashed even if the file
    changes underneath the read.
    """
    digest = hashlib.sha256()
    total = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(_CHUNK_BYTES), b""):
            digest.update(chunk)
            total += len(chunk)
    return digest.hexdigest(), total
