"""Result export adapters for the KokertechDFS GUI.

Handles writing action results to disk in JSON, HTML, and PDF formats,
and opening exported reports in a desktop browser.

Key functions:

- :func:`export_result` — write an action result through the engine's
reporting pipeline.  Case-attached exports land in the case's
``exports/`` subfolder; standalone exports go to
``~/Documents/KokertechDFS``.  Returns a small outcome dict with the
output path.

- :func:`open_exported_file` — open an exported report by launching
a desktop browser binary directly (Chrome → Edge → desktop Firefox),
bypassing the Windows shell file association.  This avoids the broken
AppX handler ("Not implemented") that some Store browsers trigger.

- :func:`default_export_dir` — resolve the export directory for a
given case or the standalone fallback.

- :func:`_find_browser` — locate a desktop browser executable on
Windows, preferring Chrome, then Edge, then desktop Firefox.

The module uses ``CREATE_NO_WINDOW`` (from ``dfs.core.console``) when
spawning browser processes so no console window flashes.

Usage::

    from kokertechdfs.exports import export_result, open_exported_file

    outcome = export_result(result, "html", case_dir="/path/to/case")
    open_exported_file(outcome["output"])
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from dfs.core.console import NO_CONSOLE_FLAG

_FORMATS = {"json", "html", "pdf"}


def default_export_dir(case_dir: str | Path | None = None) -> Path:
    """Return the documented case-attached or standalone export directory."""
    if case_dir is not None:
        # GUI exports land in the case's exports/ subfolder (created by
        # create_case_workspace), keeping the case root clean.
        return Path(case_dir) / "exports"
    return Path.home() / "Documents" / "KokertechDFS"


def _demo_export_dir() -> Path:
    """Return the dedicated demo-mode export directory.

    Demo exports are isolated from live case workspaces under
    ``~/Documents/KokertechDFS/demo-exports/`` so they never
    pollute evidence directories.
    """
    return Path.home() / "Documents" / "KokertechDFS" / "demo-exports"


def export_result(
    result: dict[str, Any],
    format_name: str,
    *,
    case_id: str | None = None,
    case_dir: str | Path | None = None,
    output_dir: str | Path | None = None,
    filename_stem: str = "result",
    template_root: str | Path | None = None,
    demo: bool = False,
) -> dict[str, Any]:
    """Write an action result through the existing reporting pipeline.

    Returns a small outcome dictionary with the actual output path. PDF
    exports may return ``format='html'`` and ``degraded=True`` when the
    engine has no supported PDF backend, matching ``write_pdf_report``.

    When *demo* is True the filename is prefixed with ``DEMO_`` so the
    export is visually identifiable as a simulated result.
    """
    normalized_format = format_name.lower().lstrip(".")
    if normalized_format not in _FORMATS:
        raise ValueError(f"Unsupported export format: {format_name}")

    # Demo case safety: demo exports always go to the dedicated demo
    # directory, never to a live case workspace — even if case_dir was
    # accidentally passed.
    if demo:
        directory = _demo_export_dir()
    elif output_dir is not None:
        directory = Path(output_dir)
    else:
        directory = default_export_dir(case_dir)
    if case_dir is not None and not demo and output_dir is not None:
        case_root = Path(case_dir).resolve()
        resolved_directory = directory.resolve()
        if (
            resolved_directory != case_root / "exports"
            and case_root not in resolved_directory.parents
        ):
            raise ValueError("Export output directory must be inside the case directory")
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    stem = f"DEMO_{_safe_stem(filename_stem)}" if demo else _safe_stem(filename_stem)
    output_path = directory / f"{stem}_{stamp}.{normalized_format}"

    if normalized_format == "json":
        output_path.write_text(
            json.dumps(result, indent=2, sort_keys=True, default=str), encoding="utf-8"
        )
        return {"format": "json", "output": str(output_path), "degraded": False}

    from dfs.modules.reporting.context import build_report_context
    from dfs.modules.reporting.html_report import write_html_report
    from dfs.modules.reporting.pdf_report import write_pdf_report

    raw_payload = result.get("data")
    if raw_payload is None:
        raw_payload = result.get("data_json")
    nested_result = _decode_result_payload(raw_payload)
    if nested_result:
        result = {**nested_result, **result}
        if isinstance(result.get("data"), dict):
            result = {**result["data"], **result}
    raw_artifacts = result.get("artifacts", result.get("data"))
    if isinstance(raw_artifacts, str):
        decoded_artifacts = _decode_result_payload(raw_artifacts)
        raw_artifacts = decoded_artifacts.get("artifacts", decoded_artifacts)
    context = build_report_context(
        case_id=case_id,
        artifacts=raw_artifacts,
        case_dir=Path(case_dir) if case_dir is not None else None,
    )
    templates = Path(template_root) if template_root is not None else _default_template_root()
    # Only a custody result gets the custody exhibit. ``evidence_count`` is a
    # field every exploitation result carries, so keying the choice on it filed
    # an exploit run as a chain-of-custody record that claimed entries and
    # listed none (scan F-20).
    is_chain_report = "chain_summary" in result
    template = templates / ("chain_of_custody.html" if is_chain_report else "executive_report.html")
    if is_chain_report:
        context = {"report_title": "Chain of Custody", **_chain_report_context(result)}

    if normalized_format == "html":
        write_html_report(template, context, output_path)
        return {"format": "html", "output": str(output_path), "degraded": False}

    fallback = output_path.with_suffix(".html")
    outcome = write_pdf_report(template, context, output_path, fallback_html_path=fallback)
    return {**outcome, "output": str(outcome.get("output", output_path))}


def _decode_result_payload(payload: Any) -> dict[str, Any]:
    """Decode nested GUI result envelopes without parsing Python reprs."""
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError:
            return {}
    if not isinstance(payload, dict):
        return {}
    nested = payload.get("data_json")
    if nested is not None:
        decoded = _decode_result_payload(nested)
        if decoded:
            return decoded
    data = payload.get("data")
    if isinstance(data, (dict, str)):
        decoded = _decode_result_payload(data)
        if decoded:
            return decoded
    return payload


def _chain_report_context(result: dict[str, Any]) -> dict[str, Any]:
    """Adapt a chain-of-custody action result to the custody template contract."""
    summary = result.get("chain_summary")
    summary = summary if isinstance(summary, dict) else {}
    signature = result.get("signature")
    signature = signature if isinstance(signature, dict) else {}
    return {
        "case_id": result.get("case_id"),
        "examiner": result.get("examiner", ""),
        "generated_at": result.get("generated_at", ""),
        "notes": result.get("notes"),
        "entry_count": result.get("evidence_count", 0),
        "chain_head_sha256": summary.get("chain_head_sha256"),
        "entries": result.get("entries", []),
        # A missing verification block is not a verification: the document an examiner
        # files must not assert a check that never ran (scan F-5).
        "verification": summary.get("verification") or {"status": "unknown"},
        "signature": signature,
    }


def export_case_bundle(
    case_dir: str | Path,
    *,
    output_path: str | Path | None = None,
    categories: list[str] | tuple[str, ...] | None = None,
    exclude_categories: list[str] | tuple[str, ...] | None = None,
    source_commands: list[str] | tuple[str, ...] | None = None,
    device_serials: list[str] | tuple[str, ...] | None = None,
    include_registered_artifacts: bool = False,
    progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Create a filtered ZIP bundle of case artifacts.

    Wraps the engine's ``export_case_bundle()`` with a sensible default
    output path when none is provided.  Returns the engine's outcome
    dict with an additional ``output`` key for the GUI.

    The archive is built at ``<output>.partial`` and renamed only once the
    engine returns: a cancel (or a failure) then publishes nothing, instead of
    leaving a truncated ZIP where a complete bundle is expected.  ``progress``
    and ``cancelled`` are forwarded to the engine.

    Raises ``ValueError`` if the case directory is invalid, and
    :class:`~dfs.core.exceptions.ExportCancelled` when ``cancelled`` returns true.
    """
    from pathlib import Path as _P

    case = _P(case_dir)
    if not case.is_dir():
        raise ValueError(f"Case directory does not exist: {case}")

    if output_path is not None:
        out = _P(output_path)
    else:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        out = case / "exports" / f"bundle_{stamp}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)

    from dfs.core._case_reporting import export_case_bundle as _engine_bundle

    partial = out.with_name(f"{out.name}.partial")
    try:
        payload = _engine_bundle(
            case_dir=case,
            output_path=partial,
            include_registered_artifacts=include_registered_artifacts,
            categories=categories,
            exclude_categories=exclude_categories,
            source_commands=source_commands,
            device_serials=device_serials,
            progress=progress,
            cancelled=cancelled,
        )
        os.replace(partial, out)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    # The engine names the file it wrote `bundle_path`; this wrapper's callers read
    # `output`, and the missing key was read as an empty path — the GUI announced
    # "Bundle exported: " with the zip sitting in `<case>/exports`, and its Open
    # Report button stayed disabled because there was no path to remember.
    return {**payload, "output": str(out), "bundle_path": str(out)}


