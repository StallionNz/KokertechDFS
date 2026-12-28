"""Keep the delivered footprint from silently regrowing (scan finding F-6).

The scan found a walking tree roughly 15x larger than the source it contains, and
the reason it mattered was not the gigabytes: it was that *nobody could tell what
was in the box*. A local-only build tree that nobody measures is where a 390 MB
symbol file, a 100 MB backup, or two predecessor repositories live without anyone
deciding they should.

So this is a budget, not a cleanup. It has three parts:

1. **Source footprint** — everything that would ship, excluding paths that are
   declared local-only. Must stay under :data:`MAX_SOURCE_BYTES`.
2. **No oversized source file** — nothing in the source footprint above
   :data:`MAX_SOURCE_FILE_BYTES`, except the allowlist. The allowlist has one
   entry, the vendored frida bridge bundle, whose provenance is pinned in
   `dfs/modules/runtime/_bridge/java-bridge-preamble.provenance.txt`.
3. **Policy, not just measurement** — every local-only path must still be named in
   `.gitignore`, so removing one from a working tree cannot let a fresh checkout
   re-add it.

Plus ``--check-artifacts``, which inspects what was actually built: a wheel, sdist
or directory tree must not carry a symbol file, a backup, or a build tree. That is
the check that would have caught a 390 MB ``.pdb`` inside a release artifact.

Usage::

    python scripts/check_footprint.py                      # human-readable report
    python scripts/check_footprint.py --check              # exit 1 on any violation
    python scripts/check_footprint.py --check-artifacts dist/
"""

from __future__ import annotations

import argparse
import os
import pathlib
import sys
import tarfile
import zipfile
from collections.abc import Iterator, Sequence
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

#: Everything that would ship must fit in this. The ceiling sits comfortably above
#: the measured source footprint reported by ``--report``, so ordinary additions
#: pass and a stray multi-hundred-megabyte file does not.
MAX_SOURCE_BYTES = 40 * 1024 * 1024

#: No single shipped source file may exceed this. The one standing exception is
#: the generated bridge bundle, which is expected to grow as upstream releases
#: code; everything else in the source tree is text and fixtures.
MAX_SOURCE_FILE_BYTES = 1024 * 1024

#: The delivered PyInstaller bundle must fit in this. The source budget above
#: excludes ``dist`` as build output, which left the one artifact users download
#: unmeasured (REL-10): an accidentally bundled dependency tree could double it
#: without a decision. 1 GiB is a ceiling, not a target — it sits well above
#: today's bundle and well below "someone added a second Qt".
MAX_BUNDLE_BYTES = 1024 * 1024 * 1024

#: Where ``pyinstaller packaging/kokertechdfs.spec`` writes the onedir bundle.
BUNDLE_DIR = REPO_ROOT / "dist" / "kokertechdfs"

#: Files allowed to exceed :data:`MAX_SOURCE_FILE_BYTES`, each with its reason.
#: One entry: a generated bundle whose provenance is pinned beside it. It is 474 KB
#: today, so this is a standing exception rather than an active one — a rebuild that
#: pushes it past the limit is still deliberate, not accidental.
OVERSIZE_ALLOWLIST = {
    "dfs/modules/runtime/_bridge/java-bridge-preamble.js": (
        "generated frida-java-bridge bundle; version, recipe and hash pinned in the "
        ".provenance.txt beside it"
    ),
}

#: Directory names that are machine output, a local cache, or a working directory
#: the product writes into. Never source.
LOCAL_ONLY_DIRS = frozenset(
    {
        "target",
        "build",
        ".venv",
        "venv",
        ".rustbin",
        ".scratch",
        ".git",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".hypothesis",
        ".maturin",
        ".agents",
        ".claude",
        ".claude-flow",
        ".swarm",
        ".codex",
        ".continue",
        ".cursor",
        ".freebuff",
        "_xray_scan",
        "dist",
        "site",
        "htmlcov",
        "evidence",
        "cases",
        "reports",
        "artifacts",
        "outputs",
        "snapshots",
        "extractions",
        "decompiled",
        "forensics_output",
        "derived",
        "logs",
        "exports",
    }
)

#: Directory-name prefixes that are machine output whatever number follows them.
#: ``.venv`` covers the side-by-side interpreter environments, so a second one
#: (``.venv-312`` for a matrix leg) is not measured as 700 MiB of source; ``_audit``
#: covers the audit sweep's per-run output (``_audit``, ``_audit2``), which
#: ``.gitignore`` declares under the same prefix.
LOCAL_ONLY_DIR_PREFIXES = (".venv", "_audit")

