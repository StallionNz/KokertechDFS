from __future__ import annotations

import pathlib
import signal
from types import FrameType

import click
from rich.panel import Panel

from dfs import branding
from dfs.core.adb import AdbClient
from dfs.core.cli_instrumentation import DfsGroup
from dfs.core.config import LoadedConfig, load_config
from dfs.core.device import DeviceManager
from dfs.core.logging import configure_logging, get_logger, trace_context
from dfs.core.output import console
from dfs.core.plugin import import_submodules
from dfs.core.rate_limiter import RateLimiter
from dfs.modules.base import load_registered_modules
from dfs_headless_cli.ai import ai
from dfs_headless_cli.analyze import analyze
from dfs_headless_cli.apk import apk
from dfs_headless_cli.case import case_group
from dfs_headless_cli.completion import completion
from dfs_headless_cli.crack import crack
from dfs_headless_cli.crypto_wallet import crypto_wallet
from dfs_headless_cli.device import device
from dfs_headless_cli.exploit import exploit
from dfs_headless_cli.extract import extract
from dfs_headless_cli.features import features_cmd
from dfs_headless_cli.forensics import forensics
from dfs_headless_cli.health import doctor_cmd, health_cmd
from dfs_headless_cli.intel import intel
from dfs_headless_cli.interactive import interactive
from dfs_headless_cli.network import network
from dfs_headless_cli.plugins import plugins_group
from dfs_headless_cli.report import report
from dfs_headless_cli.runtime import runtime
from dfs_headless_cli.security import security


class AppContext:
    def __init__(self, loaded: LoadedConfig) -> None:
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
    cls=DfsGroup,
)
@click.option("--config", "config_path", type=click.Path(dir_okay=False, path_type=pathlib.Path))
@click.option(
    "--cli", "headless", is_flag=True, default=False, help="Run the Click CLI instead of the TUI."
)
@click.option("--headless", "headless", is_flag=True, default=False, help="Alias for --cli.")
@click.version_option(branding.version_string(), "--version", "-V", message="%(version)s")
@click.pass_context
def cli(ctx: click.Context, config_path: pathlib.Path | None, headless: bool) -> None:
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


cli.add_command(device)
cli.add_command(case_group)
cli.add_command(crack)
cli.add_command(extract)
cli.add_command(apk)
cli.add_command(analyze)
cli.add_command(forensics)
cli.add_command(runtime)
cli.add_command(report)
cli.add_command(security)
cli.add_command(intel)
cli.add_command(ai)
cli.add_command(network)
cli.add_command(crypto_wallet)
cli.add_command(interactive)
cli.add_command(completion)
cli.add_command(health_cmd)
cli.add_command(doctor_cmd)
cli.add_command(features_cmd)
cli.add_command(plugins_group)
cli.add_command(exploit)
cli.add_command(actions_cmd)
