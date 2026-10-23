"""Single source of truth for the KokertechDFS product identity (engine side).

The engine is deep-renamed to `dfs.*` (Q11b); this module is the seam that
keeps the *product* identity consistent across every user-facing engine
surface (CLI banner, --version, TUI header default). The engine stays
self-sufficient: it carries its own KokertechDFS branding, and the GUI
package (`kokertechdfs/branding.py`) re-exports/extends these values when it
exists.
"""

from dfs import __version__ as _PACKAGE_VERSION

APP_NAME = "KokertechDFS"
APP_EXPANSION = "Kokertech Devices Forensics and Security"
APP_TAGLINE = "Devices. Forensics. Security."
# One release number, owned by `pyproject.toml` and mirrored into
# `dfs.__version__` by `dfs/core/version.py`. These two names used to be literal
# copies, so `--version` still answered 1.0.0 for a 1.1.0 package and nothing
# checked it.
APP_VERSION = _PACKAGE_VERSION
ENGINE_NAME = "dfs"  # renamed from Dfs (Q11b)
ENGINE_VERSION = _PACKAGE_VERSION

# Command names
CMD_GUI = "kokertechdfs"
CMD_ENGINE = "dfs"  # renamed from dfs; dfs retires
CMD_TUI = "dfs tui"
CMD_INTERACTIVE = "dfs interactive"

# Brand palette (PRD §7.2 design tokens)
COLORS = {
    "bg": "#0C0C0C",
    "surface": "#141414",
    "accent": "#00FF41",
    "accent_dim": "#00B32C",
    "text": "#D0F0D0",
    "muted": "#6E7A6E",
    "danger": "#FF3B30",
}
FONT_STACK = "JetBrains Mono, IBM Plex Mono, monospace"

# ASCII banner (replaces the Dfs banner at dfs_headless_cli/main.py)
# Exact lockup art is a Phase-0 design task; this constant is the contract.
BANNER = "\n".join(
    [
        "KOKERTECHDFS",
        "Devices. Forensics. Security.",
    ]
)


def version_string() -> str:
    return f"{APP_NAME} v{APP_VERSION} (engine {ENGINE_NAME} v{ENGINE_VERSION})"
