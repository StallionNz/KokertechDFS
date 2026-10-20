#!/usr/bin/env python3
"""Generate ``docs/MODULES_REFERENCE.md`` from the shipped action catalogue.

The Rust TUI catalogue in ``dfs-tui/src/app/catalog/`` is the single source of
truth for the modules and actions the product ships. This script renders it as
the operator-facing module reference the desktop GUI links to from Help / F1
(``kokertechdfs/ui/main_window.py`` -> ``docs/MODULES_REFERENCE.md``), so the
document cannot drift from the shipped modules.

What it reads
-------------
* ``catalog.rs``          — module order (``default_modules()``)
* ``<module>.rs``         — module id/label and every action id/label
* ``module_metadata.rs``  — module description, operator notes, capability metadata
* ``action_descriptions.rs`` — one-line description per action
* ``action_help.rs``      — operator notes per action

Two catalogue styles are supported, because the tree uses both: the ``module()``
/ ``action()`` helper constructors and the raw ``ModuleEntry`` / ``ModuleAction``
struct literals in ``exploitation.rs``.

Usage
-----
    ./.venv/Scripts/python.exe scripts/gen_modules_reference.py           # write
    ./.venv/Scripts/python.exe scripts/gen_modules_reference.py --check   # verify (exit 1 on drift)

Stdlib only; no Rust toolchain required.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "dfs-tui" / "src" / "app" / "catalog"
CATALOG_RS = ROOT / "dfs-tui" / "src" / "app" / "catalog.rs"
OUT = ROOT / "docs" / "MODULES_REFERENCE.md"

GENERATED_NOTICE = (
    "<!-- GENERATED FILE — DO NOT EDIT BY HAND.\n"
    "     Source of truth: dfs-tui/src/app/catalog/*.rs\n"
    "     Regenerate: ./.venv/Scripts/python.exe scripts/gen_modules_reference.py\n"
    "     Drift check: ./.venv/Scripts/python.exe scripts/gen_modules_reference.py --check -->\n"
)

# ---------------------------------------------------------------------------
# Rust source scanning helpers
# ---------------------------------------------------------------------------

#: ``module("id", "Label"`` — helper-constructor style.
MODULE_CALL_RE = re.compile(r'\bmodule\(\s*"([^"]+)"\s*,\s*"([^"]+)"', re.DOTALL)
#: ``action("id", "Label"`` — helper-constructor style.
ACTION_CALL_RE = re.compile(r'\baction\(\s*"([^"]+)"\s*,\s*"([^"]+)"', re.DOTALL)
#: ``ModuleAction { id: "id".to_string(), label: "Label".to_string(),`` — struct style.
ACTION_STRUCT_RE = re.compile(
    r'\bModuleAction\s*\{\s*id:\s*"([^"]+)"\.to_string\(\)\s*,\s*'
    r'label:\s*"([^"]+)"\.to_string\(\)',
    re.DOTALL,
)
#: ``id: "exploit".to_string(), label: "Exploitation".to_string(),`` — struct style module.
MODULE_STRUCT_RE = re.compile(
    r'\bid:\s*"([^"]+)"\.to_string\(\)\s*,\s*label:\s*"([^"]+)"\.to_string\(\)',
    re.DOTALL,
)

_STRING_RE = re.compile(r'"((?:[^"\\]|\\.)*)"', re.DOTALL)
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}


def _unescape(text: str) -> str:
    out: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text):
            nxt = text[index + 1]
            out.append(_ESCAPES.get(nxt, nxt))
            index += 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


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


#: ``"key" => Some("text"),`` or ``"key" => { Some("text") }``.
_SOME_STR_RE = re.compile(r'"([\w.]+)"\s*=>\s*\{?\s*Some\(\s*"((?:[^"\\]|\\.)*)"', re.DOTALL)
#: ``"key" => vec!["a", "b"],`` or ``"key" => { vec![...] }``.
_VEC_RE = re.compile(r'"([\w.]+)"\s*=>\s*\{?\s*vec!\[(.*?)\]', re.DOTALL)
#: ``"key" => Some(CapabilityMetadata { status: .., .. }),``.
_CAPABILITY_RE = re.compile(
    r'"([\w.]+)"\s*=>\s*\{?\s*Some\(CapabilityMetadata\s*\{(.*?)\}\)', re.DOTALL
)


def _optional_string(body: str) -> dict[str, str]:
    """Parse the ``Some("text")`` arms of a lookup table into ``{key: text}``.

    Both arm shapes in this tree are handled: the bare ``Some("text"),`` form
    and the block form ``{ Some("text") }``, which carries no trailing comma and
    would otherwise merge with the following arm.
    """
    return {key: _unescape(value) for key, value in _SOME_STR_RE.findall(body)}


def _vec_of_strings(body: str) -> dict[str, list[str]]:
    """Parse the ``vec!["a", "b"]`` arms of a lookup table into ``{key: [a, b]}``."""
    return {
        key: [_unescape(item) for item in _STRING_RE.findall(values)]
        for key, values in _VEC_RE.findall(body)
    }


def _capability_table(body: str) -> dict[str, dict[str, str]]:
    """Parse ``Some(CapabilityMetadata { status: .., .. })`` arms into records."""
    table: dict[str, dict[str, str]] = {}
    for key, block in _CAPABILITY_RE.findall(body):
        record: dict[str, str] = {}
        for field in ("status", "requirements", "notes"):
            match = re.search(
                rf'{field}:\s*"((?:[^"\\]|\\.)*)"',
                block,
                re.DOTALL,
            )
            if match:
                record[field] = _unescape(match.group(1))
        if record:
            table[key] = record
    return table


# ---------------------------------------------------------------------------
# Catalogue model
# ---------------------------------------------------------------------------


class Action:
    __slots__ = ("id", "label", "description", "help_lines")

    def __init__(self, action_id: str, label: str) -> None:
        self.id = action_id
        self.label = label
        self.description: str | None = None
        self.help_lines: list[str] = []


class Module:
    __slots__ = ("id", "label", "description", "help_lines", "capability", "actions")

    def __init__(self, module_id: str, label: str) -> None:
        self.id = module_id
        self.label = label
        self.description: str | None = None
        self.help_lines: list[str] = []
        self.capability: dict[str, str] = {}
        self.actions: list[Action] = []


def _module_order(catalog_rs: Path) -> list[str]:
    body = _fn_body(catalog_rs.read_text(encoding="utf-8"), "default_modules")
    return re.findall(r"(\w+)::build_module\(\)", body)


def _parse_module_file(path: Path) -> Module | None:
    """Extract the module and its actions from one catalogue module file."""
    text = path.read_text(encoding="utf-8")

    module_match = MODULE_CALL_RE.search(text)
    if module_match:
        module_id, label = module_match.group(1), module_match.group(2)
    else:
        struct_match = MODULE_STRUCT_RE.search(text)
        if not struct_match:
            return None
        module_id, label = struct_match.group(1), struct_match.group(2)

    module = Module(module_id, label)

    # Collect both styles by source position so declaration order is preserved.
    found: list[tuple[int, str, str]] = [
        (m.start(), m.group(1), m.group(2)) for m in ACTION_CALL_RE.finditer(text)
    ]
    found += [(m.start(), m.group(1), m.group(2)) for m in ACTION_STRUCT_RE.finditer(text)]
    found.sort(key=lambda item: item[0])
    seen: set[str] = set()
    for _, action_id, action_label in found:
        if action_id in seen:
            continue
        seen.add(action_id)
        module.actions.append(Action(action_id, action_label))
    return module


def build_catalog() -> list[Module]:
    """Build the full module/action model from the Rust catalogue sources."""
    metadata_text = (CATALOG / "module_metadata.rs").read_text(encoding="utf-8")
    descriptions = _optional_string(_fn_body(metadata_text, "module_description"))
    module_help = _vec_of_strings(_fn_body(metadata_text, "module_help_lines"))
    capabilities = _capability_table(_fn_body(metadata_text, "module_capability_metadata"))

    action_desc = _optional_string(
        _fn_body(
            (CATALOG / "action_descriptions.rs").read_text(encoding="utf-8"), "action_description"
        )
    )
    action_help = _vec_of_strings(
        _fn_body((CATALOG / "action_help.rs").read_text(encoding="utf-8"), "action_help_lines")
    )

    modules: list[Module] = []
    for stem in _module_order(CATALOG_RS):
        path = CATALOG / f"{stem}.rs"
        if not path.is_file():
            print(f"warning: {stem}.rs not found in {CATALOG}", file=sys.stderr)
            continue
        module = _parse_module_file(path)
        if module is None:
            print(f"warning: no module definition found in {path.name}", file=sys.stderr)
            continue
        module.description = descriptions.get(module.id)
        module.help_lines = module_help.get(module.id, [])
        module.capability = capabilities.get(module.id, {})
        for action in module.actions:
            action.description = action_desc.get(action.id)
            action.help_lines = action_help.get(action.id, [])
        modules.append(module)
    return modules


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


#: Shown for actions the Rust catalogue defines but does not describe. Stated
#: explicitly rather than left blank, so the gap is visible in the reference.
_UNDOCUMENTED = "_(no description in the action catalogue)_"


def _anchor(text: str) -> str:
    slug = re.sub(r"[^a-z0-9 \-]", "", text.lower()).strip().replace(" ", "-")
    return slug


def render(modules: list[Module]) -> str:
    total_actions = sum(len(module.actions) for module in modules)
    lines: list[str] = []
    lines.append(GENERATED_NOTICE)
    lines.append("# Module Reference")
    lines.append("")
    lines.append(
        "Every module and action the product ships, generated from the action catalogue "
        "that the desktop GUI, the Rust TUI and the headless CLI all read. The GUI opens "
        "this file from **Help** and with **F1**."
    )
    lines.append("")
    lines.append(f"**{len(modules)} modules · {total_actions} actions.**")
    lines.append("")
    lines.append("Module ids are the namespace prefix of every action id (`credentials.pin`).")
    lines.append("")
    lines.append("## Contents")
    lines.append("")
    for module in modules:
        lines.append(
            f"- [{module.label}](#{_anchor(module.label)}) — `{module.id}` · "
            f"{len(module.actions)} actions"
        )
    lines.append("")
    lines.append("---")
    lines.append("")

    for module in modules:
        lines.append(f"## {module.label}")
        lines.append("")
        facts = [f"**id** `{module.id}`", f"**{len(module.actions)} actions**"]
        capability = module.capability
        if capability.get("status"):
            facts.append(f"**status** {capability['status']}")
        if capability.get("requirements"):
            facts.append(f"**requires** {capability['requirements']}")
        lines.append(" · ".join(facts))
        lines.append("")
        if module.description:
            lines.append(module.description)
            lines.append("")
        if capability.get("notes"):
            lines.append(f"> {capability['notes']}")
            lines.append("")
        if module.help_lines:
            lines.append("**Operator notes**")
            lines.append("")
            for note in module.help_lines:
                lines.append(f"- {note}")
            lines.append("")
        lines.append("| Action | id | What it does |")
        lines.append("|---|---|---|")
        for action in module.actions:
            description = action.description or _UNDOCUMENTED
            lines.append(f"| {action.label} | `{action.id}` | {description} |")
        lines.append("")
        noted = [action for action in module.actions if action.help_lines]
        if noted:
            lines.append("**Action notes**")
            lines.append("")
            for action in noted:
                lines.append(f"- **{action.label}** — {' '.join(action.help_lines)}")
            lines.append("")
        lines.append("---")
        lines.append("")

    return "\n".join(lines).rstrip("\n") + "\n"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify the committed reference is up to date; do not write (exit 1 on drift).",
    )
    args = parser.parse_args()

    modules = build_catalog()
    if not modules:
        print(f"error: no modules parsed from {CATALOG}", file=sys.stderr)
        return 1

    rendered = render(modules)
    total_actions = sum(len(module.actions) for module in modules)

    if args.check:
        if not OUT.is_file():
            print(f"error: {OUT} is missing; run without --check to generate it", file=sys.stderr)
            return 1
        committed = OUT.read_text(encoding="utf-8")
        if committed != rendered:
            print(
                f"error: {OUT.relative_to(ROOT)} is out of date; "
                "regenerate with scripts/gen_modules_reference.py",
                file=sys.stderr,
            )
            return 1
        print(
            f"{OUT.relative_to(ROOT)} is up to date ({len(modules)} modules, {total_actions} actions)"
        )
        return 0

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(rendered, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(modules)} modules, {total_actions} actions)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
