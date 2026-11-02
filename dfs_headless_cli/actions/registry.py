from __future__ import annotations

import dis
import inspect
import json
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, cast

import click

from dfs.core.logging import get_logger
from dfs_headless_cli.action_capability_catalog import ACTION_CAPABILITIES
from dfs_headless_cli.action_field_specs import (
    ACTION_CONFIRM_FLAGS,
    ACTION_DEVICE_FLAGS,
    ACTION_FIELD_SPECS,
)

ActionFieldKind = Literal["text", "number", "bool", "choice", "path", "json"]
ActionHandler = Callable[[Any, str, dict[str, Any]], dict[str, Any] | None]
DEFAULT_HIDDEN_ACTION_IDS = frozenset(
    {"config.load", "config.save", "config.metrics", "export.result"}
)


class HandlerAdapter(Protocol):
    def __call__(
        self, app: Any, action: str, params: dict[str, Any], *, cb: Any
    ) -> dict[str, Any] | None: ...


@dataclass(frozen=True)
class ActionField:
    key: str
    label: str
    kind: ActionFieldKind
    required: bool = False
    default: object | None = None
    choices: tuple[str, ...] = ()
    cli_option: str | None = None
    #: Tri-state sensitivity annotation.
    #: ``True`` = field contains PII/credentials/device identifiers
    #: that must be redacted in demo mode and export provenance.
    #: ``False`` = field is safe to display and export freely.
    #: ``None`` = unannotated (default); treated as ``False`` by
    #: the GUI but flagged in field-inventory audits.
    sensitive: bool | None = None
    #: Operator-facing description (GUI tooltip); ``None`` = undocumented.
    description: str | None = None


CapabilityStatus = Literal[
    # Canonical claim vocabulary — the Rust catalogue's words, which the TUI,
    # `docs/MODULES_REFERENCE.md` and the GUI badge all read.
    "production-ready",
    "functional",
    "best-effort",
    "dependency-gated",
    # Execution-policy vocabulary.  Deliberately separate: the live-execution
    # gate (dfs.core.execution_policy) must be able to refuse "poc-only" or
    # "simulated" without changing what a module card claims about the product.
    "implemented-live",
    "dry-run-only",
    "simulated",
    "poc-only",
    "not-implemented",
]


@dataclass(frozen=True)
class CapabilityMetadata:
    status: CapabilityStatus = "implemented-live"
    requirements: str = ""
    notes: str = ""


@dataclass(frozen=True)
class CliBinding:
    command_path: tuple[str, ...]
    output_adapter: str | None = None


DEFAULT_CLI_BINDINGS: Mapping[str, CliBinding] = {
    "core.doctor": CliBinding(("doctor",), "health"),
    "core.features": CliBinding(("features",), "features"),
    "core.health": CliBinding(("health",), "health"),
    "device.connect": CliBinding(("device", "connect"), "message"),
    "device.info": CliBinding(("device", "info"), "device-info"),
    "device.list": CliBinding(("device", "list"), "device-list"),
    "plugins.list": CliBinding(("plugins", "list"), "plugins-list"),
}


@dataclass(frozen=True)
class ActionLog:
    level: str
    message: str


@dataclass(frozen=True)
class ActionResult:
    ok: bool
    message: str | None = None
    data: object | None = None
    error: str | None = None
    logs: tuple[ActionLog, ...] = ()
    job: object | None = None

    def to_bridge_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {"ok": self.ok}
        if self.message is not None:
            payload["message"] = self.message
        if self.error is not None:
            payload["error"] = self.error
        if self.data is not None:
            payload["data_json"] = json.dumps(self.data, default=str)
        if self.job is not None:
            payload["job_json"] = json.dumps(self.job, default=str)
        if self.logs:
            payload["logs"] = [log.__dict__ for log in self.logs]
        return payload