def _default_template_root() -> Path:
    """Locate engine templates in source and PyInstaller layouts."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "dfs" / "templates"
    # Source layouts: the merged repository keeps ``dfs/templates`` beside
    # ``kokertechdfs``; the remaining candidates cover legacy checkouts.
    # Pick whichever candidate actually exists.
    repo_root = Path(__file__).resolve().parents[1]
    candidates = [
        repo_root / "dfs" / "templates",
        repo_root.parent / "dfs" / "dfs" / "templates",
        repo_root.parent / "dfs" / "templates",
    ]
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return candidates[-1]


def _safe_stem(value: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip()) or "result"
    return stem[:80]


def _find_browser() -> Path | None:
    """Locate a desktop browser binary, bypassing Store (AppX) registrations.

    AppX browsers can fail to activate through the shell file association
    ("Not implemented"), so report viewing uses a desktop install when one
    exists. Chrome, then Edge, then desktop Firefox are preferred.
    """
    roots = [
        Path(root)
        for root in (
            os.environ.get("PROGRAMFILES"),
            os.environ.get("PROGRAMFILES(X86)"),
            os.environ.get("LOCALAPPDATA"),
        )
        if root
    ]
    candidates = [
        *[root / "Google" / "Chrome" / "Application" / "chrome.exe" for root in roots],
        *[root / "Microsoft" / "Edge" / "Application" / "msedge.exe" for root in roots],
        *[root / "Mozilla Firefox" / "firefox.exe" for root in roots],
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def open_exported_file(path: str | Path) -> bool:
    """Open an exported report without relying on the Windows file association.

    The shell handler for the file's extension can be broken (e.g. an AppX
    browser returning "Not implemented" on double-click), so a desktop
    browser binary is launched directly with the file URL. ``os.startfile``
    is used only as a last resort when no browser binary is found.

    Returns:
        True if a viewer was launched.
    """
    file_path = Path(path)
    if not file_path.is_file():
        return False
    browser = _find_browser()
    if browser is not None:
        try:
            subprocess.Popen(  # noqa: S603 - controlled argument list, no shell
                [str(browser), file_path.resolve().as_uri()],
                creationflags=NO_CONSOLE_FLAG,
            )
            return True
        except OSError:
            pass  # fall through to the shell association
    startfile = getattr(os, "startfile", None)
    if startfile is None:  # non-Windows platforms have no shell association here
        return False
    try:
        startfile(str(file_path))  # noqa: S606 - last resort
        return True
    except OSError:
        return False
