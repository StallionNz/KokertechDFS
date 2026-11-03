"""Regenerate dfs_headless_cli/action_field_specs.py.

Parses dfs-tui/src/app/catalog/*.rs (helper-constructor style and raw
ModuleAction struct style, via balanced-bracket scanning) into
ACTION_FIELD_SPECS / ACTION_DEVICE_FLAGS / ACTION_CONFIRM_FLAGS keyed by
action id, then merges required-flags derived from the engine handlers'
`_require(params, "key")` calls (AST-extracted, excluding keys the GUI
auto-injects and XOR param groups).

The Rust TUI catalog does not cover every engine parameter: handlers may
require keys the TUI never prompts for (device-implicit serials, hidden
utility actions). Those fields are appended with per-action overrides
defined in APPENDED_FIELD_OVERRIDES below (labels, kinds, defaults,
choices, operator-facing descriptions, and tri-state sensitivity) so
GUI forms stay accurate. Update that table when handlers gain new
required parameters, then re-run:

    ./.venv/Scripts/python.exe scripts/gen_field_specs.py

Output is idempotent: regenerating without source changes must leave
action_field_specs.py byte-identical (verified under `ruff format`). Run
``--check`` to verify that without writing — CI runs it, and the byte-identical
claim is only true if the file is written with ``newline="\n"``, because the
default text-mode translation puts CRLF in the file on Windows and LF
everywhere else.
"""

from __future__ import annotations

import argparse
import ast
import pathlib
import re
import sys
from collections.abc import Sequence

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CATALOG = ROOT / "dfs-tui" / "src" / "app" / "catalog"
HANDLER_GLOB = "dfs_headless_cli/_tui_callback_*.py"
OUT = ROOT / "dfs_headless_cli" / "action_field_specs.py"

# Keys the GUI auto-injects (device selection / active case context) — never
# force the operator to type them.
REQUIRED_EXCLUDE = {"serial", "device", "case_id", "case_dir"}

# XOR param groups: the engine accepts either key, so neither is "required"
# in the form (the engine error explains the choice if both are empty).
XOR_OPTIONAL: set[tuple[str, str]] = {
    ("case.artifact", "artifact_id"),
    ("case.artifact", "path"),
    ("case.lineage", "artifact_id"),
    ("case.lineage", "path"),
}

# Conditionally-required keys: the handler enforces them only for certain
# sibling values (e.g. exploit.run.usb needs `output` only for
# backup-extract). The form cannot express that dependency, so these stay
# optional — the field description says which operation needs them and the
# engine still rejects incomplete dispatches.
CONDITIONAL_REQUIRED: set[tuple[str, str]] = {
    ("exploit.run.usb", "action"),
    ("exploit.run.usb", "output"),
    ("exploit.run.usb", "package"),
}

# Fields that are semantically file paths on disk. The Rust catalog defines
# them as plain text fields, but the GUI renders kind="path" as a read-only
# click-to-browse file picker — artifact paths (lookup by path, and
# registering a file as an artifact) are exactly that.
FILE_PATH_FIELDS: set[tuple[str, str]] = {
    ("case.artifact", "path"),
    ("case.lineage", "path"),
    ("case.register", "path"),
}

