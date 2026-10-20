"""Clean PyInstaller output directories before a fresh build.

Wipes ``dist/`` so every ``pyinstaller packaging/kokertechdfs.spec`` run
produces a bundle containing only current artifacts — stale one-off builds
(e.g. ``kokertechdfs-debug``) can never survive into a release.

Usage:
    python packaging/clean_dist.py          # wipe dist/
    python packaging/clean_dist.py --all    # wipe dist/ and build/

The PyInstaller spec loads this module by file path (``packaging/`` has no
``__init__.py`` and the installed ``packaging`` distribution would shadow a
package import), so keep it a single self-contained module.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

DIST_NAME = "dist"
BUILD_NAME = "build"


def clean_dist(root: str | Path, include_build: bool = False) -> list[Path]:
    """Remove PyInstaller output directories under *root*.

    Args:
        root: Project root containing the output directories.
        include_build: Also remove the ``build/`` intermediate directory.

    Returns:
        The directories that were removed. Missing directories are skipped.

    Raises:
        NotADirectoryError: If a target path exists but is not a directory.
    """
    root_path = Path(root)
    names = [DIST_NAME]
    if include_build:
        names.append(BUILD_NAME)

    removed: list[Path] = []
    for name in names:
        target = root_path / name
        if not target.exists():
            continue
        if not target.is_dir():
            raise NotADirectoryError(f"Refusing to remove {target}: not a directory")
        shutil.rmtree(target)
        removed.append(target)
    return removed


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for manual pre-build cleanup."""
    parser = argparse.ArgumentParser(
        description="Wipe PyInstaller output directories before a fresh build."
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Also remove the build/ intermediate directory.",
    )
    args = parser.parse_args(argv)

    root = Path(__file__).resolve().parent.parent
    removed = clean_dist(root, include_build=args.all)
    if removed:
        for path in removed:
            print(f"removed {path}")
    else:
        print("nothing to clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
