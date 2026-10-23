"""``--version`` must report the version the package actually declares.

`dfs.branding.version_string()` is what `dfs --version` prints, and it used to
compose a hand-maintained `APP_VERSION` that no sync tool or test updated. The
release number lives in `pyproject.toml` and is mirrored into `dfs.__version__`;
the banner is a view of that number, not a second copy of it.
"""

from __future__ import annotations

import dfs
from dfs.branding import version_string


def test_the_product_version_is_the_package_version() -> None:
    # The product line ("KokertechDFS vX" before any parenthetical engine note)
    # must carry the version the package declares.
    product = version_string().split("(")[0]
    assert f"v{dfs.__version__}" in product, version_string()
    assert "v1.0.0" not in product
