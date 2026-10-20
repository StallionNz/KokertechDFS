"""Clickable module card for the grid.

Each card represents one catalog module and shows its label, action count,
and a capability badge derived from the module's actions.  Cards are
arranged in a responsive grid by :class:`~kokertechdfs.ui.main_window._ModuleGrid`.

Key features:

- **Capability badge** — derived from the module's action metadata:
  - ``LIVE`` (green) — all actions are implemented-live.
  - ``POC`` (amber) — at least one action is proof-of-concept.
  - ``GATED`` (blue) — at least one action is dependency-gated.

- **Hover animation** — border and background shift on mouse enter/leave.

- **Click signal** — emits ``clicked(str)`` with the module id when the
card is pressed.

Usage::

    from kokertechdfs.ui.module_card import ModuleCard

    card = ModuleCard(module_dict)
    card.clicked.connect(self.on_module_clicked)
    grid_layout.addWidget(card)
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
)

from kokertechdfs.theme.tokens import (
    CARD_MIN_HEIGHT,
    CARD_MIN_WIDTH,
    CARD_PADDING,
    CARD_RADIUS,
    COLORS,
    FONT_SIZE_LG,
    FONT_SIZE_XS,
    MOTION_REDUCED,
)

# ---------------------------------------------------------------------------
# Capability badge styling
# ---------------------------------------------------------------------------

_BADGE_STYLES: dict[str | None, tuple[str, str]] = {
    # (background, text) colors.  The canonical words are the Rust catalogue's
    # (functional / production-ready / best-effort / dependency-gated), which
    # every surface now shares; the execution-policy words stay supported for
    # exploit claims.
    "implemented-live": (COLORS["accent"], COLORS["text_on_accent"]),
    "functional": (COLORS["accent"], COLORS["text_on_accent"]),
    "production-ready": (COLORS["accent"], COLORS["text_on_accent"]),
    "best-effort": (COLORS["warning"], COLORS["text_on_accent"]),
    "poc-only": (COLORS["warning"], COLORS["text_on_accent"]),
    "dependency-gated": (COLORS["info"], COLORS["text_on_accent"]),
    None: (COLORS["accent_dim"], COLORS["text_on_accent"]),
}


def _aggregate_capability(actions: list[dict[str, Any]]) -> str | None:
    """Derive a single capability badge from the module's public actions.

    Returns the highest-priority capability status, or None if all
    actions are unmarked (meaning implemented-live).
    """
    statuses = set()
    for a in actions:
        cap = a.get("capability")
        if cap and isinstance(cap, dict):
            statuses.add(cap.get("status"))

    if not statuses:
        return None  # all unmarked → implemented-live
    for status in (
        "poc-only",
        "dependency-gated",
        "best-effort",
        "implemented-live",
        "functional",
        "production-ready",
    ):
        if status in statuses:
            return status
    return next(iter(statuses))


def _badge_label(status: str | None) -> str:
    """Human-readable badge text."""
    return {
        "implemented-live": "LIVE",
        "functional": "LIVE",
        "production-ready": "READY",
        "best-effort": "BEST EFFORT",
        "poc-only": "POC",
        "dependency-gated": "GATED",
        None: "LIVE",
    }.get(status, str(status).upper())


# ---------------------------------------------------------------------------
# ModuleCard widget
# ---------------------------------------------------------------------------


class ModuleCard(QFrame):
    """A clickable card representing a single catalog module.

    Signals:
        clicked(str): Emitted when the card is clicked.  Args: module id.
    """

    clicked = Signal(str)

    def __init__(
        self,
        module: dict[str, Any],
        parent: QFrame | None = None,
    ) -> None:
        super().__init__(parent)
        self._module_id: str = module["id"]
        self._module_label: str = module.get("label", module["id"])
        self._action_count: int = len([a for a in module.get("actions", []) if not a.get("hidden")])
        self._capability: str | None = _aggregate_capability(module.get("actions", []))
        self._hovered = False
        self._pressed = False

        self._setup_ui()

    # -- UI construction ---------------------------------------------------

    def _setup_ui(self) -> None:
        self.setFixedSize(CARD_MIN_WIDTH, CARD_MIN_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self._update_base_style()
        self.setToolTip(
            f"{self._module_label} — {self._action_count} action{'s' if self._action_count != 1 else ''}.\n"
            f"Click to open this module's actions."
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(CARD_PADDING, CARD_PADDING, CARD_PADDING, CARD_PADDING)
        layout.setSpacing(4)

        # Module label
        self._label = QLabel(self._module_label)
        self._label.setWordWrap(True)
        self._label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self._label.setStyleSheet(f"""
            font-size: {FONT_SIZE_LG}px;
            font-weight: bold;
            color: {COLORS["text_primary"]};
            background: transparent;
        """)
        layout.addWidget(self._label)

        # Action count + badge row
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(6)

        count_text = f"{self._action_count} action{'s' if self._action_count != 1 else ''}"
        self._count_label = QLabel(count_text)
        self._count_label.setToolTip("Number of public actions available in this module.")
        self._count_label.setStyleSheet(f"""
            font-size: {FONT_SIZE_XS}px;
            color: {COLORS["text_secondary"]};
            background: transparent;
        """)
        bottom_row.addWidget(self._count_label)

        bottom_row.addStretch()

        # Capability badge
        badge_bg, badge_fg = _BADGE_STYLES.get(self._capability, _BADGE_STYLES[None])
        badge_text = _badge_label(self._capability)
        self._badge = QLabel(badge_text)
        self._badge.setToolTip(
            f"Capability status: {badge_text} — "
            f"{'All actions are fully implemented.' if badge_text == 'LIVE' else 'Some actions are proof-of-concept only.' if badge_text == 'POC' else 'Some actions require additional dependencies.'}"
        )
        self._badge.setStyleSheet(f"""
            font-size: {FONT_SIZE_XS}px;
            font-weight: bold;
            padding: 1px 6px;
            border-radius: 2px;
            background-color: {badge_bg};
            color: {badge_fg};
        """)
        self._badge.setFixedHeight(16)
        bottom_row.addWidget(self._badge)

        layout.addLayout(bottom_row)
        layout.addStretch()

    # -- Hover / press states ---------------------------------------------

    def _update_base_style(self, *, hovered: bool = False, pressed: bool = False) -> None:
        """Update the card border and background for the current state.

        Priority: pressed > hovered > default.
        """
        if pressed:
            border = COLORS["accent_dim"]
            bg = COLORS["bg_selected"]
        elif hovered:
            border = COLORS["accent"]
            bg = COLORS["bg_hover"]
        else:
            border = COLORS["border"]
            bg = COLORS["bg_elevated"]
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: {CARD_RADIUS}px;
            }}
        """)

    def enterEvent(self, event) -> None:  # noqa: N802 — Qt naming
        self._hovered = True
        if not MOTION_REDUCED:
            self._update_base_style(hovered=True)

    def leaveEvent(self, event) -> None:  # noqa: N802 — Qt naming
        self._hovered = False
        self._pressed = False
        if not MOTION_REDUCED:
            self._update_base_style()

    # -- Click -------------------------------------------------------------

    def mousePressEvent(self, event) -> None:  # noqa: N802 — Qt naming
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            if not MOTION_REDUCED:
                self._update_base_style(pressed=True)
            self.clicked.emit(self._module_id)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 — Qt naming
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = False
            if not MOTION_REDUCED:
                self._update_base_style(hovered=self._hovered)
        super().mouseReleaseEvent(event)

    # -- Public accessors --------------------------------------------------

    @property
    def module_id(self) -> str:
        return self._module_id

    @property
    def module_label(self) -> str:
        return self._module_label
