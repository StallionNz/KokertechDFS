"""``dfs --help`` must not import the commands it is describing.

Click renders the root help by asking the group for every command object, and
the group answered by importing the command's module to read its short help. The
page only lists names, yet it paid for 21 modules — the ADB client, the case
store and the plugin loader among them — for 1.7-2.0 s.
"""

from __future__ import annotations

import importlib

import click
from click.testing import CliRunner

import dfs_headless_cli.main as main


def test_root_help_lists_every_command_without_importing_one(monkeypatch) -> None:
    imported: list[str] = []
    real_import_module = main.importlib.import_module

    def recording(name: str, package: str | None = None):
        imported.append(name)
        return real_import_module(name, package)

    monkeypatch.setattr(main.importlib, "import_module", recording)

    result = CliRunner().invoke(main.cli, ["--help"])

    assert result.exit_code == 0, result.output
    for name in main._LAZY_COMMANDS:
        assert name in result.output, f"{name} is missing from the rendered help"
    leaked = [name for name in imported if name.startswith("dfs_headless_cli.")]
    assert leaked == [], f"root help imported {leaked}"


def test_the_registration_table_describes_the_commands_it_names() -> None:
    """The table is what the help renders, so it must not drift from the code."""
    for name, entry in main._LAZY_COMMANDS.items():
        command = getattr(importlib.import_module(entry.module), entry.attribute)
        first_line = (command.help or "").strip().splitlines()
        expected = command.short_help or (first_line[0] if first_line else "")
        assert entry.short_help == expected, f"{name} ({entry.module})"


def test_a_command_still_dispatches_to_the_real_group() -> None:
    """Rendering help through the table must not change what runs."""
    command = main.cli.get_command(click.Context(main.cli), "case")

    assert isinstance(command, click.Group), type(command)
    assert command.name == "case"


def test_the_help_placeholders_do_not_survive_rendering() -> None:
    """A placeholder left in ``commands`` would shadow the real command."""
    CliRunner().invoke(main.cli, ["--help"])

    for name in main._LAZY_COMMANDS:
        assert name not in main.cli.commands, f"{name} left behind as a placeholder"
