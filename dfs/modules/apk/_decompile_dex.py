from __future__ import annotations

import json
import pathlib
import zipfile
from typing import Any, cast

from dfs.modules.apk._archive_reads import read_entry_prefix

#: A DEX header is 112 bytes, so this is already generous. Reading a prefix
#: rather than the whole entry keeps a large ``classes.dex`` readable instead of
#: skipped, and keeps a hostile entry from sizing this allocation.
_DEX_HEADER_BYTES = 4096


def extract_dex_headers_impl(
    apk_path: pathlib.Path, *, dfs_core_module: Any
) -> list[dict[str, Any]]:
    headers: list[dict[str, Any]] = []
    with zipfile.ZipFile(apk_path, "r") as archive:
        for name in archive.namelist():
            if name.endswith(".dex"):
                dex = read_entry_prefix(archive, name, _DEX_HEADER_BYTES)
                header_json = dfs_core_module.parse_dex_header_json(dex)
                headers.append(
                    {"file": name, "header": cast(dict[str, Any], json.loads(header_json))}
                )
    return headers
