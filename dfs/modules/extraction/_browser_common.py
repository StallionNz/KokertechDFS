from __future__ import annotations

import pathlib
import sqlite3

from dfs.core.device import DeviceManager
from dfs.core.exceptions import DfsError
from dfs.core.logging import get_logger
from dfs.core.shell import shell_quote, su_copy_command, su_remove_command
from dfs.core.sqlite_io import quote_identifier

log = get_logger()

# Kept as a module attribute because ``browser.py`` re-exports it and the
# phase-2 test asserts its output; there is still one implementation, in
# ``dfs.core.shell``.
_sh_quote = shell_quote

_DEVICE_IO_ERRORS: tuple[type[BaseException], ...] = (
    DfsError,
    OSError,
    RuntimeError,
    ValueError,
)


def _table_columns(con: sqlite3.Connection, table: str) -> set[str]:
    """Return *table*'s column names.

    The name comes from the device's own database, so it is quoted rather than
    interpolated: a table called ``x"; DROP TABLE ...`` must be read as a name.
    """
    cur = con.execute(f"PRAGMA table_info({quote_identifier(table)})")
    return {row[1] for row in cur.fetchall()}


def _try_root_pull_file(
    devices: DeviceManager, serial: str, remote: str, local: pathlib.Path, *, timeout_s: float
) -> bool:
    try:
        devices.pull(serial, remote, local, timeout_s=timeout_s)
        return local.exists() and local.stat().st_size > 0
    except _DEVICE_IO_ERRORS:
        log.warning("browser_pull_failed", exc_info=True, serial=serial, remote=remote)

    tmp_remote = f"/sdcard/dfs-tmp-{local.name}"
    try:
        devices.shell(serial, su_copy_command(remote, tmp_remote), timeout_s=timeout_s)
        devices.pull(serial, tmp_remote, local, timeout_s=timeout_s)
    except _DEVICE_IO_ERRORS:
        log.warning("browser_root_pull_failed", exc_info=True, serial=serial, remote=remote)
        return False
    finally:
        try:
            devices.shell(serial, su_remove_command(tmp_remote), timeout_s=10.0)
        except _DEVICE_IO_ERRORS:
            log.warning(
                "browser_root_pull_cleanup_failed", exc_info=True, serial=serial, remote=tmp_remote
            )
    return local.exists() and local.stat().st_size > 0