# Per-field overrides for engine-required keys the Rust catalog does not
# list (appended fields). Without an entry an appended field falls back to
# a plain text input with a title-cased label and no description.
APPENDED_FIELD_OVERRIDES: dict[tuple[str, str], dict[str, object]] = {
    # Hidden utility actions (config/export round-trips).
    ("config.save", "text"): {
        "label": "Config text",
        "kind": "text",
        "description": "Full dfs.toml document to write.",
        "sensitive": False,
    },
    ("export.result", "data_json"): {
        "label": "Data JSON",
        "kind": "json",
        "description": "Result data (list or object) to export.",
        "sensitive": False,
    },
    # Exploit run operations: the operation parameter selects a sub-flow;
    # its required params differ per operation.
    ("exploit.run.usb", "action"): {
        "label": "Intent action",
        "kind": "text",
        "description": "Intent-inject only: android.intent action string to fire.",
        "sensitive": False,
    },
    ("exploit.run.usb", "output"): {
        "label": "Output path",
        "kind": "path",
        "description": "Backup-extract only: file to write the extracted backup to.",
        "sensitive": False,
    },
    ("exploit.run.usb", "package"): {
        "label": "Target package",
        "kind": "text",
        "description": "Intent-inject only: package whose component receives the intent.",
        "sensitive": False,
    },
    ("exploit.zeroclick.cve_query", "cve_id"): {
        "label": "CVE ID",
        "kind": "text",
        "description": "CVE identifier to look up, e.g. CVE-2024-43093.",
        "sensitive": False,
    },
    ("exploit.zeroclick.fingerprint", "target"): {
        "label": "Target",
        "kind": "text",
        "description": "Target identifier to fingerprint (serial, IP, or device path).",
        "sensitive": True,
    },
    # Device quick actions. The Rust catalogue predates them: the device panel
    # dispatched `device.screenshot` / `device.logcat` / `device.reboot` against
    # a registry that implemented none of them, so they had no rows to write.
    ("device.screenshot", "output_path"): {
        "label": "Save PNG to",
        "kind": "path",
        "description": "Absolute path for the captured PNG; an active case files it under evidence instead.",
        "sensitive": False,
    },
    ("device.logcat", "output_path"): {
        "label": "Save logcat to",
        "kind": "path",
        "description": "Absolute path for the logcat dump; an active case files it under logs instead.",
        "sensitive": False,
    },
    ("device.logcat", "lines"): {
        "label": "Lines",
        "kind": "number",
        "default": "500",
        "description": "How many of the most recent lines to dump (1-20000).",
        "sensitive": False,
    },
    ("device.reboot", "target"): {
        "label": "Reboot target",
        "kind": "choice",
        "choices": ["system", "bootloader", "recovery", "sideload", "download"],
        "default": "system",
        "description": "Mode to reboot into; the GUI panel asks before this is dispatched.",
        "sensitive": False,
    },
    # Security/forensics/network handlers default to the selected device;
    # the GUI auto-injects serial, so the form lists it as optional context.
    ("forensics.snapshot", "serial"): {
        "label": "Device serial",
        "kind": "text",
        "description": "Device to snapshot; defaults to the selected device.",
        "sensitive": True,
    },
    ("network.capture", "serial"): {
        "label": "Device serial",
        "kind": "text",
        "description": "Device to capture traffic on; defaults to the selected device.",
        "sensitive": True,
    },
    ("security.audit", "serial"): {
        "label": "Device serial",
        "kind": "text",
        "description": "Device to audit; defaults to the selected device.",
        "sensitive": True,
    },
    ("security.bootloader", "serial"): {
        "label": "Device serial",
        "kind": "text",
        "description": "Device to inspect; defaults to the selected device.",
        "sensitive": True,
    },
    ("security.hardware", "serial"): {
        "label": "Device serial",
        "kind": "text",
        "description": "Device to probe; defaults to the selected device.",
        "sensitive": True,
    },
    ("security.network_scan", "serial"): {
        "label": "Device serial",
        "kind": "text",
        "description": "Device whose network is scanned; defaults to the selected device.",
        "sensitive": True,
    },
    ("security.selinux", "serial"): {
        "label": "Device serial",
        "kind": "text",
        "description": "Device whose SELinux policy is checked; defaults to the selected device.",
        "sensitive": True,
    },
    ("runtime.load_builtin_script", "builtin_script"): {
        "label": "Builtin script",
        "kind": "choice",
        "description": "Bundled runtime script to launch against the app.",
        "sensitive": False,
    },
}

