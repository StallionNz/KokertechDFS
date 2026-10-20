"""Run the declared Python floor (``requires-python = ">=3.12"``) as one command.

The project venv is 3.14, so it cannot settle the floor claim, and the failures
that matter only appear when the whole tree runs in one interpreter: the first
3.12 run died on a GUI teardown race that never showed up in a single module.
Keeping a side-by-side environment works, but the recipe is four commands, one of
which (``uv pip install -e``) fails in a way that does not name its cause —
maturin cannot find ``cargo`` because uv strips ``CARGO``.

This script runs the recipe and turns each way it can fail into one sentence with
the thing to do next:

* ``uv`` missing -> how to install it;
* the 3.12 interpreter missing -> ``uv python install 3.12``;
* the editable install failing -> the cargo/``CARGO`` cause and the PATH fix;
* the environment not actually being 3.12 -> delete it (``--recreate``);
* pytest failing -> the gate failed, and the matrix is not the thing to narrow.

The environment lives in ``.venv-312/`` (gitignored) and is reused between runs.
Arguments after ``--`` are handed to pytest, so a single suspect module can be
checked without changing the gate:

Usage::

    python scripts/check_python_floor.py
    python scripts/check_python_floor.py --recreate
    python scripts/check_python_floor.py -- tests/gui/test_device_panel.py -q

Exit codes: ``0`` the gate passed, ``1`` pytest failed, ``2`` the environment
could not be prepared (so nothing was actually tested).
"""

from __future__ import annotations

import argparse
import os
import pathlib
import shutil
import subprocess
import sys
from collections.abc import Sequence

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FLOOR = (3, 12)
FLOOR_VERSION = f"{FLOOR[0]}.{FLOOR[1]}"
ENV_DIR = REPO_ROOT / f".venv-{FLOOR[0]}{FLOOR[1]}"
INSTALL_TARGET = ".[dev,full]"
EXCLUDED_MARKER = "not integration"

#: Exit code used for "the environment could not be prepared", so a setup problem
#: is never mistaken for a failing test suite.
SETUP_FAILED = 2

#: Returned by :func:`run` when the command itself cannot be started (missing
#: executable), so a broken environment is reported instead of raised.
COMMAND_MISSING = 127

#: The GUI suite must never try to open a real display.
GATE_ENV = {"QT_QPA_PLATFORM": "offscreen"}


def env_python(env_dir: pathlib.Path | None = None) -> pathlib.Path:
    """Return the interpreter path inside the floor environment.

    ``ENV_DIR`` is resolved at call time, not bound as a default: the tests (and
    a future ``--env-dir`` flag) redirect it, and a frozen default would quietly
    keep checking the committed location.
    """
    directory = env_dir or ENV_DIR
    if os.name == "nt":
        return directory / "Scripts" / "python.exe"
    return directory / "bin" / "python"


