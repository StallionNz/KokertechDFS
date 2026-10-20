import subprocess
from unittest.mock import patch

import pytest

from dfs.core.process_runner import run_process


def test_run_process_executes_argument_vector() -> None:
    result = run_process(["python", "-c", "print('ok')"], timeout_s=5)

    assert result.return_code == 0
    assert result.stdout.strip() == "ok"
    assert result.truncated is False


def test_run_process_bounds_stdout() -> None:
    result = run_process(
        ["python", "-c", "print('x' * 20)"],
        timeout_s=5,
        max_output_chars=5,
    )

    assert result.stdout == "xxxxx"
    assert result.truncated is True


def test_run_process_rejects_invalid_arguments() -> None:
    with pytest.raises(ValueError, match="timeout_s"):
        run_process(["python"], timeout_s=0)
    with pytest.raises(ValueError, match="args"):
        run_process([], timeout_s=1)


def test_run_process_preserves_timeout_error() -> None:
    with pytest.raises(subprocess.TimeoutExpired):
        run_process(["python", "-c", "import time; time.sleep(2)"], timeout_s=0.01)


def test_run_process_passes_bounded_result_fields() -> None:
    completed = subprocess.CompletedProcess(args=["tool"], returncode=3, stdout="out", stderr="err")
    with patch("dfs.core.process_runner.subprocess.run", return_value=completed) as run:
        result = run_process(["tool"], timeout_s=1)

    run.assert_called_once()
    assert result.return_code == 3
    assert result.stdout == "out"
    assert result.stderr == "err"
