import json

import pytest


def test_configure_logging_json_branch() -> None:
    from dfs.core.config import DfsConfig
    from dfs.core.logging import configure_logging, get_logger

    configure_logging(DfsConfig(log_level="INFO", log_format="json"))
    log = get_logger()
    log.info("x")


def test_structlog_writes_to_stderr(capsys) -> None:
    from dfs.core.config import DfsConfig
    from dfs.core.logging import configure_logging, get_logger

    configure_logging(DfsConfig(log_level="INFO", log_format="json"))
    get_logger().info("machine_readable")
    captured = capsys.readouterr()
    assert captured.out == ""
    payload = json.loads(captured.err.strip())
    assert payload["event"] == "machine_readable"


def test_logging_survives_none_stderr(monkeypatch: pytest.MonkeyPatch) -> None:
    """Windowed frozen builds run with ``sys.stderr is None``; structlog's
    PrintLogger cannot weakly reference None, so every log call raised
    ``TypeError: cannot create weak reference to 'NoneType' object`` —
    surfacing in the GUI as a failed ADB device refresh.  The engine must
    swap in a null sink instead of crashing.
    """
    import sys

    from dfs.core.config import DfsConfig
    from dfs.core.logging import _safe_stderr, configure_logging, get_logger

    monkeypatch.setattr(sys, "stderr", None)

    sink = _safe_stderr()
    assert sink is not None and not sink.closed
    assert sink is _safe_stderr()  # shared, not reopened per call

    configure_logging(DfsConfig(log_level="INFO", log_format="json"))
    get_logger().info("no_stderr_event")  # must not raise

    # Restore real stderr. The shared null sink is a process-wide singleton:
    # never close it — later log calls in this process would hit a closed file.
    monkeypatch.setattr(sys, "stderr", sys.__stderr__)


def test_get_logger_auto_configures_safe_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    """Entry points that log before (or without) configure_logging — notably
    the desktop GUI's device poller — must still get the None-stream-safe
    factory.  structlog's default PrintLoggerFactory binds sys.stdout raw,
    which is None in windowed frozen builds, so every engine log call from
    the GUI crashed with the weakref TypeError.
    """
    import sys
    import threading

    import structlog

    from dfs.core import logging as dfs_logging
    from dfs.core.config import DfsConfig
    from dfs.core.logging import StderrPrintLoggerFactory, get_logger

    # Simulate a fresh process where configure_logging has never run.
    monkeypatch.setattr(dfs_logging, "_configured", threading.Event())
    # Fresh shared sink: an earlier test in this module may have run with
    # stderr mocked; never reuse its (possibly torn-down) sink object.
    monkeypatch.setattr(dfs_logging, "_null_sink", None)
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)

    log = get_logger()
    factory = structlog.get_config()["logger_factory"]
    assert isinstance(factory, StderrPrintLoggerFactory)
    log.info("auto_configured_event")  # must not raise

    # Restore a sane global config for subsequent tests. Do NOT close the
    # null sink — it is a process-wide shared singleton other loggers use.


def test_safe_stderr_returns_real_stderr_when_present(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    from dfs.core.logging import _safe_stderr

    sentinel = sys.stderr
    monkeypatch.setattr(sys, "stderr", sentinel)
    assert _safe_stderr() is sentinel
