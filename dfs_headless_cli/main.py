from __future__ import annotations

import dataclasses
import importlib
import pathlib
import signal
from types import FrameType
from typing import TYPE_CHECKING

import click

from dfs import branding
from dfs.core.cli_instrumentation import DfsGroup

if TYPE_CHECKING:
    from dfs.core.config import LoadedConfig


@dataclasses.dataclass(frozen=True)
class _LazyEntry:
    """Where a command lives, and the one line the root help shows for it."""

    module: str
    attribute: str
    short_help: str


#: Command groups, imported on first use rather than at module import.
#:
#: Importing every group here cost 1.6 s before Click could answer ``--version``:
#: each one pulls in the ADB client and the case store, which no command needs
#: to print a version string. ``short_help`` is carried here because Click renders
#: the root help by asking the group for every command object: answering that by
#: importing the module spent 1.7-2.0 s on a page that only lists names. Keep this
#: mapping as the single registration point so a new group cannot be loaded eagerly
#: by accident, and keep the text equal to the command's own (a test pins it).
_LAZY_COMMANDS: dict[str, _LazyEntry] = {
    "device": _LazyEntry(
        "dfs_headless_cli.device", "device", "ADB device management: list, connect, info, shell."
    ),
    "case": _LazyEntry(
        "dfs_headless_cli.case", "case_group", "Manage investigation case workspaces and manifests."
    ),
    "crack": _LazyEntry(
        "dfs_headless_cli.crack",
        "crack",
        "Crack and recover credentials (offline or from device).",
    ),
    "extract": _LazyEntry(
        "dfs_headless_cli.extract",
        "extract",
        "Extract high-value artifacts from a connected Android device.",
    ),
    "apk": _LazyEntry(
        "dfs_headless_cli.apk",
        "apk",
        "APK analysis: manifest parsing, permission scoring, static checks.",
    ),
    "analyze": _LazyEntry(
        "dfs_headless_cli.analyze", "analyze", "Analyze extracted artifacts and local evidence."
    ),
    "forensics": _LazyEntry(
        "dfs_headless_cli.forensics",
        "forensics",
        "Forensic workflows: snapshotting, SQLite analysis, timeline building.",
    ),
    "runtime": _LazyEntry(
        "dfs_headless_cli.runtime", "runtime", "Runtime instrumentation (Frida-based)."
    ),
    "report": _LazyEntry(
        "dfs_headless_cli.report", "report", "Generate reports (HTML/PDF/CSV/JSON)"
    ),
    "security": _LazyEntry(
        "dfs_headless_cli.security", "security", "Security assessment utilities."
    ),
    "intel": _LazyEntry(
        "dfs_headless_cli.intel", "intel", "Threat intelligence helpers (VT, IOC, CVE)."
    ),
    "ai": _LazyEntry(
        "dfs_headless_cli.ai", "ai", "AI/ML helpers for anomaly scoring and classification."
    ),
    "network": _LazyEntry("dfs_headless_cli.network", "network", "Network analysis helpers."),
    "crypto-wallet": _LazyEntry(
        "dfs_headless_cli.crypto_wallet", "crypto_wallet", "Crypto wallet forensics."
    ),
    "interactive": _LazyEntry("dfs_headless_cli.interactive", "interactive", ""),
    "completion": _LazyEntry("dfs_headless_cli.completion", "completion", ""),
    "health": _LazyEntry(
        "dfs_headless_cli.health", "health_cmd", "Run core environment health checks."
    ),
    "doctor": _LazyEntry(
        "dfs_headless_cli.health",
        "doctor_cmd",
        "Run extended dependency and configuration diagnostics.",
    ),
    "features": _LazyEntry(
        "dfs_headless_cli.features", "features_cmd", "Show the current dfs feature maturity matrix."
    ),
    "plugins": _LazyEntry(
        "dfs_headless_cli.plugins", "plugins_group", "Inspect externally discovered dfs plugins."
    ),
    "exploit": _LazyEntry(
        "dfs_headless_cli.exploit", "exploit", "Wireless device exploitation framework."
    ),
}


class _HelpEntry(click.Command):
    """Stands in for a command while the root help renders.

    Click asks the group for each command object so it can read the short help;
    this answers with the text from ``_LAZY_COMMANDS`` instead of importing the
    module that would have supplied it.
    """

    def __init__(self, name: str, short_help: str) -> None:
        super().__init__(name=name, short_help=short_help or None)


class _LazyGroup(DfsGroup):
    """A command group that imports its subcommands only when they are used.

    ``--version`` and ``--help`` on the root never run a subcommand, so they no
    longer pay for every command module in the tree: the help is rendered from
    the registration table, and only an actually invoked command is imported.
    """

    def list_commands(self, ctx: click.Context) -> list[str]:
        names = list(super().list_commands(ctx))
        names.extend(name for name in _LAZY_COMMANDS if name not in names)
        return names

    def get_command(self, ctx: click.Context, cmd_name: str) -> click.Command | None:
        command = super().get_command(ctx, cmd_name)
        if command is not None:
            return command
        entry = _LAZY_COMMANDS.get(cmd_name)
        if entry is None:
            return None
        return getattr(importlib.import_module(entry.module), entry.attribute)

    def get_help(self, ctx: click.Context) -> str:
        """Render the help from the table, so listing a command does not load it."""
        placeholders = {
            name: _HelpEntry(name, entry.short_help)
            for name, entry in _LAZY_COMMANDS.items()
            if name not in self.commands
        }
        if not placeholders:
            return super().get_help(ctx)
        self.commands.update(placeholders)
        try:
            return super().get_help(ctx)
        finally:
            # A placeholder left in ``commands`` would shadow the real command.
            for name in placeholders:
                self.commands.pop(name, None)