FIELD_CALL_RE = re.compile(
    r"^(text_field|number_field|bool_field|choice_field|case_dir_field)\(\s*"
    r'(?:"(?P<key>[^"]*)"\s*(?:,\s*"(?P<label>[^"]*)")?'
    r'(?:\s*,\s*(?P<value>true|false|"(?:[^"\\]|\\.)*"))?'
    r"(?:\s*,\s*&\[(?P<options>[^\]]*)\])?)?\s*\)$"
)


def parse_bool(token: str | None) -> bool:
    return token == "true"


def field_dict(
    key: str,
    label: str,
    kind: str,
    default: object,
    choices: list[str],
    description: str | None = None,
    sensitive: bool | None = None,
) -> dict:
    return {
        "key": key,
        "label": label or key.replace("_", " ").title(),
        "kind": kind,
        "required": False,
        "default": default,
        "choices": choices,
        "description": description,
        "sensitive": sensitive,
    }


def append_override(field: dict, action_id: str) -> dict:
    """Apply APPENDED_FIELD_OVERRIDES to a fallback (appended) field."""
    override = APPENDED_FIELD_OVERRIDES.get((action_id, field["key"]))
    if override is None:
        return field
    if (action_id, field["key"]) == ("runtime.load_builtin_script", "builtin_script"):
        field["choices"] = builtin_script_choices()
    field["label"] = str(override.get("label", field["label"]))
    field["kind"] = str(override.get("kind", field["kind"]))
    if "default" in override:
        field["default"] = override["default"]
    if "choices" in override:
        field["choices"] = list(override["choices"])  # type: ignore[arg-type]
    field["description"] = override.get("description")
    field["sensitive"] = override.get("sensitive")
    return field


def scan_balanced(src: str, open_idx: int) -> tuple[str, int]:
    """Return (inner content, index after closer) for the bracket at open_idx."""
    open_ch = src[open_idx]
    close_ch = {"(": ")", "[": "]", "{": "}"}[open_ch]
    depth = 0
    i = open_idx
    in_str = False
    while i < len(src):
        ch = src[i]
        if in_str:
            if ch == "\\":
                i += 2
                continue
            if ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return src[open_idx + 1 : i], i + 1
        i += 1
    raise ValueError(f"Unbalanced {open_ch} at index {open_idx}")


def split_top_level(content: str) -> list[str]:
    """Split on top-level commas (zero bracket depth), respecting strings."""
    parts: list[str] = []
    depth = 0
    in_str = False
    start = 0
    i = 0
    while i < len(content):
        ch = content[i]
        if in_str:
            if ch == "\\":
                i += 2
                continue
            if ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(content[start:i])
            start = i + 1
        i += 1
    tail = content[start:].strip()
    if tail:
        parts.append(tail)
    return parts


#: rustfmt closes multi-line calls with a trailing comma (``"", )``). Strip it
#: before matching, otherwise every field call that rustfmt wrapped onto
#: multiple lines would be dropped silently.
TRAILING_COMMA_RE = re.compile(r",\s*\)$")


def parse_field_expr(expr: str) -> dict | None:
    expr = " ".join(expr.split())
    expr = TRAILING_COMMA_RE.sub(")", expr)
    m = FIELD_CALL_RE.match(expr)
    if m is None:
        return None
    name = m.group(1)
    key = m.group("key") or ""
    label = m.group("label") or ""
    if name == "case_dir_field":
        return field_dict("case_dir", "Case directory", "text", "", [])
    if name == "text_field":
        value = m.group("value") or '""'
        return field_dict(key, label, "text", ast.literal_eval(value), [])
    if name == "number_field":
        value = (m.group("value") or '""').strip('"')
        try:
            default: object = int(value)
        except ValueError:
            default = value
        return field_dict(key, label, "number", default, [])
    if name == "bool_field":
        return field_dict(key, label, "bool", parse_bool(m.group("value")), [])
    # choice_field
    choices = [c.strip().strip('"') for c in (m.group("options") or "").split(",") if c.strip()]
    value = (m.group("value") or '""').strip('"')
    return field_dict(key, label, "choice", value, choices)


