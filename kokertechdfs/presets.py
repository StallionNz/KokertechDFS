"""Project presets for focused KokertechDFS workspaces.

A project preset is a named filter over the public action catalog.
When the operator switches presets (via the project picker), the
catalog is filtered to show only the modules relevant to that
workspace — e.g. "Device Forensics" shows credentials, extraction,
forensics, security, and runtime modules.

Key components:

- :class:`ProjectPreset` — a frozen dataclass with an id, name,
description, list of module ids, optional default case name, and
a ``filter_modules`` method.

- :data:`PROJECT_PRESETS` — the built-in preset tuple (Universal,
Device Forensics, APK Analysis, Network & Wireless, Case &
Reporting, Crypto & Wallet, Utilities / Core).

- :data:`UNIVERSAL_CATALOG` — the default preset showing all
public modules.

- :func:`get_preset` — look up a preset by id.

- :func:`filter_catalog` — return a shallow catalog copy filtered
by a preset.

Usage::

    from kokertechdfs.presets import get_preset, filter_catalog

    preset = get_preset("device-forensics")
    filtered = filter_catalog(full_catalog, preset)
    print(filtered["modules"])  # only device-forensics modules
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ProjectPreset:
    """A named filter over the public action catalog."""

    id: str
    name: str
    description: str
    module_ids: tuple[str, ...] = ()
    default_case_name: str | None = None
    universal: bool = False

    def filter_modules(self, modules: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        """Return public catalog modules selected by this preset."""
        if self.universal:
            return [module for module in modules if not module.get("hidden", False)]
        wanted = set(self.module_ids)
        return [
            module
            for module in modules
            if not module.get("hidden", False) and module.get("id") in wanted
        ]


UNIVERSAL_CATALOG = ProjectPreset(
    id="universal",
    name="Universal Catalog",
    description="All public modules in one case-neutral workspace.",
    universal=True,
)

PROJECT_PRESETS: tuple[ProjectPreset, ...] = (
    UNIVERSAL_CATALOG,
    ProjectPreset(
        id="device-forensics",
        name="Device Forensics",
        description="Extract, recover, and analyze artifacts from Android devices.",
        module_ids=("credentials", "extraction", "forensics", "security", "runtime"),
        default_case_name="Device Forensics Case",
    ),
    ProjectPreset(
        id="apk-analysis",
        name="APK & App Analysis",
        description="Unpack applications and run static or dynamic analysis.",
        module_ids=("apk", "analyze", "runtime", "security"),
        default_case_name="APK Analysis Case",
    ),
    ProjectPreset(
        id="network-wireless",
        name="Network & Wireless",
        description="Scan, capture, and investigate network and wireless activity.",
        module_ids=("network", "exploit", "crypto", "intelligence"),
        default_case_name="Network Investigation Case",
    ),
    ProjectPreset(
        id="case-reporting",
        name="Case & Reporting",
        description="Manage case records, enrich findings, and export reports.",
        module_ids=("case", "report", "intelligence", "ai"),
        default_case_name="Case Reporting Workspace",
    ),
    ProjectPreset(
        id="crypto-wallet",
        name="Crypto & Wallet",
        description="Review wallet artifacts and credential recovery evidence.",
        module_ids=("crypto", "credentials", "forensics"),
        default_case_name="Crypto Investigation Case",
    ),
    ProjectPreset(
        id="utilities-core",
        name="Utilities / Core",
        description="Diagnostics, plugins, health checks, and ad-hoc analysis.",
        module_ids=("core", "plugins", "analyze"),
        default_case_name=None,
    ),
)

PRESETS_BY_ID = {preset.id: preset for preset in PROJECT_PRESETS}


def get_preset(preset_id: str) -> ProjectPreset:
    """Return a preset by ID or raise a clear error."""
    try:
        return PRESETS_BY_ID[preset_id]
    except KeyError as exc:
        raise KeyError(f"Unknown project preset: {preset_id}") from exc


def filter_catalog(catalog: dict[str, Any], preset: ProjectPreset) -> dict[str, Any]:
    """Return a shallow catalog copy filtered by a project preset."""
    return {
        **catalog,
        "modules": preset.filter_modules(catalog.get("modules", [])),
    }
