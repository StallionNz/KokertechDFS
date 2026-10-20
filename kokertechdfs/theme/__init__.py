"""Matrix theme — tokens, QSS, and font loader for KokertechDFS.

This package defines the complete visual language of the application:

- :mod:`~kokertechdfs.theme.tokens` — all design constants (colors,
font sizes, spacing, card dimensions, grid layout, motion values).
Every widget references these instead of hard-coding values.

- :mod:`~kokertechdfs.theme.qss` — builds the Qt stylesheet (QSS)
from tokens.  Applied once at app startup via
``app.setStyleSheet(build_stylesheet())``.

- :mod:`~kokertechdfs.theme.fonts` — loads JetBrains Mono from bundled
TTFs with a graceful fallback chain (Consolas → Courier New → monospace).

Usage::

    from kokertechdfs.theme import TOKENS, build_stylesheet
    from kokertechdfs.theme.fonts import load_fonts

    load_fonts()  # call once before widget creation
    app.setStyleSheet(build_stylesheet())
"""

from kokertechdfs.theme.qss import build_stylesheet
from kokertechdfs.theme.tokens import TOKENS

__all__ = ["TOKENS", "build_stylesheet"]
