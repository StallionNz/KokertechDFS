"""Clean PyInstaller output directories before a fresh build.

Removes the bundle directories under ``dist/`` (``kokertechdfs/`` and
``dfs/``) so every ``pyinstaller packaging/kokertechdfs.spec`` run produces a
bundle containing only current artifacts. It used to remove ``dist/`` itself,
which also deleted any wheel or sdist a release build had put there: those
are artifacts, not build output, so they are left alone.

Usage:
    python packaging/clean_dist.py          # remove dist/<bundle>/
    python packaging/clean_dist.py --all    # also remove build/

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

#: Directories under ``dist/`` that the specs' COLLECT steps produce. A wheel
#: or sdist sitting beside them is a release artifact, not build output, so the
#: cleanup must leave it in place.
BUNDLE_OUTPUTS: tuple[str, ...] = ("kokertechdfs", "dfs")


def clean_dist(
    root: str | Path,
    include_build: bool = False,
    outputs: tuple[str, ...] = BUNDLE_OUTPUTS,
) -> list[Path]:
    """Remove this build's PyInstaller output under *root*.

    Args:
        root: Project root containing the output directories.
        include_build: Also remove the ``build/`` intermediate directory.
        outputs: Directory names under ``dist/`` to remove. Defaults to every
            bundle the specs in this directory produce; a spec that knows its
            own name passes just that one.

    Returns:
        The paths that were removed. Missing paths are skipped.

    Raises:
        NotADirectoryError: If a target path exists but is not a directory.
    """
    root_path = Path(root)
    dist_dir = root_path / DIST_NAME
    removed: list[Path] = []

    if dist_dir.exists() and not dist_dir.is_dir():
        raise NotADirectoryError(f"Refusing to search {dist_dir}: not a directory")
    if dist_dir.is_dir():
        for name in outputs:
            target = dist_dir / name
            if not target.exists():
                continue
            if not target.is_dir():
                raise NotADirectoryError(f"Refusing to remove {target}: not a directory")
            shutil.rmtree(target)
            removed.append(target)

    if include_build:
        build_dir = root_path / BUILD_NAME
        if build_dir.exists():
            if not build_dir.is_dir():
                raise NotADirectoryError(f"Refusing to remove {build_dir}: not a directory")
            shutil.rmtree(build_dir)
            removed.append(build_dir)
    return removed


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for manual pre-build cleanup."""
    parser = argparse.ArgumentParser(
        description="Remove this build's PyInstaller output before a fresh build."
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