#: Suffixes that are build output, logs, packaging or editor debris. Never source.
LOCAL_ONLY_SUFFIXES = frozenset(
    {
        ".pdb",
        ".pyd",
        ".so",
        ".dylib",
        ".pyc",
        ".pyo",
        ".log",
        ".tmp",
        ".temp",
        ".bak",
        ".orig",
        ".whl",
        ".egg",
        ".profraw",
        ".profdata",
        ".sarif",
        ".o",
        ".obj",
        ".lib",
        ".exp",
        ".tgz",
    }
)

#: Local state that is neither source nor build output, and so carries no
#: local-only directory or suffix. A coverage database written by
#: ``pytest --cov`` is the one that matters: it is a couple of MiB, so counting
#: it as shipped source turns this gate red after any coverage run, and the red
#: is about the developer's last command rather than about the tree. The
#: ``.coverage.<host>.<pid>.<random>`` shards come from parallel mode.
LOCAL_ONLY_FILES = frozenset({".coverage", "coverage.xml"})
LOCAL_ONLY_FILE_PREFIXES = (".coverage.",)

#: Paths that must stay declared in ``.gitignore``, so a fresh checkout cannot
#: re-add what a working tree removed. Literal strings, read the way a maintainer
#: would read them.
GITIGNORE_MUST_COVER = (
    ".coverage",
    "target/",
    ".venv/",
    "dist/",
    "build/",
    ".scratch/",
    ".rustbin/",
    "*.pdb",
    "*.pyd",
    "__pycache__/",
    "_audit*/",
)

#: Shipped source that must **never** be declared local-only. ``AGENTS.md`` is the
#: first entry and the reason this check exists: it was listed in ``.gitignore``
#: under a Node/frontend block copied from another project layout, while
#: ``conductor/workflow.md`` and ``conductor/tool_use_rules.md`` both tell an agent to
#: read it first. A fresh clone therefore arrived without the rulebook. Ignoring a
#: file is a decision that it does not ship; this is the check that a pivotal file
#: was not ignored by accident.
GITIGNORE_MUST_NOT_COVER = ("AGENTS.md",)

#: Content that must never appear inside a built artifact, whatever the build
#: configuration says. Matched against artifact member names.
ARTIFACT_FORBIDDEN = (
    "/.git/",
    "/.scratch/",
    "/target/",
    "/.venv/",
    "/__pycache__/",
    ".pdb",
    ".pyc",
    ".profraw",
    ".bak",
)


def is_local_only(path: pathlib.Path) -> bool:
    """Return True when *path* (relative to the repository) is not shipped source."""
    if any(
        part in LOCAL_ONLY_DIRS or part.startswith(LOCAL_ONLY_DIR_PREFIXES) for part in path.parts
    ):
        return True
    if path.name in LOCAL_ONLY_FILES or path.name.startswith(LOCAL_ONLY_FILE_PREFIXES):
        return True
    return path.suffix.lower() in LOCAL_ONLY_SUFFIXES


def _is_local_only_dir(name: str) -> bool:
    """Return True when a directory is machine output and must not be walked."""
    return name in LOCAL_ONLY_DIRS or name.startswith(LOCAL_ONLY_DIR_PREFIXES)


def source_files() -> Iterator[pathlib.Path]:
    """Yield every file that would ship, pruning local-only trees before descending.

    This used to ``rglob`` the whole repository and only then apply
    ``is_local_only``, so each measurement paid for every entry in ``.venv``,
    ``.venv-312``, ``target`` and ``build``: 54 s per walk on a workstation, and
    the four walks in the gate's own test crossed the configured per-test
    timeout. Pruning the directory list costs nothing and cannot change the
    answer — a path under a local-only directory was excluded anyway.
    """
    for directory, subdirs, filenames in os.walk(REPO_ROOT):
        subdirs[:] = sorted(name for name in subdirs if not _is_local_only_dir(name))
        base = pathlib.Path(directory)
        for name in sorted(filenames):
            path = base / name
            if is_local_only(path.relative_to(REPO_ROOT)):
                continue
            yield path


def _gitignore_lines() -> set[str]:
    """Return the non-comment, non-empty lines of ``.gitignore``, stripped."""
    text = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    return {
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    }


def missing_gitignore_entries() -> list[str]:
    """Return the local-only declarations ``.gitignore`` no longer carries."""
    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    return [entry for entry in GITIGNORE_MUST_COVER if entry not in gitignore]


def gitignored_source_entries() -> list[str]:
    """Return shipped source files that ``.gitignore`` wrongly declares local-only."""
    lines = _gitignore_lines()
    return [entry for entry in GITIGNORE_MUST_NOT_COVER if entry in lines]


def measure() -> dict[str, Any]:
    """Return the current footprint: bytes, file count, and every violation."""
    total = 0
    count = 0
    oversize: list[tuple[str, int]] = []
    for path in source_files():
        relative = path.relative_to(REPO_ROOT).as_posix()
        size = path.stat().st_size
        total += size
        count += 1
        if relative not in OVERSIZE_ALLOWLIST and size > MAX_SOURCE_FILE_BYTES:
            oversize.append((relative, size))
    return {
        "source_bytes": total,
        "source_files": count,
        "oversize": oversize,
        "missing_from_gitignore": missing_gitignore_entries(),
        "gitignored_source": gitignored_source_entries(),
    }


def _artifact_members(path: pathlib.Path) -> list[str]:
    if path.is_dir():
        return [item.relative_to(path).as_posix() for item in path.rglob("*") if item.is_file()]
    if path.suffix == ".whl" or zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            return archive.namelist()
    if tarfile.is_tarfile(path):
        with tarfile.open(path) as archive:
            return archive.getnames()
    return []


def inspectable_artifacts(paths: Sequence[pathlib.Path]) -> list[pathlib.Path]:
    """Return the paths that actually hold something to inspect.

    ``artifact_violations`` deliberately tolerates an absent path, so the caller
    has to decide whether an empty result means "clean" or "never looked". A
    green artifact gate over zero inputs is worse than no gate: it reports a
    checkmark for a check that did not run (scan F-13).
    """
    return [path for path in paths if path.exists() and _artifact_members(path)]


def artifact_violations(paths: Sequence[pathlib.Path]) -> list[str]:
    """Return forbidden members found inside built artifacts."""
    violations: list[str] = []
    for path in paths:
        if not path.exists():
            continue
        for member in _artifact_members(path):
            normalized = f"/{member}"
            if any(forbidden in normalized for forbidden in ARTIFACT_FORBIDDEN):
                violations.append(f"{path} contains {member}")
    return violations


def mib(value: int) -> str:
    """Format a byte count for a human."""
    return f"{value / (1024 * 1024):.1f} MiB"


def bundle_footprint(directory: pathlib.Path | None = None) -> int | None:
    """Return the onedir bundle's size in bytes, or None when it is not built.

    ``None`` is not ``0``: an unbuilt bundle is a measurement that did not
    happen, and reporting it as zero would read as a pass.
    """
    root = directory if directory is not None else BUNDLE_DIR
    if not root.is_dir():
        return None
    total = 0
    for item in root.rglob("*"):
        if item.is_file():
            total += item.stat().st_size
    return total


def bundle_problems(size: int | None) -> list[str]:
    """Return the budget violations for a measured bundle size."""
    if size is None or size <= MAX_BUNDLE_BYTES:
        return []
    relative = BUNDLE_DIR.relative_to(REPO_ROOT).as_posix()
    return [
        f"delivered bundle {mib(size)} exceeds the {mib(MAX_BUNDLE_BYTES)} ceiling ({relative})"
    ]


def local_only_footprint() -> list[tuple[str, int]]:
    """Return the size of each local-only top-level tree, largest first.

    This is the *before/after* record for the footprint work: it separates build
    output that is regenerable (`target/`, `.venv/`) from content that is not (a
    backup archive), which is the distinction the scan could not make.
    """
    measured: list[tuple[str, int]] = []
    for child in sorted(REPO_ROOT.iterdir()):
        if not child.is_dir() or child.name not in LOCAL_ONLY_DIRS:
            continue
        total = 0
        for item in child.rglob("*"):
            if item.is_file():
                total += item.stat().st_size
        measured.append((child.name, total))
    return sorted(measured, key=lambda item: item[1], reverse=True)


#: Trees that are pure regenerable machine output. Their oversized members are
#: counted, not listed: `cargo clean` makes them again, and listing 900 `.rlib`
#: files would bury the two that somebody actually has to decide about.
REGENERABLE_PREFIXES = ("target/", ".venv/", "build/", "dist/")


