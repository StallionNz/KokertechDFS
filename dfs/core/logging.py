from __future__ import annotations

import contextlib
import json
import logging
import os
import pathlib
import sys
import threading
import uuid
from typing import Any, TextIO, cast

import structlog

from dfs.core.config import DfsConfig

_null_sink: TextIO | None = None
_sink_lock = threading.Lock()

# Set once configure_logging() has run; get_logger() applies a safe default
# configuration when it is still clear so that *any* entry point (GUI,
# Rust TUI host, library consumer) gets a factory that never binds a
# ``None`` stream — structlog's default ``PrintLoggerFactory`` binds
# ``sys.stdout`` raw, which is ``None`` in windowed frozen builds.
_configured = threading.Event()

#: Where engine log records are appended as JSON lines in addition to the
#: console renderer.  A windowed frozen build (PyInstaller ``console=False``)
#: has no stderr an operator can read, so an acquisition that fails at the ADB
#: or policy layer leaves no trace unless the log is also anchored to a file.
_log_file: pathlib.Path | None = None
_log_file_lock = threading.Lock()


def set_log_file(path: pathlib.Path | None) -> None:
    """Anchor engine logs to *path* as JSON lines, or clear the anchor.

    Called when the GUI activates or clears a case: the record then lives in
    ``<case>/logs/engine.jsonl`` beside the job and runtime JSONL files.
    """
    global _log_file
    _log_file = pathlib.Path(path) if path is not None else None


def _file_processor(logger: Any, method_name: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    """Append the event to the anchored log file, never raising into the caller."""
    path = _log_file
    if path is None:
        return event_dict
    record = dict(event_dict)
    record.setdefault("level", method_name)
    try:
        line = json.dumps(record, default=str, sort_keys=True)
    except (TypeError, ValueError):
        line = json.dumps({"event": str(record.get("event")), "level": method_name})
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with _log_file_lock, path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(line + "\n")
    except OSError:
        # A logging sink must never break the operation it is describing.
        pass
    return event_dict


def _safe_stderr() -> TextIO:
    """Return a writable stderr, or a shared null sink when stderr is gone.

    Windowed frozen builds (PyInstaller ``console=False``) run with
    ``sys.stderr is None``.  structlog's ``PrintLogger`` keys its per-stream
    write locks in a ``WeakKeyDictionary``, and ``None`` cannot be weakly
    referenced, so every log call would raise ``TypeError: cannot create
    weak reference to 'NoneType' object`` — surfacing in the GUI as
    "Unable to query ADB: cannot create weak reference to 'NoneType'
    object" whenever a background poller logged anything.  A devnull sink
    keeps logging (and its callers) alive; messages are simply discarded.
    """
    global _null_sink
    stream = sys.stderr
    if stream is not None:
        return stream
    with _sink_lock:
        if _null_sink is None:
            _null_sink = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
        return _null_sink


class StderrPrintLoggerFactory:
    def __call__(self, *_args: Any) -> Any:
        return structlog.PrintLogger(file=_safe_stderr())


# Thread-local storage for trace context
_trace_context = threading.local()


def get_trace_id() -> str | None:
    """Get the current trace_id from thread-local storage."""
    return getattr(_trace_context, "trace_id", None)


def set_trace_id(trace_id: str) -> None:
    """Set the trace_id in thread-local storage."""
    _trace_context.trace_id = trace_id


def clear_trace_id() -> None:
    """Clear the trace_id from thread-local storage."""
    _trace_context.trace_id = None


@contextlib.contextmanager
def trace_context(name: str | None = None) -> Any:
    """Context manager for trace context with automatic trace_id generation.

    Args:
        name: Optional name for the trace span.

    Yields:
        The trace_id for this context.
    """
    trace_id = str(uuid.uuid4())
    set_trace_id(trace_id)
    try:
        yield trace_id
    finally:
        clear_trace_id()


def add_trace_id_processor(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Structlog processor to add trace_id to all log messages."""
    trace_id = get_trace_id()
    if trace_id:
        event_dict["trace_id"] = trace_id
    return event_dict


def configure_logging(cfg: DfsConfig) -> None:
    _configured.set()
    level = getattr(logging, cfg.log_level.upper(), logging.INFO)
    logging.basicConfig(level=level, format="%(message)s", stream=_safe_stderr())

    shared_processors: list[Any] = [
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        add_trace_id_processor,
        _file_processor,
    ]

    if cfg.log_format.lower() == "json":
        # format_exc_info serialises tracebacks to strings for JSON output;
        # ConsoleRenderer handles exception rendering natively so adding
        # format_exc_info with it causes a UserWarning.
        shared_processors.append(structlog.processors.format_exc_info)
        renderer: structlog.typing.Processor = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer()

    structlog.configure(
        processors=[*shared_processors, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=StderrPrintLoggerFactory(),
        cache_logger_on_first_use=False,
    )


def get_logger() -> structlog.BoundLogger:
    if not _configured.is_set():
        # Safe default for entry points that log before (or without) calling
        # configure_logging — notably the desktop GUI's device poller.
        configure_logging(DfsConfig())
    return cast(structlog.BoundLogger, structlog.get_logger("dfs"))