@dataclass(frozen=True)
class ActionDefinition:
    id: str
    module_id: str
    module_label: str
    label: str
    fields: tuple[ActionField, ...] = ()
    requires_device: bool = False
    confirm: bool = False
    hidden: bool = False
    description: str | None = None
    help_lines: tuple[str, ...] = ()
    recovery_hint: str | None = None
    capability: CapabilityMetadata | None = None
    cli: CliBinding | None = None
    handler: ActionHandler | None = field(default=None, compare=False, repr=False)

    def catalog_payload(self) -> dict[str, object]:
        return {
            "id": self.id,
            "module_id": self.module_id,
            "module_label": self.module_label,
            "label": self.label,
            "fields": [
                {
                    "key": field.key,
                    "label": field.label,
                    "kind": field.kind,
                    "required": field.required,
                    "default": field.default,
                    "choices": list(field.choices),
                    "cli_option": field.cli_option,
                    "sensitive": field.sensitive,
                    "description": field.description,
                }
                for field in self.fields
            ],
            "requires_device": self.requires_device,
            "confirm": self.confirm,
            "hidden": self.hidden,
            "description": self.description,
            "help_lines": list(self.help_lines),
            "recovery_hint": self.recovery_hint,
            "capability": self.capability.__dict__ if self.capability else None,
        }

    def cli_payload(self) -> dict[str, object]:
        payload = self.catalog_payload()
        payload["cli"] = (
            {
                "command_path": list(self.cli.command_path),
                "output_adapter": self.cli.output_adapter,
            }
            if self.cli
            else None
        )
        return payload