def run(
    command: Sequence[str],
    *,
    env: dict[str, str] | None = None,
    capture_output: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run one command from the repository root."""
    try:
        return subprocess.run(
            list(command),
            cwd=REPO_ROOT,
            env=env,
            capture_output=capture_output,
            text=True,
            check=False,
        )
    except OSError as exc:
        return subprocess.CompletedProcess(
            args=list(command), returncode=COMMAND_MISSING, stdout="", stderr=str(exc)
        )


def _failure(message: str) -> int:
    """Print one actionable sentence and return the setup-failed code."""
    print(f"python floor check: {message}", file=sys.stderr)
    return SETUP_FAILED


def cargo_on_path() -> pathlib.Path | None:
    """Return the directory holding ``cargo``, or ``None`` when it is absent."""
    cargo = shutil.which("cargo")
    return pathlib.Path(cargo).parent if cargo else None


def build_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Return the process environment with cargo's directory on PATH.

    ``uv`` strips ``CARGO`` from the build environment, so maturin only finds the
    toolchain through ``PATH``.  This is the failure the documented recipe hit.
    """
    env = dict(os.environ)
    env.update(GATE_ENV)
    if extra:
        env.update(extra)
    cargo_dir = cargo_on_path()
    if cargo_dir is not None:
        env["PATH"] = f"{cargo_dir}{os.pathsep}{env.get('PATH', '')}"
    return env


def ensure_environment(*, recreate: bool = False) -> int:
    """Create the floor environment when it is missing or stale."""
    python = env_python()
    if recreate and ENV_DIR.exists():
        print(f"removing {ENV_DIR.name} for a clean rebuild")
        shutil.rmtree(ENV_DIR)
    if python.is_file():
        return 0

    uv = shutil.which("uv")
    if uv is None:
        return _failure(
            "uv is not on PATH; it is what builds the side-by-side "
            f"{FLOOR_VERSION} environment. Install it from https://docs.astral.sh/uv/ "
            "or follow the manual recipe in AGENTS.md."
        )

    print(f"creating {FLOOR_VERSION} environment in {ENV_DIR.name}/")
    result = run([uv, "venv", "--python", FLOOR_VERSION, str(ENV_DIR)])
    if result.returncode != 0 or not python.is_file():
        return _failure(
            f"could not create a {FLOOR_VERSION} environment at {ENV_DIR}. "
            f"Run `uv python install {FLOOR_VERSION}` first, then retry."
        )
    return 0


def interpreter_version(python: pathlib.Path | None = None) -> tuple[int, ...] | None:
    """Return the environment's Python version, or ``None`` when it will not run."""
    result = run(
        [
            str(python or env_python()),
            "-c",
            "import sys; print('.'.join(map(str, sys.version_info[:2])))",
        ],
        capture_output=True,
    )
    if result.returncode != 0:
        return None
    try:
        major, minor, *_ = (int(part) for part in result.stdout.strip().split("."))
    except ValueError:
        return None
    return (major, minor)


def check_interpreter(python: pathlib.Path | None = None) -> int:
    """Refuse to test against anything but the declared floor."""
    found = interpreter_version(python)
    if found is None:
        return _failure(
            f"{env_python().relative_to(REPO_ROOT)} does not run. "
            "Delete the environment or rerun with --recreate."
        )
    if found[:2] != FLOOR:
        pretty = ".".join(str(part) for part in found)
        return _failure(
            f"{ENV_DIR.name} is Python {pretty}, not {FLOOR_VERSION}. "
            "Delete it or rerun with --recreate; a floor check that silently "
            "runs on a newer interpreter proves nothing."
        )
    return 0


def install_dependencies(python: pathlib.Path | None = None) -> int:
    """Install the project (and its test extras) into the floor environment."""
    uv = shutil.which("uv")
    if uv is None:
        return _failure("uv is not on PATH; it is needed to install into the floor environment.")

    print(f"installing {INSTALL_TARGET} into {ENV_DIR.name}/")
    result = run(
        [uv, "pip", "install", "--python", str(python or env_python()), "-e", INSTALL_TARGET],
        env=build_env(),
    )
    if result.returncode != 0:
        cargo_dir = cargo_on_path()
        toolchain = f"`{cargo_dir}`" if cargo_dir is not None else "your cargo bin directory"
        return _failure(
            "dependency install failed, so nothing was tested. maturin builds "
            "dfs.dfs_core and uv strips CARGO from the build environment, so cargo "
            "must be reachable through PATH: check `cargo --version` works and that "
            f"{toolchain} is on PATH, then retry."
        )
    return 0


def run_gate(python: pathlib.Path | None = None, extra_args: Sequence[str] = ()) -> int:
    """Run the floor gate and return pytest's exit code."""
    command = [str(python or env_python()), "-m", "pytest", "-m", EXCLUDED_MARKER, *extra_args]
    print(f"running: {' '.join(command[1:])}")
    result = run(command, env=build_env())
    if result.returncode != 0:
        print(
            f"python floor check: the {FLOOR_VERSION} gate failed (pytest exit "
            f'{result.returncode}). `requires-python = ">=3.12"` is a claim this '
            "tree has to keep; fix the failure rather than narrowing the matrix "
            "(see .github/workflows/ci.yml) or deselecting the test.",
            file=sys.stderr,
        )
    return result.returncode


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog="Arguments after -- are passed to pytest.",
        # No prefix matching: ``--recreat`` must be a typo, not an implicit
        # request to delete and rebuild the environment.
        allow_abbrev=False,
    )
    parser.add_argument(
        "--recreate",
        action="store_true",
        help=f"delete {ENV_DIR.name}/ and build it again from scratch",
    )
    # Split on ``--`` ourselves and parse the head strictly: ``parse_known_args``
    # would swallow a mistyped flag such as ``--recreat`` and hand it to pytest,
    # which reports it only after the environment has been rebuilt.
    raw = list(argv if argv is not None else sys.argv[1:])
    if "--" in raw:
        split = raw.index("--")
        own_args, pytest_args = raw[:split], raw[split + 1 :]
    else:
        own_args, pytest_args = raw, []
    args = parser.parse_args(own_args)

    # Sequential on purpose: a failed setup step must stop the run, not be
    # collected with the others (that ran pytest's interpreter check against an
    # environment that had never been created).
    code = ensure_environment(recreate=args.recreate)
    if code != 0:
        return code
    code = check_interpreter()
    if code != 0:
        return code
    code = install_dependencies()
    if code != 0:
        return code

    return run_gate(extra_args=pytest_args)


if __name__ == "__main__":
    sys.exit(main())
