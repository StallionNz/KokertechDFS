from __future__ import annotations

import csv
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


def write_csv(path: pathlib.Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields: list[str] = []
    for r in rows:
        for k in r.keys():
            if k not in fields:
                fields.append(k)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow(r)
