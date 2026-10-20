"""Generate the shared capability catalogue from the Rust TUI table.

The per-action maturity claim is written once, in
``dfs-tui/src/app/catalog/action_capabilities.rs``: the Rust TUI renders it and
``gen_modules_reference.py`` documents it.  This script derives the Python table
the desktop GUI (``kokertechdfs``) and the registry read, so the same action
cannot be "best-effort" in the TUI and "implemented-live" in a GUI module card.

Usage::

    python scripts/gen_capability_catalog.py           # write the module
    python scripts/gen_capability_catalog.py --check   # exit 1 on drift
    python scripts/gen_capability_catalog.py --out PATH
"""

from __future__ import annotations

import argparse
import importlib.util
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "dfs-tui" / "src" / "app" / "catalog" / "action_capabilities.rs"
TARGET = ROOT / "dfs_headless_cli" / "action_capability_catalog.py"

#: ``"a" | "b" => Some(CapabilityMetadata { .. })`` — grouped arms list several
#: action ids that share one claim, which is how the Rust table stays short.
_ARM_RE = re.compile(
    r'((?:"[\w.]+"\s*\|\s*)*"[\w.]+")\s*=>\s*\{?\s*Some\(CapabilityMetadata\s*\{(.*?)\}\)',
    re.DOTALL,
)
_ID_RE = re.compile(r'"([\w.]+)"')
_FIELD_RE = {
    field: re.compile(rf'{field}:\s*"((?:[^"\\]|\\.)*)"', re.DOTALL)
    for field in ("status", "requirements", "notes")
}


def _fn_body(text: str, name: str) -> str:
    """Return the brace-balanced body of ``fn <name>`` (empty string if absent)."""
    match = re.search(rf"\bfn\s+{re.escape(name)}\b", text)
    if match is None:
        return ""
    start = text.find("{", match.end())
    if start == -1:
        return ""
    depth = 0
    for index in range(start, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1 : index]
    return ""


def _unescape(value: str) -> str:
    return value.replace('\\"', '"').replace("\\\\", "\\")


def build() -> dict[str, dict[str, str]]:
    """Parse the Rust capability table into ``{action_id: {status, ..}}``."""
    text = SOURCE.read_text(encoding="utf-8")
    body = _fn_body(text, "action_capability_metadata")
    table: dict[str, dict[str, str]] = {}
    for ids, block in _ARM_RE.findall(body):
        record: dict[str, str] = {}
        for field, pattern in _FIELD_RE.items():
            match = pattern.search(block)
            if match is not None:
                record[field] = _unescape(match.group(1))
        if "status" not in record:
            continue
        for action_id in _ID_RE.findall(ids):
            table[action_id] = dict(record)
    return dict(sorted(table.items()))


def vocabulary(table: dict[str, dict[str, str]]) -> tuple[str, ...]:
    """The set of status words the table actually uses, sorted."""
    return tuple(sorted({record["status"] for record in table.values()}))


def render(table: dict[str, dict[str, str]]) -> str:
    """Return the generated module's text (before formatting)."""
    lines = [
        '"""Per-action capability claims shared by every surface (generated).',
        "",
        "The single source is ``dfs-tui/src/app/catalog/action_capabilities.rs``, which",
        "the Rust TUI renders and ``docs/MODULES_REFERENCE.md`` documents. This module",
        "is the Python projection of that table, so the desktop GUI and the registry",
        "cannot claim a different maturity for the same action.",
        "",
        "Do not hand-edit: regenerate with ``python scripts/gen_capability_catalog.py``;",
        "CI runs ``--check``.",
        '"""',
        "",
        "from __future__ import annotations",
        "",
        "from typing import Final",
        "",
        "CAPABILITY_STATUSES: Final[tuple[str, ...]] = (",
    ]
    lines += [f"    {status!r}," for status in vocabulary(table)]
    lines += [
        ")",
        "",
        "ACTION_CAPABILITIES: Final[dict[str, dict[str, str]]] = {",
    ]
    for action_id, record in table.items():
        lines.append(f"    {action_id!r}: {{")
        for field in ("status", "requirements", "notes"):
            lines.append(f"        {field!r}: {record.get(field, '')!r},")
        lines.append("    },")
    lines += ["}", ""]
    return "\n".join(lines)


def write(target: pathlib.Path = TARGET) -> pathlib.Path:
    """Render and format the catalogue, then write it to *target*."""
    target.write_text(render(build()), encoding="utf-8", newline="\n")
    subprocess.run(
        [sys.executable, "-m", "ruff", "format", str(target)],
        cwd=ROOT,
        check=False,
        capture_output=True,
    )
    return target


def _load(path: pathlib.Path):
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("_capability_catalog_check", path)
    if spec is None or spec.loader is None:  # pragma: no cover - unreadable target
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def compare(table: dict[str, dict[str, str]], path: pathlib.Path = TARGET) -> list[str]:
    """Return how *path* differs from a fresh generation (``[]`` when current)."""
    module = _load(path)
    if module is None:  # pragma: no cover - unreadable target
        return [f"could not read {path}"]
    committed = dict(getattr(module, "ACTION_CAPABILITIES", {}))
    problems: list[str] = []
    expected = set(table)
    actual = set(committed)
    for missing in sorted(expected - actual):
        problems.append(f"capability entry missing for {missing}")
    for extra in sorted(actual - expected):
        problems.append(f"capability entry not in the Rust table: {extra}")
    for action_id in sorted(expected & actual):
        if committed[action_id] != table[action_id]:
            problems.append(
                f"capability drift for {action_id}: "
                f"{committed[action_id]!r} != {table[action_id]!r}"
            )
    committed_statuses = tuple(getattr(module, "CAPABILITY_STATUSES", ()))
    if committed_statuses != vocabulary(table):
        problems.append(f"status vocabulary drift: {committed_statuses!r} != {vocabulary(table)!r}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="exit 1 when stale")
    parser.add_argument("--out", type=pathlib.Path, default=TARGET)
    args = parser.parse_args(argv)

    table = build()
    if args.check:
        problems = compare(table, args.out)
        if problems:
            print(f"{args.out} is out of date:")
            for problem in problems:
                print(f"  - {problem}")
            return 1
        print(f"capability catalogue is current ({len(table)} actions)")
        return 0

    write(args.out)
    print(f"wrote {args.out} ({len(table)} actions, {len(vocabulary(table))} statuses)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
