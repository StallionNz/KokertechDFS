"""Shared bounded subprocess execution primitives."""

from __future__ import annotations

import dataclasses
import subprocess
from collections.abc import Sequence

from dfs.core.console import NO_CONSOLE_FLAG


@dataclasses.dataclass(frozen=True)
class ProcessResult:
    """Completed process outcome with bounded captured output."""

    args: tuple[str, ...]
    return_code: int
    stdout: str
    stderr: str
    truncated: bool = False


def run_process(
    args: Sequence[str],
    *,
    timeout_s: float,
    max_output_chars: int = 1_000_000,
) -> ProcessResult:
    """Run an argument-vector command with bounded output capture.

    The command is never executed through a shell. Output is truncated only
    after the child has exited, preserving the existing timeout semantics while
    preventing oversized results from being retained by callers.
    """
    if timeout_s <= 0:
        raise ValueError("timeout_s must be positive")
    if max_output_chars <= 0:
        raise ValueError("max_output_chars must be positive")

    argv = tuple(str(arg) for arg in args)
    if not argv:
        raise ValueError("args must not be empty")

    completed = subprocess.run(  # nosec B603 - argv and shell=False are intentional
        list(argv),
        capture_output=True,
        text=True,
        timeout=timeout_s,
        check=False,
        creationflags=NO_CONSOLE_FLAG,
    )
    stdout = getattr(completed, "stdout", "") or ""
    stderr = getattr(completed, "stderr", "") or ""
    truncated = len(stdout) > max_output_chars or len(stderr) > max_output_chars
    return ProcessResult(
        args=argv,
        return_code=completed.returncode,
        stdout=stdout[:max_output_chars],
        stderr=stderr[:max_output_chars],
        truncated=truncated,
    )
