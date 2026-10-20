from __future__ import annotations

import click


@click.command("completion")
@click.argument(
    "shell", type=click.Choice(["bash", "zsh", "fish", "pwsh", "powershell"], case_sensitive=False)
)
@click.option(
    "--command-name", default="dfs", help="Command name to register completion for (default: dfs)"
)
def completion(shell: str, command_name: str) -> None:
    from click.shell_completion import get_completion_class

    # Normalize shell name
    shell_lower = shell.lower()
    if shell_lower in ("pwsh", "powershell"):
        # Ensure click-pwsh is registered
        try:
            import click_pwsh

            click_pwsh.support_pwsh_shell_completion()
        except ImportError as exc:
            raise click.ClickException(
                "PowerShell completion requires click-pwsh. Install with: pip install click-pwsh"
            ) from exc
        shell_lower = "pwsh"

    ctx = click.get_current_context()
    root = ctx.find_root()
    # Use the provided command name for the completer (this is what gets registered)
    prog = command_name
    complete_var = f"_{command_name.replace('-', '_').replace(' ', '_').upper()}_COMPLETE"

    complete_cls = get_completion_class(shell_lower)
    if complete_cls is None:
        raise click.ClickException(f"Shell completion is not available for {shell}")
    completer = complete_cls(root.command, {}, prog, complete_var)
    click.echo(completer.source())
