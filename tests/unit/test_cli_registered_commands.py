from __future__ import annotations

import click
from click.testing import CliRunner

from dfs_headless_cli.actions import bind_click_commands, build_default_registry
from dfs_headless_cli.main import cli
from dfs_headless_cli.tui_callback import _HANDLERS


def _public_leaf_paths(
    command: click.Command, prefix: tuple[str, ...] = ()
) -> list[tuple[str, ...]]:
    if isinstance(command, click.Group):
        # Resolve through the group API: the root registers its groups lazily,
        # so ``command.commands`` is empty until each one is asked for.
        ctx = click.Context(command)
        paths: list[tuple[str, ...]] = []
        for name in command.list_commands(ctx):
            child = command.get_command(ctx, name)
            if child is None or child.hidden:
                continue
            paths.extend(_public_leaf_paths(child, (*prefix, name)))
        return paths
    return [prefix] if prefix else []


def test_every_registered_public_command_has_help_smoke() -> None:
    runner = CliRunner()
    registry = bind_click_commands(build_default_registry(_HANDLERS, cb=object()), cli)
    catalog_paths = {
        tuple(action["cli"]["command_path"])
        for action in registry.cli_catalog()["actions"]
        if action.get("cli") is not None
    }
    command_paths = _public_leaf_paths(cli)

    assert command_paths
    assert set(command_paths) <= catalog_paths
    for command_path in command_paths:
        result = runner.invoke(cli, [*command_path, "--help"])
        assert result.exit_code == 0, f"{' '.join(command_path)}: {result.output}"
