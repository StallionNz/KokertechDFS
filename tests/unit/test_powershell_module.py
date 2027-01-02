"""The PowerShell module's own fallback invocation must actually run.

`Get-DfsCommand` answers ``'python -m dfs'`` when ``dfs`` is not on PATH, and
``Invoke-DfsJson`` / ``Get-DfsSubcommands`` / ``Invoke-Dfs`` then invoke that one
string as an executable — so on the one host the fallback exists for, every
cmdlet throws. `Get-DfsDevices` swallows the throw into ``@()``, which makes a
failed listing look like no device attached.

The probe replaces ``python`` with a shim that records its argv, so the
test reads the tokens the module really passed. The shim is a batch file on
Windows and a shell script elsewhere: pwsh ships on the Linux CI runners
too, where a ``.cmd`` probe can never execute and the fallback went
untested-by-failure instead of tested.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE = REPO_ROOT / "scripts" / "Dfs.psm1"

pytestmark = pytest.mark.skipif(
    shutil.which("pwsh") is None, reason="pwsh is not installed; the module cannot be exercised"
)


def test_the_fallback_passes_m_dfs_as_separate_tokens(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    argv_file = tmp_path / "argv.txt"
    if os.name == "nt":
        (bin_dir / "python.cmd").write_text(
            f'@echo off\r\necho %* > "{argv_file}"\r\n', encoding="ascii"
        )
    else:
        shim = bin_dir / "python"
        shim.write_text(f'#!/bin/sh\necho "$@" > "{argv_file}"\n', encoding="ascii")
        shim.chmod(0o755)
    script = tmp_path / "probe.ps1"
    script.write_text(
        "$ErrorActionPreference = 'Stop'\n"
        f"$env:PATH = '{bin_dir}'\n"
        f"Import-Module '{MODULE}' -Force\n"
        "Invoke-Dfs -Arguments @('device','list')\n"
        "& (Get-Module Dfs) { (Get-DfsCommand) -join '|' }\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-NonInteractive",
            # The probe is generated in tmp_path; a runner whose execution
            # policy refuses unsigned scripts must not fail this test for a
            # reason that has nothing to do with the module.
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        # Run away from the repo root: it holds dfs.bat and the dfs package,
        # and command discovery must see only the probe bin directory, or
        # Get-DfsCommand resolves a real dfs instead of the fallback.
        cwd=tmp_path,
    )

    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    assert argv_file.exists(), f"python was never invoked: {result.stdout}\n{result.stderr}"
    assert argv_file.read_text(encoding="ascii").split() == ["-m", "dfs", "device", "list"]
    assert result.stdout.strip().endswith("python|-m|dfs")
