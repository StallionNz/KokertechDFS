"""Design tokens for the KokertechDFS matrix theme.

All visual constants live here — colors, fonts, radii, motion.
The QSS builder and every UI widget reference these tokens instead of
hard-coding values.  Dark-only in v1.0; adding a light theme later is
a one-file addition (duplicate the token dict with light values).

Exported objects:

- :data:`COLORS` — the full color palette (backgrounds, accents,
status colors, text, borders).
- :data:`FONT_FAMILY` / :data:`FONT_FAMILY_MONO` — the monospace font
stack (JetBrains Mono → Consolas → Courier New → monospace).
- Font size constants: ``FONT_SIZE_XS`` through ``FONT_SIZE_TITLE``.
- Spacing constants: ``SPACING_XS`` through ``SPACING_XXL``.
- Card/grid constants: ``CARD_MIN_WIDTH``, ``GRID_COLUMNS_MIN``, etc.
- Motion: ``MOTION_DURATION_MS`` for QPropertyAnimation.
  ``MOTION_REDUCED`` — when True, disables hover/press animations
  for accessibility.
- Layout: ``STATUSBAR_HEIGHT``, ``HEADER_HEIGHT``, ``DEVICE_PANEL_WIDTH``.
- :data:`TOKENS` — a single consolidated dict for consumers that want
one object instead of individual imports.

PRD §7.2 — matrix theme palette:
- Background: near-black (#0a0a0a / #111111)
- Primary accent: neon green (#00ff41)
- Secondary accent: dim green (#00cc33)
- Error: bright red (#ff0040)
- Warning: amber (#ffaa00)
- Success: bright green (#00ff41)
- Text primary: light green (#c0ffc0)
- Text secondary: dim green (#668866)
- Border: green glow (#00ff4133)
- Font: JetBrains Mono (bundled) → fallback Consolas → fallback monospace

Usage::

    from kokertechdfs.theme.tokens import COLORS, FONT_SIZE_MD, CARD_MIN_WIDTH

    label.setStyleSheet(f"color: {COLORS['accent']}; font-size: {FONT_SIZE_MD}px;")
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Color palettes & theme definitions
# ---------------------------------------------------------------------------

MATRIX_PALETTE: dict[str, str] = {
    # Backgrounds
    "bg_base": "#0a0a0a",
    "bg_surface": "#111111",
    "bg_elevated": "#1a1a1a",
    "bg_hover": "#1e1e1e",
    "bg_selected": "#0d2b0d",
    "bg_input": "#0d0d0d",
    # Primary accent — neon green
    "accent": "#00ff41",
    "accent_dim": "#00cc33",
    "accent_faint": "#00ff4133",  # 20% opacity for borders
    "accent_bg": "#00ff4110",  # ~6% opacity for subtle highlights
    # Status
    "success": "#00ff41",
    "error": "#ff0040",
    "warning": "#ffaa00",
    "info": "#00aaff",
    # Text
    "text_primary": "#c0ffc0",
    "text_secondary": "#668866",
    "text_dim": "#445544",
    "text_on_accent": "#000000",
    # Borders
    "border": "#00ff4133",
    "border_strong": "#00ff4166",
    "border_focus": "#00ff41",
}

SLATE_PALETTE: dict[str, str] = {
    # Backgrounds - deep forensic charcoal
    "bg_base": "#0f172a",
    "bg_surface": "#1e293b",
    "bg_elevated": "#283447",
    "bg_hover": "#334155",
    "bg_selected": "#1e3a5f",
    "bg_input": "#131c2e",
    # Primary accent - sky cyan
    "accent": "#38bdf8",
    "accent_dim": "#0284c7",
    "accent_faint": "#38bdf833",
    "accent_bg": "#38bdf812",
    # Status
    "success": "#10b981",
    "error": "#f43f5e",
    "warning": "#f59e0b",
    "info": "#38bdf8",
    # Text
    "text_primary": "#f1f5f9",
    "text_secondary": "#94a3b8",
    "text_dim": "#64748b",
    "text_on_accent": "#0f172a",
    # Borders
    "border": "#334155",
    "border_strong": "#475569",
    "border_focus": "#38bdf8",
}

COURTROOM_LIGHT_PALETTE: dict[str, str] = {
    # Backgrounds - clean crisp courtroom paper
    "bg_base": "#f8fafc",
    "bg_surface": "#f1f5f9",
    "bg_elevated": "#ffffff",
    "bg_hover": "#e2e8f0",
    "bg_selected": "#e0f2fe",
    "bg_input": "#ffffff",
    # Primary accent - deep judicial blue
    "accent": "#0284c7",
    "accent_dim": "#0369a1",
    "accent_faint": "#0284c733",
    "accent_bg": "#0284c712",
    # Status
    "success": "#059669",
    "error": "#dc2626",
    "warning": "#d97706",
    "info": "#0284c7",
    # Text
    "text_primary": "#0f172a",
    "text_secondary": "#475569",
    "text_dim": "#94a3b8",
    "text_on_accent": "#ffffff",
    # Borders
    "border": "#cbd5e1",
    "border_strong": "#94a3b8",
    "border_focus": "#0284c7",
}

THEMES: dict[str, dict[str, str]] = {
    "matrix": MATRIX_PALETTE,
    "slate": SLATE_PALETTE,
    "courtroom_light": COURTROOM_LIGHT_PALETTE,
}

_CURRENT_THEME: str = "matrix"

# Mutable active COLORS dictionary (referenced across the app)
COLORS: dict[str, str] = dict(MATRIX_PALETTE)


def set_theme(theme_name: str) -> dict[str, str]:
    """Set the active theme and update the global COLORS dictionary in-place."""
    global _CURRENT_THEME
    name = theme_name.lower().replace(" ", "_")
    if name not in THEMES:
        name = "matrix"
    _CURRENT_THEME = name
    COLORS.clear()
    COLORS.update(THEMES[name])
    return COLORS


def get_current_theme() -> str:
    """Return the name of the currently active theme."""
    return _CURRENT_THEME


# ---------------------------------------------------------------------------
# Typography
# ---------------------------------------------------------------------------

FONT_FAMILY = "JetBrains Mono, Consolas, 'Courier New', monospace"
FONT_FAMILY_MONO = FONT_FAMILY  # alias — same stack for code/data

# Font sizes (px)
FONT_SIZE_XS = 10
FONT_SIZE_SM = 11
FONT_SIZE_MD = 13
FONT_SIZE_LG = 16
FONT_SIZE_XL = 20
FONT_SIZE_TITLE = 24

# ---------------------------------------------------------------------------
# Spacing & layout
# ---------------------------------------------------------------------------

SPACING_XS = 2
SPACING_SM = 4
SPACING_MD = 8
SPACING_LG = 12
SPACING_XL = 16
SPACING_XXL = 24

# Card dimensions
CARD_MIN_WIDTH = 160
CARD_MIN_HEIGHT = 100
CARD_PADDING = 12
CARD_RADIUS = 4  # px — subtle rounding

# Grid
GRID_COLUMNS_MIN = 3
GRID_COLUMNS_MAX = 6
GRID_GAP = 8

# ---------------------------------------------------------------------------
# Motion (not QSS — Qt doesn't animate QSS; these are for QPropertyAnimation)
# ---------------------------------------------------------------------------

MOTION_DURATION_MS = 150
MOTION_EASE_OUT = "cubic-bezier(0.25, 0.1, 0.25, 1.0)"  # for CSS reference only
MOTION_REDUCED = False  # Set True to disable hover/press animations (accessibility)

# ---------------------------------------------------------------------------
# Status bar
# ---------------------------------------------------------------------------

STATUSBAR_HEIGHT = 28

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

HEADER_HEIGHT = 48

# ---------------------------------------------------------------------------
# Device panel
# ---------------------------------------------------------------------------

DEVICE_PANEL_WIDTH = 220
DEVICE_PANEL_MIN_WIDTH = 180

# ---------------------------------------------------------------------------
# Consolidated token dict (for any consumer that wants a single object)
# ---------------------------------------------------------------------------

TOKENS: dict[str, object] = {
    "colors": COLORS,
    "font_family": FONT_FAMILY,
    "font_sizes": {
        "xs": FONT_SIZE_XS,
        "sm": FONT_SIZE_SM,
        "md": FONT_SIZE_MD,
        "lg": FONT_SIZE_LG,
        "xl": FONT_SIZE_XL,
        "title": FONT_SIZE_TITLE,
    },
    "spacing": {
        "xs": SPACING_XS,
        "sm": SPACING_SM,
        "md": SPACING_MD,
        "lg": SPACING_LG,
        "xl": SPACING_XL,
        "xxl": SPACING_XXL,
    },
    "card": {
        "min_width": CARD_MIN_WIDTH,
        "min_height": CARD_MIN_HEIGHT,
        "padding": CARD_PADDING,
        "radius": CARD_RADIUS,
    },
    "grid": {
        "columns_min": GRID_COLUMNS_MIN,
        "columns_max": GRID_COLUMNS_MAX,
        "gap": GRID_GAP,
    },
    "motion": {
        "duration_ms": MOTION_DURATION_MS,
    },
    "statusbar_height": STATUSBAR_HEIGHT,
    "header_height": HEADER_HEIGHT,
    "device_panel_width": DEVICE_PANEL_WIDTH,
    "device_panel_min_width": DEVICE_PANEL_MIN_WIDTH,
}


def badge_style(bg_color: str) -> str:
    """Return a QSS stylesheet for a small status badge (DEMO / ADVANCED).

    Used by *main_window* and *status_bar* to keep the two badges in
    sync without duplicating the style block.
    """
    return f"""
        color: {COLORS["bg_base"]};
        background: {bg_color};
        border-radius: 3px;
        padding: 2px 8px;
        font-size: {FONT_SIZE_SM}px;
        font-weight: bold;
        font-family: {FONT_FAMILY_MONO};
    """
