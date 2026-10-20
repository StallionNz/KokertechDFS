"""GUI adapter for the engine-backed case workspace flow.

This module bridges the KokertechDFS GUI and the dfs engine's case
management subsystem.  It provides:

- **Case creation** via :func:`create_case_creator`, which returns a
callback that creates a new case workspace on disk (under
``~/Documents/KokertechDFS/cases/CASE-xxxxxxxx/``).  The callback is
injected into :class:`~kokertechdfs.ui.main_window.MainWindow` and
invoked only after the operator explicitly chooses "Create new case"
in the case-context dialog.

- **Case root resolution** via :func:`default_case_root`, returning
the user-local base directory for GUI-created cases.

Case creation is always explicit — no case is created or attached
implicitly during startup or project switching.

Usage::

    from kokertechdfs.case_flow import create_case_creator

    creator = create_case_creator()
    active_case = creator()  # creates CASE-xxxxxxxx on disk
    print(active_case.case_id, active_case.case_dir)
"""

from __future__ import annotations

import getpass
import uuid
from pathlib import Path
from typing import Any

from kokertechdfs.ui.case_context_dialog import ActiveCase


def create_case_creator(
    *,
    base_dir: str | Path | None = None,
    examiner: str | None = None,
    title: str | None = None,
    id_factory: Any | None = None,
):
    """Return a callback that creates cases through ``dfs.core.case``.

    The returned zero-argument callback matches ``MainWindow.case_creator``.
    Case creation remains explicit: the callback is invoked only after the
    operator chooses ``Create new case`` in the case-context dialog.
    """
    root = Path(base_dir) if base_dir is not None else default_case_root()
    case_examiner = examiner or _default_examiner()
    case_title = title or "KokertechDFS Investigation"
    make_id = id_factory or _new_case_id

    def create() -> ActiveCase:
        case_id = str(make_id())
        case_dir = root / case_id
        from dfs.core.case import create_case_workspace

        create_case_workspace(
            case_dir=case_dir,
            case_id=case_id,
            examiner=case_examiner,
            title=case_title,
        )
        return ActiveCase(case_id=case_id, label=case_title, case_dir=case_dir)

    return create


def default_case_root() -> Path:
    """Return the user-local root for GUI-created case workspaces."""
    return Path.home() / "Documents" / "KokertechDFS" / "cases"


def _default_examiner() -> str:
    """Return a stable local examiner label without prompting during launch."""
    try:
        return getpass.getuser() or "KokertechDFS operator"
    except (ImportError, KeyError, OSError):
        return "KokertechDFS operator"


def _new_case_id() -> str:
    """Generate a readable collision-resistant case identifier."""
    token = uuid.uuid4().hex[:8].upper()
    return f"CASE-{token}"