class ActionRegistry:
    def __init__(self) -> None:
        self._actions: dict[str, ActionDefinition] = {}

    def register(self, definition: ActionDefinition) -> None:
        self._register(definition, require_handler=True)

    def register_metadata(self, definition: ActionDefinition) -> None:
        self._register(definition, require_handler=False)

    def _register(self, definition: ActionDefinition, *, require_handler: bool) -> None:
        if definition.id in self._actions:
            raise ValueError(f"Duplicate action registration: {definition.id}")
        if require_handler and definition.handler is None:
            raise ValueError(f"Action {definition.id} has no handler")
        self._actions[definition.id] = definition

    def register_handler_group(
        self,
        handler: HandlerAdapter,
        *,
        module_label: str | None = None,
        cb: Any,
        hidden: Iterable[str] = (),
    ) -> None:
        hidden_ids = set(hidden)
        for action_id in _extract_handler_action_ids(handler):
            module_id, _, slug = action_id.partition(".")
            # Attach the generated per-action field spec so GUI forms can
            # render parameter inputs (and required-field validation)
            # instead of an empty form. Keys the GUI auto-injects
            # (serial/device/case_id/case_dir) are never marked required.
            spec = ACTION_FIELD_SPECS.get(action_id, ())
            self.register(
                ActionDefinition(
                    id=action_id,
                    module_id=module_id,
                    module_label=module_label or module_id.replace("_", " ").title(),
                    label=slug.replace("_", " ").replace(".", " ").title() or action_id,
                    fields=tuple(
                        _annotate_sensitivity(ActionField(**field_spec), action_id)
                        for field_spec in spec
                    ),
                    requires_device=ACTION_DEVICE_FLAGS.get(action_id, False),
                    confirm=ACTION_CONFIRM_FLAGS.get(action_id, False),
                    hidden=action_id in hidden_ids,
                    capability=_capability_for_action(action_id),
                    cli=_cli_binding_for_action(action_id),
                    handler=_adapter(handler, cb),
                )
            )

    def get(self, action_id: str) -> ActionDefinition | None:
        return self._actions.get(action_id)

    def actions(self) -> tuple[ActionDefinition, ...]:
        return tuple(self._actions.values())

    def cli_actions(self, *, include_hidden: bool = False) -> tuple[ActionDefinition, ...]:
        return tuple(
            action
            for action in self.actions()
            if action.cli is not None and (include_hidden or not action.hidden)
        )

    def get_by_cli_path(self, command_path: Iterable[str]) -> ActionDefinition | None:
        normalized = tuple(command_path)
        for action in self.actions():
            if action.cli is not None and action.cli.command_path == normalized:
                return action
        return None

    def dispatch(self, app: Any, action_id: str, params: Mapping[str, Any]) -> dict[str, Any]:
        definition = self.get(action_id)
        if definition is None or definition.handler is None:
            return ActionResult(ok=False, error=f"Unsupported action: {action_id}").to_bridge_dict()

        # The single authorization choke point. Every surface reaches an action
        # through here (the Click group has its own gate for its own commands), so
        # the gate lives here rather than in each handler: it was in the handlers,
        # and the GUI/TUI path therefore ran exploitation with no lab-mode check
        # and no audit record while the catalogue claimed otherwise.
        if action_id.startswith("exploit."):
            return self._dispatch_exploit(definition, app, action_id, params)

        result = definition.handler(app, action_id, dict(params))
        if result is None:
            return ActionResult(ok=False, error=f"Unsupported action: {action_id}").to_bridge_dict()
        return result

    def _dispatch_exploit(
        self,
        definition: ActionDefinition,
        app: Any,
        action_id: str,
        params: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Dispatch an ``exploit.*`` action through the authorization gate."""
        # Imported here rather than at module import: the registry is loaded by
        # every surface at startup, and only an exploit dispatch needs the policy.
        from dfs.modules.exploitation.action_policy import (
            authorize_exploit_action,
            record_exploit_outcome,
            record_exploit_refusal,
        )

        refusal = authorize_exploit_action(action_id, params)
        if refusal is not None:
            # "Was refused" is the event the trail exists for, and it used to be
            # recorded nowhere: the return below ran before any record. The refusal
            # stands even if the trail cannot be written, so a failure is logged
            # rather than turned into a crash on every surface's dispatch path.
            try:
                record_exploit_refusal(action_id, params, refusal)
            except Exception:
                get_logger().warning(
                    "exploit_refusal_not_recorded", action_id=action_id, exc_info=True
                )
            return ActionResult(ok=False, error=refusal).to_bridge_dict()

        handler = definition.handler
        assert handler is not None  # checked by dispatch before delegating
        result = handler(app, action_id, dict(params))
        if result is None:
            return ActionResult(ok=False, error=f"Unsupported action: {action_id}").to_bridge_dict()
        record_exploit_outcome(action_id, params, result)
        return result

    def catalog(self, *, include_hidden: bool = False) -> dict[str, object]:
        modules: dict[str, dict[str, object]] = {}
        for action in self.actions():
            if action.hidden and not include_hidden:
                continue
            module = modules.setdefault(
                action.module_id,
                {
                    "id": action.module_id,
                    "label": action.module_label,
                    "actions": [],
                },
            )
            cast(list[dict[str, object]], module["actions"]).append(action.catalog_payload())
        return {"modules": list(modules.values())}

    def catalog_json(self, *, include_hidden: bool = False) -> str:
        return json.dumps(self.catalog(include_hidden=include_hidden), sort_keys=True)

    def cli_catalog(self, *, include_hidden: bool = False) -> dict[str, object]:
        return {
            "actions": [
                action.cli_payload() for action in self.cli_actions(include_hidden=include_hidden)
            ]
        }

    def cli_catalog_json(self, *, include_hidden: bool = False) -> str:
        return json.dumps(self.cli_catalog(include_hidden=include_hidden), sort_keys=True)


def _extract_handler_action_ids(handler: HandlerAdapter) -> list[str]:
    """Discover action IDs from source or, in frozen builds, from bytecode.

    PyInstaller archives do not expose source files to ``inspect.getsource``,
    so frozen builds fall back to bytecode analysis: every ``==`` comparison
    between the handler's *action* parameter and a string constant is an
    action dispatch, mirroring the source regex without needing the file.
    """
    try:
        source = inspect.getsource(handler)
    except (OSError, TypeError):
        return _action_ids_from_bytecode(getattr(handler, "__code__", None))
    return sorted(dict.fromkeys(re.findall(r'action\s*==\s*"([^"]+)"', source)))


_ACTION_ID_RE = re.compile(r"[a-z][a-z0-9_-]*\.[a-z][a-z0-9_.-]*")

# Opcodes that push the action parameter onto the stack.  ``LOAD_FAST_BORROW``
# only exists on CPython 3.14+; the others cover older interpreters.
_NAME_LOAD_OPS = frozenset({"LOAD_FAST", "LOAD_FAST_BORROW", "LOAD_DEREF", "LOAD_NAME"})


def _compare_op_is_eq(instruction: dis.Instruction) -> bool:
    """Return True for ``==`` comparisons across bytecode versions.

    CPython >= 3.12 exposes the operator text in ``argval``; older versions
    carry a small integer index into ``dis.cmp_op``.
    """
    if isinstance(instruction.argval, str):
        return instruction.argval == "=="
    if not isinstance(instruction.arg, int):
        return False
    try:
        return dis.cmp_op[instruction.arg] == "=="
    except IndexError:
        return False


def _action_ids_from_bytecode(code: Any) -> list[str]:
    """Extract action IDs compared against the *action* parameter.

    Walks *code* and all nested code objects, collecting string constants
    that take part in an ``==`` comparison with the handler's action
    parameter (first positional argument, conventionally named ``action``).

    The historical fallback scanned *all* string constants in the code
    object, which also matched default output filenames (``export.json``,
    ``case_manifest.json``, ...) and registered them as phantom actions with
    no handler — visible in the GUI as an Export module whose every action
    failed with "Unsupported action".  Comparing operands, exactly like the
    source regex does, eliminates those false positives.
    """
    if code is None:
        return []
    try:
        instructions = list(dis.get_instructions(code))
    except (TypeError, ValueError):
        return []

    varnames = getattr(code, "co_varnames", ())
    action_names = {name for name in varnames[:2] if isinstance(name, str)}
    action_names.add("action")

    ids: list[str] = []
    for index, instruction in enumerate(instructions):
        if index < 2 or instruction.opname != "COMPARE_OP":
            continue
        if not _compare_op_is_eq(instruction):
            continue
        for first, second in (
            (instructions[index - 2], instructions[index - 1]),
            (instructions[index - 1], instructions[index - 2]),
        ):
            if (
                first.opname in _NAME_LOAD_OPS
                and first.argval in action_names
                and second.opname == "LOAD_CONST"
                and isinstance(second.argval, str)
                and _ACTION_ID_RE.fullmatch(second.argval)
            ):
                ids.append(second.argval)
                break

    nested = [
        _action_ids_from_bytecode(constant)
        for constant in getattr(code, "co_consts", ())
        if hasattr(constant, "co_consts")
    ]
    return sorted(dict.fromkeys([*ids, *(i for sub in nested for i in sub)]))


def _adapter(handler: HandlerAdapter, cb: Any) -> ActionHandler:
    def call(app: Any, action: str, params: dict[str, Any]) -> dict[str, Any] | None:
        return handler(app, action, params, cb=cb)

    return call


def _capability_for_action(action_id: str) -> CapabilityMetadata | None:
    # The claim comes from the shared catalogue — one table for the TUI, the
    # docs, `dfs features` and this GUI.  It is regenerated from the Rust
    # catalogue, so a status cannot be written for one surface only.
    claim = ACTION_CAPABILITIES.get(action_id)
    if claim is not None:
        return CapabilityMetadata(
            status=cast(CapabilityStatus, claim["status"]),
            requirements=claim.get("requirements", ""),
            notes=claim.get("notes", ""),
        )
    # The Rust catalogue has no exploit rows; the execution-policy claim for
    # those actions is derived here and checked by the live-execution gate.
    if not action_id.startswith("exploit."):
        return None
    # Without a catalogue row nothing has established that an action is live-
    # capable, so the claim must be the weakest one that is still true of a
    # handler that exists: "poc-only".  The marker substrings below can only
    # lower a claim, never raise one — the previous default of
    # "implemented-live" advertised unproven code as ready, and the scan-prefix
    # rewrite demoted ``exploit.scan.zeroclick`` out of its own class.  Only the
    # catalogue can promote an action above this.
    marked_poc = any(part in action_id for part in (".zeroclick", ".chain.", ".run."))
    status: CapabilityStatus
    if action_id.startswith("exploit.scan.") and not marked_poc:
        # Scanners depend on a matching capability being present on the target.
        status = "dependency-gated"
    else:
        status = "poc-only"
    return CapabilityMetadata(
        status=status,
        requirements="Explicit case scope, target scope, lab mode, and operator confirmation.",
        notes="Exploit actions are policy-gated and audited before live execution.",
    )


def _cli_binding_for_action(action_id: str) -> CliBinding | None:
    return DEFAULT_CLI_BINDINGS.get(action_id)


def bind_click_commands(registry: ActionRegistry, root: click.Group) -> ActionRegistry:
    """Add metadata-only action definitions for every concrete Click command.

    These definitions are intentionally CLI-only. They make Click's public command
    surface visible in the shared action catalog without teaching the TUI to
    dispatch arbitrary Click callbacks.
    """
    existing_paths = {
        action.cli.command_path
        for action in registry.cli_actions(include_hidden=True)
        if action.cli is not None
    }
    for command_path, command in _iter_click_commands(root):
        if command_path in existing_paths:
            continue
        # Build the action ID for sensitivity lookups.
        action_id_for_sensitivity = "cli." + ".".join(command_path)
        # Also check the real action ID (without cli. prefix) for
        # sensitivity annotations defined in SENSITIVE_FIELDS.
        real_action_id = ".".join(command_path)
        registry.register_metadata(
            ActionDefinition(
                id=action_id_for_sensitivity,
                module_id=command_path[0],
                module_label=command_path[0].replace("-", " ").title(),
                label=(command.name or command_path[-1]).replace("-", " ").title(),
                fields=tuple(
                    _annotate_sensitivity(_field_from_click_param(param), real_action_id)
                    for param in command.params
                ),
                hidden=command.hidden,
                description=command.short_help or command.help,
                cli=CliBinding(command_path),
                handler=None,
            )
        )
        existing_paths.add(command_path)
    return registry


def _iter_click_commands(
    command: click.Command, prefix: tuple[str, ...] = ()
) -> Iterable[tuple[tuple[str, ...], click.Command]]:
    """Walk the Click tree, resolving subcommands through the group API.

    ``command.commands`` is not enough: the root group registers its command
    groups lazily (so ``--version`` does not import the whole tree), so a child
    only exists in the dict after ``get_command`` has imported it.
    """
    if isinstance(command, click.Group):
        ctx = click.Context(command)
        for name in command.list_commands(ctx):
            child = command.get_command(ctx, name)
            if child is None:
                continue
            yield from _iter_click_commands(child, (*prefix, name))
        return
    if prefix:
        yield prefix, command


# -----------------------------------------------------------------------
# Field sensitivity annotations
# -----------------------------------------------------------------------
#
# Tri-state sensitivity for catalog fields:
#   True  = PII / credentials / device identifiers — redact in demo exports
#   False = safe to display and export freely
#   None  = unannotated (default); treated as False by the GUI but flagged
#           in field-inventory audits
#
# To annotate a field, add a (action_id, field_key) entry here.  The
# annotation is applied in ``_field_from_click_param`` via the
# ``_apply_sensitivity`` wrapper.
# -----------------------------------------------------------------------

# Generic sensitive field keys — any action with these key names
# is annotated sensitive regardless of the action ID.
_GENERIC_SENSITIVE_KEYS: set[str] = {
    "serial",
    "target",
    "device",
}

# Per-action overrides for keys that are NOT generic (e.g. paths that
# contain evidence, hostnames, etc.).
_SENSITIVE_OVERRIDES: dict[tuple[str, str], bool] = {
    # Evidence file paths
    ("forensics.import_aleapp", "aleapp_output"): True,
    ("forensics.timeline", "output"): True,
    # Network captures
    ("network.capture", "pcap_file"): True,
    # Intel API keys
    ("intel.virustotal", "api_key"): True,
    ("intel.taxii", "username"): True,
    ("intel.taxii", "password"): True,
}


# CLI command names use dashes; action IDs use dots.
# Build the full SENSITIVE_FIELDS map by combining generic + overrides.
def _build_sensitive_fields() -> dict[tuple[str, str], bool]:
    result: dict[tuple[str, str], bool] = dict(_SENSITIVE_OVERRIDES)
    # Apply generic keys to all known action prefixes that touch devices
    _DEVICE_PREFIXES = (
        "device.",
        "credentials.",
        "crack.",
        "extract.",
        "exploit.",
        "network.",
        "security.",
        "forensics.",
        "apk.",
        "analyze.",
        "runtime.",
        "report.",
        "intel.",
        "ai.",
        "crypto-wallet.",
    )
    # Generic sensitive keys are applied lazily via _annotate_sensitivity
    return result


SENSITIVE_FIELDS: dict[tuple[str, str], bool] = _build_sensitive_fields()


def _annotate_sensitivity(field: ActionField, action_id: str) -> ActionField:
    """Return a copy of *field* with the sensitivity annotation applied.

    Checks three sources in order:
    1. Per-action overrides in ``SENSITIVE_FIELDS`` (exact and cli.-prefixed)
    2. Generic sensitive keys in ``_GENERIC_SENSITIVE_KEYS``
    """
    # 1. Per-action override (exact action_id)
    key = (action_id, field.key)
    if key in SENSITIVE_FIELDS:
        return ActionField(
            key=field.key,
            label=field.label,
            kind=field.kind,
            required=field.required,
            default=field.default,
            choices=field.choices,
            cli_option=field.cli_option,
            sensitive=SENSITIVE_FIELDS[key],
            description=field.description,
        )
    # 2. Per-action override (cli.-prefixed)
    cli_key = (f"cli.{action_id}", field.key)
    if cli_key in SENSITIVE_FIELDS:
        return ActionField(
            key=field.key,
            label=field.label,
            kind=field.kind,
            required=field.required,
            default=field.default,
            choices=field.choices,
            cli_option=field.cli_option,
            sensitive=SENSITIVE_FIELDS[cli_key],
            description=field.description,
        )
    # 3. Generic sensitive key (e.g. "serial", "target", "device")
    if field.key in _GENERIC_SENSITIVE_KEYS:
        return ActionField(
            key=field.key,
            label=field.label,
            kind=field.kind,
            required=field.required,
            default=field.default,
            choices=field.choices,
            cli_option=field.cli_option,
            sensitive=True,
            description=field.description,
        )
    return field


def _field_from_click_param(param: click.Parameter) -> ActionField:
    choices: tuple[str, ...] = ()
    kind: ActionFieldKind = "text"
    if isinstance(param.type, click.Choice):
        kind = "choice"
        choices = tuple(str(choice) for choice in param.type.choices)
    elif isinstance(param.type, click.Path):
        kind = "path"
    elif isinstance(
        param.type,
        (
            click.types.IntParamType,
            click.types.FloatParamType,
            click.types.IntRange,
            click.types.FloatRange,
        ),
    ):
        kind = "number"
    if isinstance(param, click.Option) and param.is_bool_flag:
        kind = "bool"

    default = param.default
    if callable(default) or not isinstance(
        default, (str, int, float, bool, list, tuple, dict, type(None))
    ):
        default = None
    cli_option = None
    if isinstance(param, click.Option):
        cli_option = next((opt for opt in reversed(param.opts) if opt.startswith("--")), None)
        cli_option = cli_option or (param.opts[-1] if param.opts else None)

    return ActionField(
        key=param.name or "value",
        label=(param.name or "value").replace("_", " ").title(),
        kind=kind,
        required=bool(param.required),
        default=default,
        choices=choices,
        cli_option=cli_option,
    )


def build_default_registry(handlers: Iterable[HandlerAdapter], *, cb: Any) -> ActionRegistry:
    registry = ActionRegistry()
    for handler in handlers:
        registry.register_handler_group(handler, cb=cb, hidden=DEFAULT_HIDDEN_ACTION_IDS)
    return registry


def catalog_json(registry: ActionRegistry) -> str:
    return registry.catalog_json()


def cli_catalog_json(registry: ActionRegistry) -> str:
    return registry.cli_catalog_json()
