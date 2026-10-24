"""Quoting for device-side shell commands, including the second level ``su`` adds.

Two shells parse every command this tool sends: the examined device's shell (what
``adb shell`` hands the string to) and, for ``su -c``, the shell ``su`` starts
with the command it was given. A value is safe only when it is quoted for the
level it lands in.

The bug this module replaces read ``f'su -c "cp {quote(a)} {quote(b)}"'``: the
single quotes are stripped by the outer shell before ``su`` ever sees them, so a
path containing ``"`` ends the outer string and the remainder is parsed as shell
by root on the evidence device. The rule here is therefore: quote each operand
for the inner shell, then quote the whole script for the outer one.
"""

from __future__ import annotations

import shlex
from collections.abc import Sequence


def shell_quote(value: str) -> str:
    """Quote *value* for one POSIX shell parse (the device's ``sh``)."""
    return shlex.quote(value)


def su_shell(script: str) -> str:
    """Wrap a shell *script* for ``su -c``, quoted for the outer shell.

    *script* must already be built from :func:`shell_quote`d pieces; this adds
    the second level so the outer shell hands ``su`` exactly one argument.
    """
    return f"su -c {shlex.quote(script)}"


def su_argv(argv: Sequence[str]) -> str:
    """Run *argv* as root, with no shell metacharacters reaching either level."""
    return su_shell(" ".join(shell_quote(arg) for arg in argv))


def su_cp_command(remote: str, target: str) -> str:
    """Copy *remote* to *target* as root, ignoring the copy's own errors."""
    return su_shell(f"cp -- {shell_quote(remote)} {shell_quote(target)} 2>/dev/null")


def su_copy_command(remote: str, target: str) -> str:
    """Copy *remote* to *target* as root, falling back to a redirect of ``cat``."""
    cp = f"cp -- {shell_quote(remote)} {shell_quote(target)} 2>/dev/null"
    cat = f"cat {shell_quote(remote)} > {shell_quote(target)} 2>/dev/null"
    return su_shell(f"{cp} || {cat}")


def su_remove_command(path: str) -> str:
    """Remove *path* as root, ignoring a missing file."""
    return su_shell(f"rm -f {shell_quote(path)} 2>/dev/null")
