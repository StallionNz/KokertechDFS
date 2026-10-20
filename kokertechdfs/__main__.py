"""Module entry point: ``python -m kokertechdfs``.

Delegates to the launcher so the GUI can be started with either the
``kokertechdfs`` console script or ``python -m kokertechdfs``.
"""

from __future__ import annotations

import sys

from kokertechdfs.launcher import main

if __name__ == "__main__":
    sys.exit(main())
