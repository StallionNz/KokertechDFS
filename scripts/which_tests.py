"""List the tests that import a module, before choosing what to run.

The two bad choices are "run all 1833 tests" and "run the file whose name looks
right". This answers a narrower, checkable question: which test modules
actually import this one? It reads the import statements with ``ast`` and
matches by module path, then falls back to a filename match for the convention
`dfs/core/case.py` ↔ `tests/unit/test_case.py`.

It is a lookup, not a gate. A test can cover a module without importing it
(fixtures, subprocess, dynamic imports), so an empty result means "nothing
imports this, and nothing is named after it" — read the output, do not treat it
as proof that no test covers the change.

Usage::

    python scripts/which_tests.py dfs/core/_case_store.py
    python scripts/which_tests.py dfs_headless_cli/report.py --root DIR
"""

from __future__ import annotations

import argparse
import ast
import pathlib
import sys
from collections.abc import Iterator, Sequence

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
TESTS_RELATIVE = "tests"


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


def _iter_test_modules(root: pathlib.Path) -> Iterator[pathlib.Path]:
    tests = root / TESTS_RELATIVE
    if not tests.is_dir():
        return
    yield from sorted(tests.rglob("test_*.py"))


def tests_covering(target: pathlib.Path, root: pathlib.Path = REPO_ROOT) -> list[tuple[str, str]]:
    """Return (relative test path, why) pairs for tests that touch ``target``."""
    names = module_names(target, root)
    if not names:
        return []
    stem = pathlib.Path(names[0].split(".")[-1]).name.lstrip("_")

    matches: list[tuple[str, str]] = []
    for test_path in _iter_test_modules(root):
        source = test_path.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        imported = _imported_modules(tree)
        if any(
            imported_name == name or imported_name.startswith(f"{name}.")
            for imported_name in imported
            for name in names
        ):
            matches.append((test_path.relative_to(root).as_posix(), "imports"))
        elif stem and stem in test_path.stem.split("_"):
            matches.append((test_path.relative_to(root).as_posix(), "name"))

    return matches


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", type=pathlib.Path, help="module file or package to look up")
    parser.add_argument("--root", type=pathlib.Path, default=REPO_ROOT)
    args = parser.parse_args(argv)

    target = args.path if args.path.is_absolute() else args.root / args.path
    names = module_names(target, args.root)
    matches = tests_covering(target, args.root)
    print(f"{args.path.as_posix()} -> {', '.join(names) or '(no module name)'}")
    for relative, reason in matches:
        print(f"  {relative}  ({reason})")
    if not matches:
        print("  no test imports it and none is named after it — check by hand")
    return 0


if __name__ == "__main__":
    sys.exit(main())
