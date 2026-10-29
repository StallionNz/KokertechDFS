"""Refuse a shipped executable whose ``--version`` disagrees with ``pyproject.toml``.

The bundle job ran `dist/<bundle>/dfs.exe --version` and checked only that it
exited 0, then printed what it said. On 2026-10-28 a bundle reporting
`KokertechDFS v1.2.0 (engine dfs v1.2.0)` sat in `dist/kokertechdfs` beside a
1.3.0 wheel and sdist: it answered `--version` successfully, so every gate that
looked at it passed, and the largest artifact a user downloads was the one thing
nothing compared against the release number. A stale bundle is worse than a
missing one because it looks like a build.

The wheel's console script printed the same line to the packaging job's log and
nothing compared it either, so a wheel left in `dist/` from an earlier version
installed cleanly, answered `--version`, and passed. ``--exe`` runs the same
comparison on a named executable, which is how that step gates the entry point
it just installed.

The comparison is to `[project].version`, the number `dfs/core/version.py` syncs
into `dfs.__version__` and the Rust crates. A frozen bundle bakes
`dfs.__version__` in at build time, so a mismatch means the tree was frozen before
the bump — or that `dist/` still holds a previous release.

``--tag`` applies the same comparison to a release tag, the name a user types
into `pip install` and the name the GitHub release carries. A `v1.4.0` tag over
a tree that still says 1.3.1 in `pyproject.toml` used to publish dfs-1.3.1
under a release called v1.4.0 — two names for one build, and the wrong one is
the one people install.

Three outcomes, deliberately distinct:

* ``ok`` — both the product and the engine version equal pyproject.
* ``mismatch`` — the executable answers and names another version, or the tag
  names another one. Exit 1.
* ``unchecked`` — the executable is absent, will not start, exits non-zero or
  prints something that is not a version line; or the tag does not name a
  version at all. Exit 2: the gate could not measure it, which is not a pass.

Usage::

    python scripts/check_bundle_version.py            # checks dist/
    python scripts/check_bundle_version.py path/to/dist
    python scripts/check_bundle_version.py --exe .venv/bin/dfs
    python scripts/check_bundle_version.py --tag v1.4.0
"""

from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
import tomllib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
PYPROJECT = REPO_ROOT / "pyproject.toml"

#: The executables the two specs produce, relative to the distribution directory.
BUNDLE_EXECUTABLES: tuple[pathlib.Path, ...] = (
    pathlib.Path("kokertechdfs") / "dfs.exe",
    pathlib.Path("dfs") / "dfs.exe",
)

PASS = 0
FAILED = 1
SETUP_FAILED = 2

OK = "ok"
MISMATCH = "mismatch"
UNCHECKED = "unchecked"

#: `dfs.branding.version_string()` is the only line `--version` prints, and it
#: names both numbers, so a bundle frozen from another tree cannot hide one.
VERSION_LINE = re.compile(
    r"^KokertechDFS v(?P<product>[0-9][^\s(]*) \(engine dfs v(?P<engine>[0-9][^\s)]*)\)\s*$",
    re.MULTILINE,
)


@dataclass(frozen=True)
class Result:
    """What one executable said, and whether it agreed with the release number."""

    exe: pathlib.Path
    status: str
    detail: str


@dataclass(frozen=True)
class TagResult:
    """What a release tag names, and whether it agreed with the release number."""

    tag: str
    status: str
    detail: str


#: The release job triggers on `v*`; the version is what follows. A tag whose
#: remainder does not start with a digit (`latest`, `vNext`, a branch name typed
#: into the tag box) cannot be compared with a version, so it is `unchecked`.
TAG_SHAPE = re.compile(r"^v?(?P<version>[0-9][0-9A-Za-z._-]*)$")


def expected_version(pyproject: pathlib.Path = PYPROJECT) -> str:
    """Return the release number that owns every other copy of it."""
    manifest = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    return str(manifest["project"]["version"])


def parse_version_line(output: str) -> tuple[str, str] | None:
    """Return ``(product, engine)`` from a ``--version`` line, or ``None``.

    A line that does not carry both numbers is not usable evidence, so it is
    rejected here rather than compared against a substring.
    """
    match = VERSION_LINE.search(output)
    if match is None:
        return None
    return match.group("product"), match.group("engine")


