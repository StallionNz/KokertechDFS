"""Persist and restore GUI active-case context through ``dfs.toml``.

The active case is the workspace the operator is currently working in.
This module saves and restores it via the engine's ``DfsConfig`` model
(persisted as ``~/.config/dfs/dfs.toml``).  The GUI never creates or
mutates a case implicitly — persistence only writes metadata fields
(``active_case_id``, ``active_case_dir``) to the config file.

Functions:

- :func:`restore_active_case` — called at startup to reattach the
case from the previous session.  Returns ``None`` if the directory
or manifest is stale.

- :func:`persist_active_case` — called when the operator switches
cases, creates a new case, or clears case context.  Writes the
updated config to disk.

- :func:`config_path_for` — resolves the engine config path from
a loaded config object.

Usage::

    from kokertechdfs.case_persistence import restore_active_case, persist_active_case

    # At startup:
    case = restore_active_case(loaded_engine_config)
    if case is not None:
        window.restore_active_case(case)

    # When switching cases:
    persist_active_case(loaded_engine_config, new_case)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from kokertechdfs.ui.case_context_dialog import ActiveCase


def _anchor_engine_log(case_dir: Path | None) -> None:
    """Anchor structlog output to the case, or clear it when no case is active.

    A windowed frozen build has no console, so without this anchor a failed
    acquisition leaves no engine-level trace beside the case.
    """
    from dfs.core.logging import set_log_file

    set_log_file(case_dir / "logs" / "engine.jsonl" if case_dir is not None else None)


def config_path_for(loaded: Any) -> Path:
    """Return the engine config path used for GUI persistence."""
    configured = getattr(loaded, "path", None)
    if configured is not None and Path(configured).suffix.lower() == ".toml":
        return Path(configured)
    return Path.home() / ".config" / "dfs" / "dfs.toml"


def restore_active_case(loaded: Any) -> ActiveCase | None:
    """Restore a valid case reference from the loaded engine config.

    A missing directory or invalid manifest is treated as stale state and
    returns ``None``; startup never creates or mutates a case implicitly.
    """
    config = getattr(loaded, "config", None)
    case_id = getattr(config, "active_case_id", None)
    raw_dir = getattr(config, "active_case_dir", None)
    if not case_id or not raw_dir:
        return None

    case_dir = Path(raw_dir).expanduser()
    manifest_path = case_dir / "case_manifest.json"
    if not case_dir.is_dir() or not manifest_path.is_file():
        return None
    try:
        from dfs.core.case import load_case_manifest

        manifest = load_case_manifest(case_dir)
    except Exception:
        return None
    if manifest.case_id != case_id:
        return None
    _anchor_engine_log(case_dir)
    return ActiveCase(case_id=manifest.case_id, label=manifest.title, case_dir=case_dir)


def persist_active_case(loaded: Any, active_case: ActiveCase | None) -> Path:
    """Persist or clear active-case metadata through the engine config."""
    from dfs.core.config import DfsConfig, save_config

    current = getattr(loaded, "config", None)
    values = current.model_dump() if current is not None else {}
    if active_case is None:
        values["active_case_id"] = None
        values["active_case_dir"] = None
    else:
        if active_case.case_dir is None:
            raise ValueError("Active case persistence requires a case directory")
        values["active_case_id"] = active_case.case_id
        values["active_case_dir"] = str(Path(active_case.case_dir).resolve())

    updated = DfsConfig.model_validate(values)
    path = config_path_for(loaded)
    save_config(updated, path)
    persisted_case_dir = active_case.case_dir if active_case is not None else None
    _anchor_engine_log(persisted_case_dir)
    return path
