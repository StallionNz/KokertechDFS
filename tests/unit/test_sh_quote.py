"""The ``su -c`` wrapper is a second shell parse, so quoting has two levels.

The previous helper returned a single-quoted string and every caller embedded it
in ``su -c "cp …"``. The single quotes are stripped by the device shell before
``su`` runs, so a path containing a double quote ended the wrapper and the rest
was parsed as shell by root on the evidence device.

Every test whose name contains ``wrapper`` is the acceptance check for that
finding: ``pytest tests/unit/test_sh_quote.py -k wrapper``.
"""

from __future__ import annotations

import pathlib
import re
import shlex

import pytest

from dfs.core.shell import (
    shell_quote,
    su_argv,
    su_copy_command,
    su_cp_command,
    su_remove_command,
    su_shell,
)

HOSTILE = 'evidence/with"quote/$(id)'


def _outer_shell(argv: list[str]) -> list[str]:
    """What the device shell parses before it invokes ``su``."""
    return shlex.split(argv[0])


def test_the_copy_wrapper_survives_a_double_quote_and_command_substitution() -> None:
    command = su_cp_command(HOSTILE, "/sdcard/dfs-tmp")

    outer = _outer_shell([command])
    assert outer[:2] == ["su", "-c"]
    # The redirect is a separate token; the point is that the hostile path is one
    # argument, not that the command has no redirection.
    assert shlex.split(outer[2])[:4] == ["cp", "--", HOSTILE, "/sdcard/dfs-tmp"]


def test_the_cat_fallback_inside_the_wrapper_is_quoted_at_both_levels() -> None:
    command = su_copy_command(HOSTILE, "/sdcard/dfs-tmp")

    outer = _outer_shell([command])
    inner = shlex.split(outer[2])

    assert inner == [
        "cp",
        "--",
        HOSTILE,
        "/sdcard/dfs-tmp",
        "2>/dev/null",
        "||",
        "cat",
        HOSTILE,
        ">",
        "/sdcard/dfs-tmp",
        "2>/dev/null",
    ]


def test_the_wrapper_hands_su_exactly_one_script_argument() -> None:
    """The second parse only sees ``-c``'s single argument, which is the whole point."""
    outer = shlex.split(su_shell("cp -- 'a b' 'c d'"))

    assert outer == ["su", "-c", "cp -- 'a b' 'c d'"]


def test_removal_and_argument_forms_stay_one_argument_each() -> None:
    removal = shlex.split(_outer_shell([su_remove_command(HOSTILE)])[2])
    assert removal[:3] == ["rm", "-f", HOSTILE]

    script = shlex.split(_outer_shell([su_argv(["cp", HOSTILE, "/sdcard/x"])])[2])
    assert script == ["cp", HOSTILE, "/sdcard/x"]


def test_a_script_built_from_quoted_pieces_keeps_its_operators() -> None:
    script = f'for p in {shell_quote(HOSTILE)}; do [ -f "$p" ] && echo "$p"; done'

    outer = _outer_shell([su_shell(script)])

    assert outer[0:2] == ["su", "-c"]
    assert outer[2] == script


def test_every_call_site_uses_the_one_wrapper_helper() -> None:
    """All five sites that copy a device file as root go through ``dfs.core.shell``."""
    from dfs.core import shell
    from dfs.modules.apk import device_pull
    from dfs.modules.credentials import _passkey_exports, fido2
    from dfs.modules.extraction import _browser_common, messaging
    from dfs.modules.extraction.browser import _sh_quote as browser_quote

    assert _passkey_exports.sh_quote is shell.shell_quote
    assert _browser_common._sh_quote is shell.shell_quote
    assert browser_quote is shell.shell_quote

    assert _browser_common.su_copy_command is shell.su_copy_command
    assert _browser_common.su_remove_command is shell.su_remove_command

    assert messaging.su_copy_command is shell.su_copy_command
    assert messaging.su_remove_command is shell.su_remove_command
    assert not hasattr(messaging, "_sh_quote")

    assert fido2.su_cp_command is shell.su_cp_command
    assert fido2.su_remove_command is shell.su_remove_command
    assert fido2.su_shell is shell.su_shell
    assert fido2.shell_quote is shell.shell_quote

    assert device_pull.su_cp_command is shell.su_cp_command
    assert device_pull.su_remove_command is shell.su_remove_command


def test_no_module_brings_back_its_own_quote_helper() -> None:
    """A second implementation is how the two-level bug comes back."""
    dfs_root = pathlib.Path(__file__).resolve().parents[2] / "dfs"
    defining = sorted(
        path.relative_to(dfs_root).as_posix()
        for path in dfs_root.rglob("*.py")
        if re.search(
            r"^def _?(shell_quote|sh_quote)\b", path.read_text(encoding="utf-8"), re.MULTILINE
        )
    )

    assert defining == ["core/shell.py"]


@pytest.mark.parametrize("value", ["plain", "with space", "a'b", 'a"b', "$(id)", "a\nb"])
def test_quoting_round_trips_through_one_shell_parse(value: str) -> None:
    assert shlex.split(shell_quote(value)) == [value]