def check_executable(
    exe: pathlib.Path,
    expected: str,
    runner: Callable[..., Any] = subprocess.run,
    *,
    timeout_s: float = 120.0,
) -> Result:
    """Run ``exe --version`` and compare it with *expected*."""
    if not exe.is_file():
        return Result(exe, UNCHECKED, f"{exe} does not exist (not built, or not installed)")

    try:
        completed = runner(
            [str(exe), "--version"],
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return Result(exe, UNCHECKED, f"{exe} --version could not be run: {exc}")

    if completed.returncode != 0:
        return Result(exe, UNCHECKED, f"{exe} --version exited {completed.returncode}")

    parsed = parse_version_line(completed.stdout or "")
    if parsed is None:
        lines = (completed.stdout or "").strip().splitlines()
        printed = lines[0] if lines else "<no output>"
        return Result(
            exe,
            UNCHECKED,
            f"{exe} --version did not print a version line: {printed!r}",
        )

    product, engine = parsed
    stale = [
        f"{label} v{found}"
        for label, found in (("KokertechDFS", product), ("engine dfs", engine))
        if found != expected
    ]
    if stale:
        return Result(
            exe,
            MISMATCH,
            f"{exe} reports {' / '.join(stale)}, not v{expected} from pyproject.toml",
        )
    return Result(exe, OK, f"{exe} -> KokertechDFS v{product} (engine dfs v{engine})")


def check_tag(tag: str, expected: str) -> TagResult:
    """Compare the version a release tag names with *expected*.

    Only a leading ``v`` is stripped: a tag and a version that differ in any
    other character are two names for one build, which is the defect this mode
    exists to catch, and normalising them here would hide it.
    """
    match = TAG_SHAPE.match(tag.strip())
    if match is None:
        return TagResult(
            tag,
            UNCHECKED,
            f"{tag!r} does not name a version (expected v{expected}; the release "
            "job only runs on a v* tag)",
        )
    version = match.group("version")
    if version.lower() != expected.lower():
        return TagResult(
            tag,
            MISMATCH,
            f"tag {tag} names v{version}, not v{expected} from pyproject.toml",
        )
    return TagResult(tag, OK, f"tag {tag} names v{version}, matching pyproject.toml")


def check_dist(
    dist: pathlib.Path,
    expected: str,
    runner: Callable[..., Any] = subprocess.run,
) -> list[Result]:
    """Check every bundle executable under *dist*."""
    return [check_executable(dist / relative, expected, runner) for relative in BUNDLE_EXECUTABLES]


def main(
    argv: Sequence[str] | None = None,
    expected: str | None = None,
    runner: Callable[..., Any] = subprocess.run,
) -> int:
    """CLI entry point; returns PASS, FAILED or SETUP_FAILED."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "dist",
        nargs="?",
        default="dist",
        type=pathlib.Path,
        help="distribution directory holding the built bundles (default: dist/)",
    )
    parser.add_argument(
        "--exe",
        action="append",
        default=[],
        type=pathlib.Path,
        metavar="PATH",
        help=(
            "check this executable instead of dist/ (repeatable), e.g. the console "
            "script a freshly built wheel installed"
        ),
    )
    parser.add_argument(
        "--tag",
        metavar="TAG",
        default=None,
        help="compare this release tag with [project].version instead of a build",
    )
    args = parser.parse_args(argv)

    want = expected if expected is not None else expected_version()
    if args.tag is not None:
        tagged = check_tag(args.tag, want)
        print(f"release tag: {tagged.detail}")
        if tagged.status == MISMATCH:
            print(
                "release tag: the tag and pyproject.toml disagree. The tag is the "
                "version people install, so a tag over another tree publishes the "
                "wrong release; bump [project].version (and the crates) before "
                "tagging, or tag the version the tree carries.",
                file=sys.stderr,
            )
            return FAILED
        if tagged.status != OK:
            print(
                "release tag: the tag could not be compared with pyproject.toml, so "
                "this is not a pass. Tag the release as v<version>.",
                file=sys.stderr,
            )
            return SETUP_FAILED
        return PASS
    if args.exe:
        results = [check_executable(path, want, runner) for path in args.exe]
        label = "installed cli version"
        remedy = (
            "A console script reporting another version was installed from a wheel "
            "built from another tree; rebuild with `uv build` and install "
            "`dist/dfs-*.whl` before shipping."
        )
        not_measured = "Install the wheel first (`uv pip install dist/dfs-*.whl`)."
    else:
        results = check_dist(args.dist, want, runner)
        label = "bundle version"
        remedy = (
            "A bundle frozen from another tree is a release that ships the wrong "
            "code; rebuild it with `python -m PyInstaller "
            "packaging/kokertechdfs.spec` before shipping."
        )
        not_measured = (
            "Build both bundles first (`packaging/kokertechdfs.spec` and `packaging/dfs.spec`)."
        )

    for result in results:
        print(f"{label}: {result.detail}")

    mismatched = [result for result in results if result.status == MISMATCH]
    if mismatched:
        print(
            f"{label}: {len(mismatched)} of {len(results)} executable(s) disagree "
            f"with pyproject.toml v{want}. {remedy}",
            file=sys.stderr,
        )
        return FAILED

    unchecked = [result for result in results if result.status == UNCHECKED]
    if unchecked:
        print(
            f"{label}: {len(unchecked)} of {len(results)} executable(s) could not "
            f"be compared, so this is not a pass. {not_measured}",
            file=sys.stderr,
        )
        return SETUP_FAILED

    print(f"{label}: {len(results)} executable(s) report v{want}, matching pyproject.toml")
    return PASS


if __name__ == "__main__":
    raise SystemExit(main())