class AppContext:
    def __init__(self, loaded: LoadedConfig) -> None:
        # Imported here, not at module scope: ``--version`` must not pay for the
        # ADB client, the rate limiter or the case store.
        from dfs.core.adb import AdbClient
        from dfs.core.device import DeviceManager
        from dfs.core.logging import get_logger
        from dfs.core.rate_limiter import RateLimiter

        self.loaded = loaded
        self.log = get_logger()
        # Built from the loaded config rather than `get_rate_limiter()`, which caches
        # one process-wide bucket set from env vars: two AppContexts with different
        # config must not share buckets. See dfs/core/rate_limiter.py.
        self.rate_limiter = RateLimiter(
            per_device_limit=loaded.config.rate_limit_per_device,
            global_limit=loaded.config.rate_limit_global,
        )
        self.adb = AdbClient(
            adb_path=loaded.config.adb_path or "adb",
            rate_limiter=self.rate_limiter,
        )
        self.devices = DeviceManager(self.adb)


@click.group(
    context_settings={"help_option_names": ["-h", "--help"]},
    invoke_without_command=True,
    cls=_LazyGroup,
)
@click.option("--config", "config_path", type=click.Path(dir_okay=False, path_type=pathlib.Path))
@click.option(
    "--cli", "headless", is_flag=True, default=False, help="Run the Click CLI instead of the TUI."
)
@click.option("--headless", "headless", is_flag=True, default=False, help="Alias for --cli.")
@click.version_option(branding.version_string(), "--version", "-V", message="%(version)s")
@click.pass_context
def cli(ctx: click.Context, config_path: pathlib.Path | None, headless: bool) -> None:
    from dfs.core.config import LoadedConfig, load_config
    from dfs.core.logging import configure_logging, trace_context
    from dfs.core.plugin import import_submodules
    from dfs.modules.base import load_registered_modules

    if config_path:
        from dfs.core.config import _load_from_path

        loaded = LoadedConfig(config=_load_from_path(config_path), path=config_path)
    else:
        loaded = load_config()

    configure_logging(loaded.config)
    ctx.obj = AppContext(loaded)
    import_submodules("dfs.modules")
    load_registered_modules()

    # Wrap CLI execution with trace context after context is set up
    with trace_context("dfs_cli") as trace_id:
        ctx.obj.log.debug(
            "cli_start", trace_id=trace_id, config_path=str(config_path), headless=headless
        )

        def _handle_signal(signum: int, _frame: FrameType | None) -> None:
            ctx.obj.log.warning("signal_received", signal=signum, trace_id=trace_id)
            from dfs.core.cleanup import cleanup_all

            cleanup_all()
            ctx.exit(128 + int(signum))

        signal.signal(signal.SIGINT, _handle_signal)
        signal.signal(signal.SIGTERM, _handle_signal)

        if ctx.invoked_subcommand is None and not headless:
            try:
                from dfs import dfs_core
                from dfs.core.cleanup import register_terminal_cleanup
                from dfs_headless_cli.tui_callback import build_tui_callback
            except Exception as exc:
                raise click.ClickException(
                    "TUI unavailable: dfs_core extension not loaded"
                ) from exc

            # Register terminal cleanup callback for crash recovery
            def _restore_terminal() -> None:
                """Python-side terminal restoration as fallback."""
                try:
                    import subprocess

                    subprocess.run(["stty", "sane"], check=False, capture_output=True)
                except Exception:  # noqa: S110 — best-effort terminal restore
                    pass

            register_terminal_cleanup(_restore_terminal)

            # Launch TUI
            callback = build_tui_callback(ctx.obj)
            from dfs import dfs_core

            dfs_core.run_tui(callback, getattr(callback, "action_catalog_json", None))

        if ctx.invoked_subcommand is None:
            from rich.panel import Panel

            from dfs.core.output import console

            banner = "\n".join(
                [
                    branding.BANNER,
                    "",
                    branding.version_string(),
                    "",
                    f"Tip: run `{branding.CMD_INTERACTIVE}` for the classic menu UI.",
                ]
            )
            console.print(
                Panel.fit(banner, title=branding.APP_NAME, border_style=branding.COLORS["accent"])
            )


@click.command("actions", help="Inspect the shared CLI/TUI action catalog.")
@click.option(
    "--format",
    "out_format",
    type=click.Choice(["text", "json"], case_sensitive=False),
    default="text",
)
@click.option("--cli-only", is_flag=True, default=False, help="Show only Click-backed actions.")
@click.option("--include-hidden", is_flag=True, default=False, help="Include internal actions.")
def actions_cmd(out_format: str, cli_only: bool, include_hidden: bool) -> None:
    from dfs.core.output import console
    from dfs_headless_cli.actions import bind_click_commands
    from dfs_headless_cli.tui_callback import build_action_registry

    registry = bind_click_commands(build_action_registry(), cli)
    if out_format.lower() == "json":
        payload = (
            registry.cli_catalog_json(include_hidden=include_hidden)
            if cli_only
            else registry.catalog_json(include_hidden=include_hidden)
        )
        console.print_json(payload)
        return

    actions = (
        registry.cli_actions(include_hidden=include_hidden)
        if cli_only
        else tuple(action for action in registry.actions() if include_hidden or not action.hidden)
    )
    for action in actions:
        if action.cli is None:
            console.print(action.id)
            continue
        console.print(f"{action.id} -> {' '.join(action.cli.command_path)}")


# Every other group is registered through ``_LAZY_COMMANDS`` and imported on
# first use; ``actions`` is defined here and costs nothing.
cli.add_command(actions_cmd)
