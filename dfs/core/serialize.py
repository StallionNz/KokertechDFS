from __future__ import annotations

import csv
import io
import json
import os
import pathlib
import tempfile
from typing import Any


def write_json(path: pathlib.Path, data: Any) -> None:
    """Write *data* as JSON, atomically.

    The payload is serialized first and then published with a single rename, so
    the target is only ever the previous document or the complete new one. A
    crash, a full disk, or a kill during a long extraction therefore cannot leave
    a truncated ``case_manifest.json`` where the case record used to be — which is
    exactly what an in-place rewrite allowed, and why a partial write used to
    surface later as ``JSONDecodeError`` on the operator's own evidence.

    ``newline="\n"`` keeps the bytes identical on every platform; without it the
    default text-mode translation writes CRLF on Windows and LF elsewhere, so the
    same case produced two different documents.

    The pattern is the one ``dfs.core.config.save_config`` already uses.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, sort_keys=True)

    temporary: pathlib.Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
        ) as handle:
            handle.write(payload)
            temporary = pathlib.Path(handle.name)
        os.replace(temporary, path)
    except OSError:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise


#: Leading characters a spreadsheet reads as the start of a formula.
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def _csv_cell(value: Any) -> Any:
    """Defuse a cell a spreadsheet would evaluate as a formula.

    The evidence this file carries is attacker-controlled — an SMS body, a
    contact name, a device file name — and Excel, LibreOffice and Sheets all run
    a cell whose first character is ``=``, ``+``, ``-``, ``@``, a tab or a CR. A
    row such as ``=cmd|'/C calc'!A1`` therefore executes on the analyst's
    workstation when the export is opened. The leading apostrophe is the
    documented mitigation (OWASP CSV injection): the cell keeps the exact text,
    it just cannot open an expression.

    A signed number is exempt, because ``-5`` is an offset, not a formula, and
    prefixing it would turn a numeric column into text on every export.
    """
    if not isinstance(value, str) or not value.startswith(_FORMULA_PREFIXES):
        return value
    if _is_number(value):
        return value
    return "'" + value


def write_csv(path: pathlib.Path, rows: list[dict[str, Any]]) -> None:
    """Write *rows* as CSV, atomically.

    The payload is serialized to memory first and published with a single
    rename, so a crash mid-export leaves the previous report in place rather
    than a truncated one. Cell text that would open a formula is neutralised by
    ``_csv_cell``; see there for why.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fields: list[str] = []
    for r in rows:
        for k in r.keys():
            if k not in fields:
                fields.append(k)

    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow([_csv_cell(field) for field in fields])
    for r in rows:
        writer.writerow([_csv_cell(r.get(field)) for field in fields])
    payload = buffer.getvalue()

    temporary: pathlib.Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="", dir=path.parent, delete=False
        ) as handle:
            handle.write(payload)
            temporary = pathlib.Path(handle.name)
        os.replace(temporary, path)
    except OSError:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise
