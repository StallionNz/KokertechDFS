"""List the tests that touch a module, before choosing what to run.

The two bad choices are "run all 1833 tests" and "run the file whose name looks
right". This answers a narrower, checkable question: which test modules
declare a relationship to this one? Four channels are searched, and every match
says which channel found it:

* ``imports`` — an ``import``/``from`` statement naming the module (AST, so a
  commented-out import does not count).
* ``tag`` — a ``# covers: <dotted.module>`` comment in the test file. This is
  the channel for coverage an import cannot express.
* ``name`` — the filename convention (`dfs/core/case.py` ↔ `test_case*.py`).
  Weak: a matching name proves nothing on its own.
* ``mentions`` — the file's repository path appears as a string, which is how a
  test that shells out to the CLI, or a docs test, usually refers to it.

What it cannot see, and therefore what an empty result does *not* mean:

* **fixtures and monkeypatching** — a test can receive a module through a
  fixture, or patch ``"dfs.core.case.f"`` by string, without ever importing it;
* **dynamic imports** — ``importlib.import_module("dfs.core.case")``;
* **indirect suites** — a GUI test that exercises the engine through another
  package's public API, and never names the module at all;
* **behaviour across the whole CLI** — a smoke test that runs every command.

So: an empty result means "no import, tag, name or path mention", not "no test
covers this". Treat the list as a starting set to run, and fall back to the
covering suite when a change is risky.

Usage::

    python scripts/which_tests.py dfs/core/_case_store.py
    python scripts/which_tests.py dfs_headless_cli/report.py --explain
"""

from __future__ import annotations

import argparse
import ast
import pathlib
import re
import sys
from collections.abc import Iterator, Sequence

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
TESTS_RELATIVE = "tests"

#: `# covers: dfs.core.case` (or several, comma- or space-separated).
COVERS_TAG = re.compile(r"^[ \t]*#[ \t]*covers:[ \t]*(?P<modules>[^\r\n]+)$", re.MULTILINE)

CHANNELS = ("imports", "tag", "name", "mentions")

CAVEAT = (
    "Channels: imports (AST), tags (`# covers: <module>`), name convention, "
    "path mention.\nNot visible: fixtures, patch-by-string, dynamic imports, "
    "suites that reach the module through another package."
)


def module_names(path: pathlib.Path, root: pathlib.Path) -> list[str]:
    """The dotted module a file or package path represents.

    Only the module itself is returned. Adding its parent package would make a
    lookup for `dfs.core._case_store` match every test that imports
    `dfs.core` at all — which in this repository is nearly all of them, and a
    list that long answers nothing.
    """
    relative = path.resolve().relative_to(root.resolve())
    parts = list(relative.parts)
    if parts[-1].endswith(".py"):
        parts[-1] = parts[-1][: -len(".py")]
        if parts[-1] == "__init__":
            parts.pop()
    if not parts:
        return []
    return [".".join(parts)]


def _imported_modules(tree: ast.AST) -> set[str]:
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            imported.add(node.module)
            imported.update(f"{node.module}.{alias.name}" for alias in node.names)
    return imported


def _tagged_modules(source: str) -> set[str]:
    tagged: set[str] = set()
    for match in COVERS_TAG.finditer(source):
        tagged.update(item for item in re.split(r"[,\s]+", match.group("modules").strip()) if item)
    return tagged


def _iter_test_modules(root: pathlib.Path) -> Iterator[pathlib.Path]:
    tests = root / TESTS_RELATIVE
    if not tests.is_dir():
        return
    yield from sorted(tests.rglob("test_*.py"))


def _matches(reference: str, names: Sequence[str]) -> bool:
    return any(
        reference == name or reference.startswith(f"{name}.") or name.startswith(f"{reference}.")
        for name in names
    )


def tests_covering(
    target: pathlib.Path, root: pathlib.Path = REPO_ROOT
) -> list[tuple[str, tuple[str, ...]]]:
    """Return (relative test path, channels that matched) pairs for ``target``."""
    names = module_names(target, root)
    if not names:
        return []
    stem = pathlib.Path(names[0].split(".")[-1]).name.lstrip("_")
    relative_path = target.resolve().relative_to(root.resolve()).as_posix()

    matches: list[tuple[str, tuple[str, ...]]] = []
    for test_path in _iter_test_modules(root):
        source = test_path.read_text(encoding="utf-8", errors="replace")
        reasons: list[str] = []
        try:
            tree = ast.parse(source)
        except SyntaxError:
            tree = None
        if tree is not None and any(_matches(name, names) for name in _imported_modules(tree)):
            reasons.append("imports")
        if any(_matches(tag, names) for tag in _tagged_modules(source)):
            reasons.append("tag")
        if stem and stem in test_path.stem.split("_"):
            reasons.append("name")
        if relative_path in source:
            reasons.append("mentions")
        if reasons:
            matches.append((test_path.relative_to(root).as_posix(), tuple(sorted(reasons))))
    return matches


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", type=pathlib.Path, help="module file or package to look up")
    parser.add_argument("--root", type=pathlib.Path, default=REPO_ROOT)
    parser.add_argument("--explain", action="store_true", help="always print the channel caveat")
    args = parser.parse_args(argv)

    target = args.path if args.path.is_absolute() else args.root / args.path
    names = module_names(target, args.root)
    matches = tests_covering(target, args.root)
    print(f"{args.path.as_posix()} -> {', '.join(names) or '(no module name)'}")
    for relative, reasons in matches:
        print(f"  {relative}  ({', '.join(reasons)})")
    if not matches:
        print("  no import, tag, name or path mention found — check by hand")
    if args.explain or not matches:
        print(f"\n{CAVEAT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
