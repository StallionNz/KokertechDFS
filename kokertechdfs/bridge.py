"""Bridge between the KokertechDFS GUI and the dfs engine.

This module is the **only layer** that touches the engine.  It stays
import-light at module load time — all ``dfs.*`` imports are deferred to
first use so the GUI window can appear in < 2 s while the engine warms
up in the background.

Key functions:

- :func:`load_catalog` — load the live action catalog from the engine.
Returns ``{"modules": [{"id", "label", "actions": [...]}]}``.  The
catalog is rebuilt from registered modules on every call (the engine
owns the source of truth).

- :func:`make_app_context` — create an engine ``AppContext`` (config,
logger, ADB client, device manager).  Mirrors the CLI's setup.

- :func:`make_live_callback` — create a live callback that executes
actions against the real engine.  Returns a callable
``callback(action_id, params_dict) -> result_dict``.  Reuses the
``build_tui_callback`` from the headless CLI for job tracking,
metrics, and error wrapping.

- :func:`list_devices` — normalize device handles from the engine
into plain dicts for GUI consumers.

- :data:`AppContext` — lightweight dataclass wrapping the engine's
config, logger, ADB client, and device manager.

All ``dfs.*`` imports are deferred to function bodies so the GUI
can appear before the engine finishes initializing.

Usage::

    from kokertechdfs.bridge import load_catalog, make_live_callback, make_app_context

    # In a background thread:
    app_context = make_app_context()
    catalog = load_catalog()
    callback = make_live_callback(app_context)

    # On the main thread (after catalog loads):
    window.set_full_catalog(catalog)
    window.set_callback(callback)
    window.set_device_provider(app_context.devices)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# ---------------------------------------------------------------------------
# AppContext — mirrors dfs_headless_cli.main.AppContext
# ---------------------------------------------------------------------------


@dataclass
class AppContext:
    """Lightweight wrapper around the engine's AppContext.

    Holds the loaded config, logger, ADB client, and device manager.
    All attributes are populated by :func:`make_app_context` — this
    dataclass is just the shape.
    """

    loaded: Any  # LoadedConfig
    log: Any  # structlog logger
    adb: Any  # AdbClient
    devices: Any  # DeviceManager


# ---------------------------------------------------------------------------
# Catalog loading (deferred import)
# ---------------------------------------------------------------------------


def load_catalog(*, include_hidden: bool = False) -> dict[str, object]:
    """Load the live action catalog from the engine.

    Returns ``{"modules": [{"id", "label", "actions": [...]}]}``.
    The catalog is rebuilt from the registered modules every call —
    it is never cached here (the engine owns the source of truth).

    Deferred import: ``dfs_headless_cli`` is imported on first call only.
    """
    from dfs_headless_cli.tui_callback import build_action_registry

    registry = build_action_registry()
    return registry.catalog(include_hidden=include_hidden)


def load_catalog_json(*, include_hidden: bool = False) -> str:
    """Return the catalog as a JSON string (for TUI hand-off, etc.)."""
    from dfs_headless_cli.tui_callback import build_action_registry

    registry = build_action_registry()
    return registry.catalog_json(include_hidden=include_hidden)


# ---------------------------------------------------------------------------
# Callback factory (deferred import)
# ---------------------------------------------------------------------------


def list_devices(app: AppContext | Any) -> list[dict[str, str]]:
    """Return normalized device rows for GUI consumers.

    The engine remains the source of truth; this adapter keeps Qt unaware of
    ``DeviceHandle`` and enum implementation details.
    """
    handles = app.devices.list_handles()
    rows: list[dict[str, str]] = []
    for handle in handles:
        state = getattr(handle.state, "value", handle.state)
        rows.append(
            {
                "serial": str(handle.serial),
                "adb_state": str(handle.adb_state),
                "state": str(state),
                "model": str(handle.model or ""),
                "device": str(handle.device or ""),
                "transport_id": str(handle.transport_id or ""),
            }
        )
    return rows


def make_live_callback(app: Any) -> Any:
    """Create a live callback that executes actions against the real engine.

    Returns a callable ``callback(action_id, params_dict) -> result_dict``
    with an ``action_catalog_json`` attribute attached.

    This is the *identical* ``build_tui_callback`` the Rust TUI calls
    through pyo3. Reusing it means job tracking, metrics, error wrapping,
    and result shaping come along for free.

    Deferred import: ``dfs_headless_cli`` is imported on first call only.
    """
    from dfs_headless_cli.tui_callback import build_tui_callback

    return build_tui_callback(app)


# ---------------------------------------------------------------------------
# AppContext factory (deferred import)
# ---------------------------------------------------------------------------


def make_app_context(config_path: str | None = None) -> AppContext:
    """Create an engine AppContext mirroring the CLI's setup.

    Loads the config, creates the ADB client and device manager, and
    returns them in a lightweight :class:`AppContext` wrapper.

    Deferred import: ``dfs.core`` and ``dfs.core.adb`` are imported on
    first call only.
    """
    from dfs.core.adb import AdbClient
    from dfs.core.config import load_config
    from dfs.core.device import DeviceManager
    from dfs.core.logging import configure_logging, get_logger

    if config_path is not None:
        import pathlib

        from dfs.core.config import LoadedConfig, _load_from_path

        # `_load_from_path` returns the bare `DfsConfig`; wrap it so the rest of
        # this function can rely on `loaded.config` whichever branch ran.
        custom_path = pathlib.Path(config_path)
        loaded = LoadedConfig(config=_load_from_path(custom_path), path=custom_path)
    else:
        loaded = load_config()

    # Configure structlog exactly like the CLI does — honouring the user's
    # dfs.toml log level/format — so engine loggers never run with the
    # structlog default factory, whose PrintLogger binds sys.stdout raw
    # (None in windowed frozen builds → weakref TypeError on every log call).
    configure_logging(loaded.config)
    log = get_logger()
    adb = AdbClient(adb_path=loaded.config.adb_path or "adb")
    devices = DeviceManager(adb)

    return AppContext(loaded=loaded, log=log, adb=adb, devices=devices)
