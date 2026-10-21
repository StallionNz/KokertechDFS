"""Shared bounded subprocess execution primitives."""

from __future__ import annotations

import dataclasses
import subprocess
import tempfile
from collections.abc import Sequence
from typing import IO

from dfs.core.console import NO_CONSOLE_FLAG

#: UTF-8 characters take at most four bytes; reading that many per character
#: makes the character cap reachable before the byte cap is applied.
_MAX_BYTES_PER_CHAR = 4


@dataclasses.dataclass(frozen=True)
class ProcessResult:
    """Completed process outcome with bounded captured output."""

    args: tuple[str, ...]
    return_code: int
    stdout: str
    stderr: str
    truncated: bool = False
    timed_out: bool = False


def _read_capped(handle: IO[bytes], cap_bytes: int) -> tuple[bytes, bool]:
    """Return at most *cap_bytes* from a rewound binary file, plus an overflow flag.

    One extra byte is read *beyond* the cap so a stream that is longer than the
    cap is detectable without keeping the excess.
    """
    data = handle.read(cap_bytes + 1)
    return data[:cap_bytes], len(data) > cap_bytes


def run_process(
    args: Sequence[str],
    *,
    timeout_s: float,
    max_output_chars: int = 1_000_000,
) -> ProcessResult:
    """Run an argument-vector command with bounded output capture.

    The command is never executed through a shell. Output goes to a temporary
    file rather than a pipe, so a tool that prints gigabytes costs disk, not
    memory, and cannot deadlock on a full pipe; only the first
    ``max_output_chars`` characters are read back.

    A timeout is an outcome, not an exception: callers that report a status
    (signing, verification, decompilation) get ``timed_out=True`` and a
    ``timed out`` message instead of having to wrap every call. Branch on
    :attr:`ProcessResult.timed_out`, never on the message text: ``-1`` is also a
    real return code (a signal), so it cannot distinguish the two.
    """
    if timeout_s <= 0:
        raise ValueError("timeout_s must be positive")
    if max_output_chars <= 0:
        raise ValueError("max_output_chars must be positive")

    argv = tuple(str(arg) for arg in args)
    if not argv:
        raise ValueError("args must not be empty")

    cap_bytes = max_output_chars * _MAX_BYTES_PER_CHAR
    with (
        tempfile.TemporaryFile() as stdout_file,
        tempfile.TemporaryFile() as stderr_file,
    ):
        proc = subprocess.Popen(  # nosec B603 - argv and no shell are intentional
            list(argv),
            stdout=stdout_file,
            stderr=stderr_file,
            creationflags=NO_CONSOLE_FLAG,
        )
        timed_out = False
        try:
            return_code = proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            return_code = -1
            timed_out = True
        stdout_file.seek(0)
        stderr_file.seek(0)
        stdout_bytes, stdout_truncated = _read_capped(stdout_file, cap_bytes)
        stderr_bytes, stderr_truncated = _read_capped(stderr_file, cap_bytes)

    stdout_decoded = stdout_bytes.decode("utf-8", errors="replace")
    stderr_decoded = stderr_bytes.decode("utf-8", errors="replace")
    stdout = stdout_decoded[:max_output_chars]
    stderr = stderr_decoded[:max_output_chars]
    clipped = len(stdout_decoded) > max_output_chars or len(stderr_decoded) > max_output_chars
    if timed_out:
        stderr = f"{stderr}\n" if stderr else ""
        stderr += f"timed out after {timeout_s}s"
    return ProcessResult(
        args=argv,
        return_code=return_code,
        stdout=stdout,
        stderr=stderr,
        truncated=clipped or stdout_truncated or stderr_truncated,
        timed_out=timed_out,
    )