def parse_prompt_field_structs(vec_content: str) -> list[dict]:
    """Parse `PromptField { ... }` entries from a struct-style fields vec."""
    fields: list[dict] = []
    idx = 0
    while True:
        brace = vec_content.find("{", idx)
        if brace == -1:
            break
        body, end = scan_balanced(vec_content, brace)
        idx = end
        key_m = re.search(r'key:\s*"([^"]+)"', body)
        if not key_m:
            continue
        label_m = re.search(r'label:\s*"([^"]*)"', body)
        kind_m = re.search(r"kind:\s*FieldKind::(\w+)", body)
        value_m = re.search(r'value:\s*(?:String::new\(\)|"([^"]*)")', body)
        kind_map = {"Text": "text", "Number": "number", "Bool": "bool", "Choice": "choice"}
        kind = kind_map.get(kind_m.group(1) if kind_m else "Text", "text")
        default: object = (value_m.group(1) or "") if value_m else ""
        if kind == "number" and default:
            try:
                default = int(str(default))
            except ValueError:
                pass
        choices: list[str] = []
        om = re.search(r"options:\s*vec!\[", body)
        if om:
            opts_content, _ = scan_balanced(body, body.index("[", om.start()))
            choices = re.findall(r'"([^"]*)"', opts_content)
        fields.append(
            field_dict(key_m.group(1), label_m.group(1) if label_m else "", kind, default, choices)
        )
    return fields


def parse_fields_vec(arg_text: str) -> list[dict]:
    """Parse a `vec![...]` fields argument (helper-call style)."""
    bracket = arg_text.find("[")
    if bracket == -1:
        return []
    content, _ = scan_balanced(arg_text, bracket)
    fields: list[dict] = []
    for part in split_top_level(content):
        field = parse_field_expr(" ".join(part.split()))
        if field is not None:
            fields.append(field)
    return fields


def parse_catalog_file(src: str) -> list[tuple[str, list[dict], bool, bool]]:
    """Yield (action_id, fields, requires_device, confirm) for one catalog file."""
    results: list[tuple[str, list[dict], bool, bool]] = []

    # Helper-constructor style: action("id", "label", vec![...], dev, confirm)
    action_id_re = re.compile(r"^[a-z][a-z0-9_.-]*$")
    for m in re.finditer(r"(?<![A-Za-z0-9_])action\(", src):
        args, _ = scan_balanced(src, m.end() - 1)
        parts = split_top_level(args)
        if len(parts) < 5:
            continue
        action_id = parts[0].strip().strip('"')
        # Skip helper fn definitions like `fn action(id: &str, ...)`. Only
        # string-literal first args are real action registrations.
        if not action_id_re.match(action_id) or not parts[0].strip().startswith('"'):
            continue
        fields = parse_fields_vec(parts[2])
        dev = parse_bool(parts[3].strip())
        confirm = parse_bool(parts[4].strip())
        results.append((action_id, fields, dev, confirm))

    # Struct style: ModuleAction { id, label, fields: vec![...], ... }
    for m in re.finditer(r"ModuleAction\s*\{", src):
        body, _ = scan_balanced(src, m.end() - 1)
        id_m = re.search(r'id:\s*"([^"]+)"', body)
        if not id_m:
            continue
        fields: list[dict] = []
        fm = re.search(r"fields:\s*vec!\[", body)
        if fm:
            vec_content, _ = scan_balanced(body, body.index("[", fm.start()))
            fields = parse_prompt_field_structs(vec_content)
        dev_m = re.search(r"requires_device:\s*(true|false)", body)
        confirm_m = re.search(r"confirm:\s*(true|false)", body)
        results.append(
            (
                id_m.group(1),
                fields,
                parse_bool(dev_m.group(1) if dev_m else "false"),
                parse_bool(confirm_m.group(1) if confirm_m else "false"),
            )
        )
    return results


