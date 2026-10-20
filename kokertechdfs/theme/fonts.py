"""Font loader for the KokertechDFS matrix theme.

Tries to load JetBrains Mono from the bundled ``resources/fonts/``
directory.  Falls back gracefully to system monospace fonts (Consolas
on Windows, Courier New, generic monospace).

Usage::

    from kokertechdfs.theme.fonts import load_fonts
    load_fonts()  # call once, early, before any widget creation
"""

from __future__ import annotations

import importlib.resources
import logging
from pathlib import Path

log = logging.getLogger(__name__)

# Preferred font family name (must match the TTF metadata)
_PREFERRED = "JetBrains Mono"

# Fallback cascade — tried in order if the bundled font can't load
_FALLBACKS = [
    "Consolas",
    "Courier New",
    "Liberation Mono",
    "DejaVu Sans Mono",
    "monospace",
]

_FONT_LOADED = False


def load_fonts() -> str:
    """Load the bundled monospace font and return the active family name.

    Safe to call multiple times — only loads once.

    Returns:
        The font family name that was successfully loaded, or the
        first available fallback.
    """
    global _FONT_LOADED
    if _FONT_LOADED:
        return _get_active_family()

    from PySide6.QtGui import QFontDatabase

    # Try bundled font first
    bundled = _load_bundled_font()
    if bundled:
        _FONT_LOADED = True
        log.debug("Loaded bundled font: %s", bundled)
        return bundled

    # Try fallbacks
    available = set(QFontDatabase.families())
    for name in _FALLBACKS:
        if name in available:
            _FONT_LOADED = True
            log.debug("Using fallback font: %s", name)
            return name

    # Last resort — Qt will pick something
    _FONT_LOADED = True
    log.warning("No monospace font found; using Qt default")
    return _PREFERRED


def _load_bundled_font() -> str | None:
    """Try to load JetBrains Mono from the bundled resources.

    Returns the family name on success, or None if the font file is
    missing or can't be loaded.
    """
    try:
        from PySide6.QtGui import QFontDatabase

        # Look for the font file relative to this package
        resources_dir = Path(__file__).parent.parent / "resources" / "fonts"
        if not resources_dir.is_dir():
            # Also try the package's data directory (for frozen builds)
            try:
                ref = importlib.resources.files("kokertechdfs") / "resources" / "fonts"
                if hasattr(ref, "is_dir") and ref.is_dir():
                    resources_dir = Path(str(ref))
            except Exception:  # noqa: S110 — best-effort font lookup; the caller falls back
                # Deliberately swallowed: this resolves a resource path for a UI font,
                # not evidence. If it fails the function returns None and the caller
                # keeps its default font, so nothing is left unread.
                pass

        if not resources_dir.is_dir():
            return None

        # Try each TTF file in the directory
        for ttf in sorted(resources_dir.glob("*.ttf")):
            family = QFontDatabase.addApplicationFont(str(ttf))
            if family >= 0:
                families = QFontDatabase.applicationFontFamilies(family)
                if families:
                    return families[0]

        return None
    except Exception as exc:
        log.debug("Failed to load bundled font: %s", exc)
        return None


def _get_active_family() -> str:
    """Return the active font family name (after load_fonts has been called)."""
    from PySide6.QtGui import QFontDatabase

    available = set(QFontDatabase.families())
    if _PREFERRED in available:
        return _PREFERRED
    for name in _FALLBACKS:
        if name in available:
            return name
    return _PREFERRED