def oversized_local_only_files() -> tuple[list[tuple[str, int]], int]:
    """Return oversized local-only files outside regenerable trees, plus a count.

    These are the files excluded from the budget that still sit in the working
    tree and are *not* recreated by a build — the 390 MB symbol file is the one
    that prompted the finding. Naming them is what turns "nobody decided" into a
    recorded decision.
    """
    found: list[tuple[str, int]] = []
    regenerable = 0
    for path in sorted(REPO_ROOT.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(REPO_ROOT)
        if not is_local_only(relative):
            continue
        size = path.stat().st_size
        if size <= MAX_SOURCE_FILE_BYTES:
            continue
        name = relative.as_posix()
        if name.startswith(REGENERABLE_PREFIXES):
            regenerable += 1
            continue
        found.append((name, size))
    return sorted(found, key=lambda item: item[1], reverse=True), regenerable


def report() -> dict[str, Any]:
    """Print the footprint report and return the measurement."""
    measurement = measure()
    print(
        f"Source footprint: {mib(measurement['source_bytes'])} "
        f"in {measurement['source_files']} files"
    )
    print(f"Budget:           {mib(MAX_SOURCE_BYTES)} total, {mib(MAX_SOURCE_FILE_BYTES)} per file")
    bundle_size = bundle_footprint()
    if bundle_size is None:
        print("Bundle footprint: not built (dist/kokertechdfs absent)")
    else:
        print(f"Bundle footprint: {mib(bundle_size)} (ceiling {mib(MAX_BUNDLE_BYTES)})")
    measurement["bundle_bytes"] = bundle_size
    for relative, size in measurement["oversize"]:
        print(f"  oversized: {mib(size)} {relative}")
    if measurement["missing_from_gitignore"]:
        print(
            "Local-only paths no longer declared in .gitignore: "
            f"{measurement['missing_from_gitignore']}"
        )
    if measurement["gitignored_source"]:
        print(f"Shipped source wrongly declared local-only: {measurement['gitignored_source']}")
    return measurement


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit non-zero when the footprint breaks the budget or the policy",
    )
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="also measure the local-only trees that are excluded from the source footprint",
    )
    parser.add_argument(
        "--check-artifacts",
        nargs="*",
        type=pathlib.Path,
        default=None,
        help="also inspect built artifacts (wheel, sdist, or directory) for local-only content",
    )
    args = parser.parse_args(argv)

    measurement = report()
    if args.local_only:
        for name, size in local_only_footprint():
            print(f"  local-only: {mib(size)} {name}/")
        notable, regenerable = oversized_local_only_files()
        for relative, size in notable:
            print(f"  local-only file: {mib(size)} {relative}")
        print(f"  ({regenerable} more oversized files inside regenerable build trees)")
    problems: list[str] = []
    if int(measurement["source_bytes"]) > MAX_SOURCE_BYTES:
        problems.append(f"source footprint {mib(measurement['source_bytes'])} exceeds the budget")
    problems += bundle_problems(measurement.get("bundle_bytes"))
    problems += [
        f"undersized allowance broken by oversized file: {relative} ({mib(size)})"
        for relative, size in measurement["oversize"]
    ]
    problems += [
        f"not declared in .gitignore: {entry}" for entry in measurement["missing_from_gitignore"]
    ]
    problems += [
        f"shipped source declared local-only in .gitignore: {entry}"
        for entry in measurement["gitignored_source"]
    ]

    if args.check_artifacts is not None:
        artifacts = args.check_artifacts or [pathlib.Path("dist")]
        inspected = inspectable_artifacts(artifacts)
        found = artifact_violations(inspected)
        print(f"Artifacts inspected: {[str(path) for path in inspected]}")
        if not inspected:
            # Not a footprint finding but a broken invocation, so it fails on
            # its own: a gate over zero inputs must never be able to exit 0,
            # with or without --check (scan F-13).
            print(
                "Footprint check FAILED: the artifact check inspected 0 "
                f"artifacts - {[str(path) for path in artifacts]} is absent "
                "or empty, so a pass here would only prove the check never ran",
                file=sys.stderr,
            )
            return 2
        if found:
            problems += found
        else:
            print("No local-only content inside the inspected artifacts.")

    if problems:
        for problem in problems:
            print(f"  {problem}")
        if args.check:
            print("Footprint check FAILED")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