def extract_required_map() -> dict[str, set[str]]:
    """AST-extract {action_id: {required keys}} from the handler modules."""
    required: dict[str, set[str]] = {}
    for path in sorted(ROOT.glob(HANDLER_GLOB)):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            for stmt in ast.walk(node):
                if not isinstance(stmt, ast.If):
                    continue
                test = stmt.test
                if not (
                    isinstance(test, ast.Compare)
                    and isinstance(test.left, ast.Name)
                    and test.left.id == "action"
                    and len(test.comparators) == 1
                    and isinstance(test.comparators[0], ast.Constant)
                ):
                    continue
                action_id = test.comparators[0].value
                keys = required.setdefault(action_id, set())
                for inner in ast.walk(stmt):
                    if isinstance(inner, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        continue
                    if (
                        isinstance(inner, ast.Call)
                        and isinstance(inner.func, ast.Name)
                        and inner.func.id == "_require"
                        and len(inner.args) == 2
                        and isinstance(inner.args[0], ast.Name)
                        and inner.args[0].id == "params"
                        and isinstance(inner.args[1], ast.Constant)
                    ):
                        keys.add(inner.args[1].value)
    return required


def builtin_script_choices() -> list[str]:
    """Choices for runtime.load_builtin_script's builtin_script field."""
    try:
        from dfs.modules.runtime.hooks import builtin_runtime_script_choices

        return sorted(builtin_runtime_script_choices())
    except Exception:
        return []


def build_specs() -> tuple[dict[str, list[dict]], dict[str, bool], dict[str, bool]]:
    """Parse the Rust catalogue and the engine handlers into the spec tables.

    Returns the per-action field specs, the device flags and the confirm flags.
    Split out of :func:`main` so a test can compare a fresh render against the
    committed file without shelling out to the script.
    """
    specs: dict[str, list[dict]] = {}
    device_flags: dict[str, bool] = {}
    confirm_flags: dict[str, bool] = {}

    for rs_path in sorted(CATALOG.glob("*.rs")):
        for action_id, fields, dev, confirm in parse_catalog_file(
            rs_path.read_text(encoding="utf-8")
        ):
            specs[action_id] = fields
            device_flags[action_id] = dev
            confirm_flags[action_id] = confirm

    required_map = extract_required_map()
    print(f"Rust specs: {len(specs)} actions; required map: {len(required_map)} actions")

    for action_id, keys in required_map.items():
        fields = specs.get(action_id)
        if fields is None:
            synthesized: list[dict] = []
            if "case_dir" in keys:
                synthesized.append(field_dict("case_dir", "Case directory", "text", "", []))
            for key in sorted(keys - {"case_dir"}):
                fallback = field_dict(key, key.replace("_", " ").title(), "text", "", [])
                synthesized.append(append_override(fallback, action_id))
            specs[action_id] = synthesized
            print(f"  synthesized (no Rust spec): {action_id} -> {[f['key'] for f in synthesized]}")
            fields = specs[action_id]
        by_key = {f["key"]: f for f in fields}
        # sorted() keeps appended-field order stable across runs: sets have
        # hash-randomized iteration order, which would make the generated
        # file flip field order between regenerations.
        for key in sorted(keys):
            field = by_key.get(key)
            if field is None:
                field = field_dict(key, key.replace("_", " ").title(), "text", "", [])
                field = append_override(field, action_id)
                fields.append(field)
                print(f"  appended engine-required key: {action_id}.{key}")
            if (
                key not in REQUIRED_EXCLUDE
                and (action_id, key) not in XOR_OPTIONAL
                and (action_id, key) not in CONDITIONAL_REQUIRED
            ):
                field["required"] = True

    # Curated overrides also back Rust-listed fields (the catalog carries no
    # per-field description), so a field the parser newly recovers keeps its
    # operator-facing label, kind, and help text instead of losing them to
    # the appended-field fallback.
    for action_id, fields in specs.items():
        for index, field in enumerate(fields):
            if (action_id, field["key"]) in APPENDED_FIELD_OVERRIDES:
                fields[index] = append_override(field, action_id)

    # Neutralize GUI-injected keys everywhere: the module window injects
    # serial/device/case_id/case_dir via params.setdefault, so a non-empty
    # form default would shadow the operator's active case/device context.
    for fields in specs.values():
        for field in fields:
            if field["key"] in REQUIRED_EXCLUDE:
                field["required"] = False
                if field["kind"] == "text":
                    field["default"] = ""

    # File-path fields: flip plain text inputs to the GUI's file-picker kind.
    for action_id, key in FILE_PATH_FIELDS:
        for field in specs.get(action_id, ()):
            if field["key"] == key:
                field["kind"] = "path"
                break

    return specs, device_flags, confirm_flags


def _fmt_field(f: dict) -> str:
    return (
        f"{{'key': {f['key']!r}, 'label': {f['label']!r}, 'kind': {f['kind']!r}, "
        f"'required': {f['required']!r}, 'default': {f['default']!r}, "
        f"'choices': {f['choices']!r}, 'description': {f['description']!r}, "
        f"'sensitive': {f['sensitive']!r}}}"
    )


def render(
    specs: dict[str, list[dict]],
    device_flags: dict[str, bool],
    confirm_flags: dict[str, bool],
) -> str:
    """Return the generated module's text, identical on every platform."""
    lines = [
        '"""Per-action field specs for the shared action catalog (generated).',
        "",
        "Ported from the Rust TUI catalog (dfs-tui/src/app/catalog/*.rs) with",
        "required-flags derived from the engine handlers' `_require(params, ...)`",
        "calls. Keys the GUI auto-injects (serial, device, case_id, case_dir) are",
        "never marked required, nor are XOR param groups (artifact_id | path).",
        "Regenerate with scripts/gen_field_specs.py.",
        "",
        "Fields appended for engine-required keys the Rust catalog does not list",
        "carry labels, kinds, descriptions, and sensitivity from the",
        "APPENDED_FIELD_OVERRIDES table in that script.",
        "",
        "ANY_OF_PARAM_GROUPS (hand-maintained) records the engine's either/or",
        "parameter rules: for each listed action, at least one key from at least",
        "one group must be provided. The GUI pre-validates these so the operator",
        "sees which inputs are needed before dispatching.",
        '"""',
        "",
        "from __future__ import annotations",
        "",
        "from typing import Any",
        "",
        "ACTION_FIELD_SPECS: dict[str, tuple[dict[str, Any], ...]] = {",
    ]
    for action_id in sorted(specs):
        lines.append(f"    {action_id!r}: (")
        for f in specs[action_id]:
            lines.append(f"        {_fmt_field(f)},")
        lines.append("    ),")
    lines += [
        "}",
        "",
        "ANY_OF_PARAM_GROUPS: dict[str, tuple[tuple[str, ...], ...]] = {",
        '    "case.artifact": (("artifact_id", "path"),),',
        '    "case.lineage": (("artifact_id", "path"),),',
        '    "forensics.import_aleapp": (("input_dir", "path"),),',
        '    "intelligence.virustotal": (("hash", "url", "domain", "ip"),),',
        '    "security.attack_surface": (("package", "apk", "artifacts"),),',
        "}",
        "",
        "ACTION_DEVICE_FLAGS: dict[str, bool] = " + repr(dict(sorted(device_flags.items()))),
        "",
        "ACTION_CONFIRM_FLAGS: dict[str, bool] = " + repr(dict(sorted(confirm_flags.items()))),
        "",
    ]
    return "\n".join(lines)


def load_generated(path: pathlib.Path):
    """Import a generated catalogue file and return the module."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("_action_field_specs_check", path)
    if spec is None or spec.loader is None:  # pragma: no cover - unreadable target
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def compare(
    specs: dict[str, list[dict]],
    device_flags: dict[str, bool],
    confirm_flags: dict[str, bool],
    path: pathlib.Path,
) -> list[str]:
    """Return how *path*'s contents differ from a fresh generation.

    The comparison is on the tables the file declares, not on its text: the
    committed file is ``ruff format``-ed output of :func:`render`, and a guard
    that compared raw text would fail on formatting while missing nothing about
    the fields. Formatting is already enforced by ``ruff format --check`` in the
    same CI job, so this one answers the question that matters — does the
    committed catalogue still describe the actions and fields the engine and the
    Rust catalogue actually have?
    """
    module = load_generated(path)
    if module is None:  # pragma: no cover - unreadable target
        return [f"could not read {path}"]

    committed_specs = {
        action_id: tuple(dict(field) for field in fields)
        for action_id, fields in module.ACTION_FIELD_SPECS.items()
    }
    expected_specs = {action_id: tuple(fields) for action_id, fields in specs.items()}

    problems: list[str] = []
    for action_id in sorted(set(expected_specs) | set(committed_specs)):
        if action_id not in committed_specs:
            problems.append(f"missing action: {action_id}")
        elif action_id not in expected_specs:
            problems.append(f"stale action: {action_id}")
        elif expected_specs[action_id] != committed_specs[action_id]:
            problems.append(f"field drift: {action_id}")

    for label, expected_flags, committed_flags in (
        ("device", device_flags, module.ACTION_DEVICE_FLAGS),
        ("confirm", confirm_flags, module.ACTION_CONFIRM_FLAGS),
    ):
        for action_id in sorted(set(expected_flags) | set(committed_flags)):
            if expected_flags.get(action_id) != committed_flags.get(action_id):
                problems.append(f"{label} flag drift: {action_id}")
    return problems


def main(argv: Sequence[str] | None = None) -> int:
    """Regenerate the catalogue, or verify it with ``--check``."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit non-zero when the file has drifted from a fresh generation",
    )
    parser.add_argument(
        "--out",
        type=pathlib.Path,
        default=OUT,
        help=f"target file (default: {OUT.relative_to(ROOT).as_posix()})",
    )
    args = parser.parse_args(argv)

    specs, device_flags, confirm_flags = build_specs()
    rendered = render(specs, device_flags, confirm_flags)
    field_count = sum(len(fields) for fields in specs.values())

    if args.check:
        if not args.out.exists():
            print(f"MISSING: {args.out} — run scripts/gen_field_specs.py")
            return 1
        problems = compare(specs, device_flags, confirm_flags, args.out)
        if not problems:
            print(f"{args.out.name} is up to date ({len(specs)} specs, {field_count} fields)")
            return 0
        for problem in problems[:20]:
            print(f"  {problem}")
        if len(problems) > 20:
            print(f"  … and {len(problems) - 20} more")
        print(
            f"DRIFT: {args.out} no longer matches the catalogue and the engine handlers. "
            "Regenerate it with scripts/gen_field_specs.py and commit the result "
            "(AGENTS.md rule 6)."
        )
        return 1

    # newline="\n" is load-bearing, not cosmetic: the default text mode
    # translates every line to os.linesep, which made this file CRLF on Windows
    # and LF elsewhere — so the byte-identical idempotency promised above was
    # false on the platform the GUI ships to.
    args.out.write_text(rendered, encoding="utf-8", newline="\n")
    print(f"wrote {args.out} ({len(specs)} specs, {field_count} fields)")

    if args.out.resolve() != OUT.resolve():
        return 0

    # Keep the generated file lint/format-clean so regeneration is
    # idempotent without a separate formatting step. An explicit timeout:
    # no unbounded child process (conductor/product.md).
    import subprocess

    fmt = subprocess.run(
        [sys.executable, "-m", "ruff", "format", str(args.out)],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    if fmt.returncode == 0:
        print("ruff format: applied")
    else:
        print("ruff format unavailable — run `ruff format` on the output manually")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
