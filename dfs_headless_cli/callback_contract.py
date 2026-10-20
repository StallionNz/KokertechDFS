from __future__ import annotations

import ast
import inspect
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CallbackDependency:
    """A callback namespace binding required by one registered action."""

    name: str
    provider: str


class CallbackDependencies(Mapping[str, CallbackDependency]):
    """Declarative callback dependency registry with mapping compatibility."""

    def __init__(self, providers: Mapping[str, str]) -> None:
        self._items = {
            name: CallbackDependency(name=name, provider=provider)
            for name, provider in providers.items()
        }

    def __getitem__(self, key: str) -> CallbackDependency:
        return self._items[key]

    def __iter__(self):
        return iter(self._items)

    def __len__(self) -> int:
        return len(self._items)


# The binding source is explicit and reviewable. Names are assigned to the
# callback module by build_tui_callback() from these providers.
CALLBACK_DEPENDENCIES = CallbackDependencies(
    {
        "_ok": "_tui_callback_helpers._ok",
        "_err": "_tui_callback_helpers._err",
        "_opt": "_tui_callback_helpers._opt",
        "_bool_param": "_tui_callback_helpers._bool_param",
        "_int_param": "_tui_callback_helpers._int_param",
        "_path_param": "_tui_callback_helpers._path_param",
        "_csv_list": "_tui_callback_helpers._csv_list",
        "_json_dict_param": "_tui_callback_helpers._json_dict_param",
        "_require": "_tui_callback_helpers._require",
        "_asdict": "_tui_callback_helpers._asdict",
        "_artifact_ref_from_params": "_tui_callback_helpers._artifact_ref_from_params",
        "_case_filter_kwargs": "_tui_callback_helpers._case_filter_kwargs",
        "_case_job_filter_kwargs": "_tui_callback_helpers._case_job_filter_kwargs",
        "_custody_evidence_items": "_tui_callback_helpers._custody_evidence_items",
        "_json_from_param": "_tui_callback_helpers._json_from_param",
        "_load_config_text": "_tui_callback_helpers._load_config_text",
        "_register_case_output": "_tui_callback_helpers._register_case_output",
        "_render_integrity_text": "_tui_callback_helpers._render_integrity_text",
        "_require_runtime_case_dir": "_tui_callback_helpers._require_runtime_case_dir",
        "_resolve_case_output": "_tui_callback_helpers._resolve_case_output",
        "_resolve_report_case_id": "_tui_callback_helpers._resolve_report_case_id",
        "_resolve_report_examiner": "_tui_callback_helpers._resolve_report_examiner",
        "_report_rows": "_tui_callback_helpers._report_rows",
        "_runtime_session_name": "_tui_callback_helpers._runtime_session_name",
        "_safe_name": "_tui_callback_helpers._safe_name",
        "_template_path": "_tui_callback_helpers._template_path",
    }
)


def required_callback_names(handlers: Iterable[Any]) -> frozenset[str]:
    names: set[str] = set()
    for handler in handlers:
        try:
            source = inspect.getsource(handler)
        except (OSError, TypeError):
            continue
        try:
            tree = ast.parse(inspect.cleandoc(source))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "cb"
            ):
                names.add(node.attr)
    return frozenset(names)


def validate_callback_contract(handlers: Iterable[Any], callback_module: Any) -> tuple[str, ...]:
    missing = sorted(
        name
        for name in required_callback_names(handlers)
        if not callable(getattr(callback_module, name, None))
    )
    return tuple(missing)


def validate_action_contracts(registry: Any, callback_module: Any) -> tuple[str, ...]:
    """Validate every registered action has a callable handler and dependencies."""
    errors: list[str] = []
    for action in registry.actions():
        if action.handler is None:
            errors.append(f"{action.id}: missing handler")
            continue
        try:
            source = inspect.getsource(action.handler)
        except (OSError, TypeError):
            continue
        names = required_callback_names((action.handler,))
        missing = sorted(
            name for name in names if not callable(getattr(callback_module, name, None))
        )
        errors.extend(f"{action.id}: missing callback {name}" for name in missing)
    return tuple(errors)
