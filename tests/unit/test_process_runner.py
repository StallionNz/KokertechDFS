import sys

import pytest

from dfs.core.process_runner import run_process


def test_run_process_executes_argument_vector() -> None:
    result = run_process([sys.executable, "-c", "print('ok')"], timeout_s=5)

    assert result.return_code == 0
    assert result.stdout.strip() == "ok"
    assert result.truncated is False
    assert result.timed_out is False


def test_run_process_bounds_stdout() -> None:
    result = run_process(
        [sys.executable, "-c", "print('x' * 20)"],
        timeout_s=5,
        max_output_chars=5,
    )

    assert result.stdout == "xxxxx"
    assert result.truncated is True


def test_run_process_flags_clipping_that_fits_the_byte_cap() -> None:
    """Exactly ``4 * max_output_chars`` bytes of ASCII still overflows the character cap."""
    result = run_process(
        [sys.executable, "-c", "import sys; sys.stdout.write('z' * 20)"],
        timeout_s=5,
        max_output_chars=5,
    )

    assert result.stdout == "zzzzz"
    assert result.truncated is True


def test_run_process_drains_output_larger_than_a_pipe() -> None:
    """A child printing far more than a pipe buffer must still finish.

    Output is spooled to a temp file, so the child is never blocked on a full
    pipe and the parent never holds the whole stream in memory.
    """
    result = run_process(
        [sys.executable, "-c", "print('y' * (1024 * 1024))"],
        timeout_s=10,
        max_output_chars=10,
    )

    assert result.stdout == "y" * 10
    assert result.truncated is True


def test_run_process_rejects_invalid_arguments() -> None:
    with pytest.raises(ValueError, match="timeout_s"):
        run_process([sys.executable], timeout_s=0)
    with pytest.raises(ValueError, match="args"):
        run_process([], timeout_s=1)


def test_run_process_returns_a_result_on_timeout() -> None:
    """A timeout is an outcome, not an exception to escape every caller."""
    result = run_process(
        [sys.executable, "-c", "import time; time.sleep(5)"],
        timeout_s=0.05,
    )

    assert result.return_code == -1
    assert result.timed_out is True
    assert "timed out" in result.stderr


def test_run_process_reports_exit_code_and_streams() -> None:
    result = run_process(
        [
            sys.executable,
            "-c",
            "import sys; sys.stdout.write('out'); sys.stderr.write('err'); sys.exit(3)",
        ],
        timeout_s=10,
    )

    assert result.return_code == 3
    assert result.stdout == "out"
    assert result.stderr == "err"
