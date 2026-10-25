"""Smoke tests for module grid rendering, search filtering, and card clicks.

These tests verify that:
- The grid renders one card per public module
- Search filtering works (case-insensitive substring)
- Cards are clickable and emit the module id
- Grid renders within budget
"""

from __future__ import annotations

import os
import time

import pytest

pytestmark = pytest.mark.gui


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication


def _left_click(widget):
    """Simulate a left-click on a widget using a proper QMouseEvent."""
    event = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress,
        QPointF(widget.rect().center()),
        QPointF(widget.rect().center()),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    widget.mousePressEvent(event)


def _visible_card_count(grid) -> int:
    """Count cards placed in the grid layout by _layout_cards.

    In offscreen mode without show(), Qt's isVisible() always returns
    False for child widgets.  Instead we count layout items — each card
    added by _layout_cards is a layout item.
    """
    return grid._grid_layout.count()


# ---------------------------------------------------------------------------
# Catalog fixtures
# ---------------------------------------------------------------------------

_SAMPLE_MODULES = [
    {
        "id": "credentials",
        "label": "Credentials",
        "actions": [
            {
                "id": "credentials.gesture",
                "label": "Gesture",
                "fields": [],
                "requires_device": False,
                "confirm": False,
                "hidden": False,
                "capability": None,
            },
            {
                "id": "credentials.keystore",
                "label": "Keystore",
                "fields": [],
                "requires_device": False,
                "confirm": False,
                "hidden": False,
                "capability": None,
            },
        ],
    },
    {
        "id": "device",
        "label": "Device",
        "actions": [
            {
                "id": "device.list",
                "label": "List",
                "fields": [],
                "requires_device": False,
                "confirm": False,
                "hidden": False,
                "capability": None,
            },
        ],
    },
    {
        "id": "exploit",
        "label": "Exploit",
        "actions": [
            {
                "id": "exploit.chain.execute",
                "label": "Execute Chain",
                "fields": [],
                "requires_device": True,
                "confirm": True,
                "hidden": False,
                "capability": {"status": "poc-only", "requirements": "...", "notes": "..."},
            },
        ],
    },
    {
        "id": "hidden_mod",
        "label": "Hidden",
        "hidden": True,
        "actions": [],
    },
]


class TestModuleCard:
    """Verify individual module cards."""

    def test_card_creation(self, qapp):
        """ModuleCard renders from catalog data."""
        from kokertechdfs.ui.module_card import ModuleCard

        module = _SAMPLE_MODULES[0]  # credentials
        card = ModuleCard(module)
        assert card.module_id == "credentials"
        assert card.module_label == "Credentials"

    def test_card_click_emits_signal(self, qapp):
        """Clicking a card emits clicked(module_id)."""
        from kokertechdfs.ui.module_card import ModuleCard

        card = ModuleCard(_SAMPLE_MODULES[0])
        received = []
        card.clicked.connect(lambda mid: received.append(mid))
        _left_click(card)
        assert received == ["credentials"]

    def test_card_capability_badge(self, qapp):
        """Exploit module shows POC badge."""
        from kokertechdfs.ui.module_card import ModuleCard

        card = ModuleCard(_SAMPLE_MODULES[2])  # exploit
        assert card._capability == "poc-only"

    def test_card_action_count(self, qapp):
        """Card shows correct action count."""
        from kokertechdfs.ui.module_card import ModuleCard

        card = ModuleCard(_SAMPLE_MODULES[0])  # 2 actions
        assert card._action_count == 2


class TestModuleGrid:
    """Verify the grid widget."""

    def test_grid_renders_cards(self, qapp):
        """Grid renders one card per public module (skips hidden)."""
        from kokertechdfs.ui.main_window import _ModuleGrid

        grid = _ModuleGrid()
        grid.set_modules(_SAMPLE_MODULES)

        # 3 public modules → 3 cards in the grid
        assert len(grid._cards) == 3
        assert _visible_card_count(grid) == 3

    def test_grid_render_time(self, qapp):
        """Grid renders 17 modules within budget."""
        from kokertechdfs.ui.main_window import _ModuleGrid

        modules = [
            {
                "id": f"mod_{i}",
                "label": f"Module {i}",
                "actions": [
                    {
                        "id": f"mod_{i}.act",
                        "label": "Act",
                        "fields": [],
                        "requires_device": False,
                        "confirm": False,
                        "hidden": False,
                        "capability": None,
                    }
                ],
            }
            for i in range(17)
        ]

        grid = _ModuleGrid()
        t0 = time.monotonic()
        grid.set_modules(modules)
        elapsed_ms = (time.monotonic() - t0) * 1000

        assert len(grid._cards) == 17
        assert _visible_card_count(grid) == 17
        assert elapsed_ms < 500, f"Grid render took {elapsed_ms:.1f} ms (budget: 500 ms)"

    def test_grid_search_filter(self, qapp):
        """Search text filters cards by label (case-insensitive)."""
        from kokertechdfs.ui.main_window import _ModuleGrid

        grid = _ModuleGrid()
        grid.set_modules(_SAMPLE_MODULES)

        grid._filter_cards("cred")
        # Only "credentials" matches → 1 card in layout
        assert _visible_card_count(grid) == 1

    def test_grid_search_case_insensitive(self, qapp):
        """Search is case-insensitive."""
        from kokertechdfs.ui.main_window import _ModuleGrid

        grid = _ModuleGrid()
        grid.set_modules(_SAMPLE_MODULES)

        grid._filter_cards("EXPLOIT")
        assert _visible_card_count(grid) == 1

    def test_grid_empty_search_shows_all(self, qapp):
        """Clearing the search shows all modules again."""
        from kokertechdfs.ui.main_window import _ModuleGrid

        grid = _ModuleGrid()
        grid.set_modules(_SAMPLE_MODULES)

        grid._filter_cards("cred")
        grid._filter_cards("")  # clear
        assert _visible_card_count(grid) == 3

    def test_grid_no_match(self, qapp):
        """No matches shows the empty-state label (no cards)."""
        from kokertechdfs.ui.main_window import _ModuleGrid

        grid = _ModuleGrid()
        grid.set_modules(_SAMPLE_MODULES)

        grid._filter_cards("zzzznonexistent")
        # All cards removed from layout; only the empty-state label remains
        # (or 0 if empty label hasn't been created yet)
        assert _visible_card_count(grid) <= 1  # 0 or 1 (empty label)

    def test_grid_click_propagates(self, qapp):
        """Clicking a card propagates module_id through the grid signal."""
        from kokertechdfs.ui.main_window import _ModuleGrid

        grid = _ModuleGrid()
        grid.set_modules(_SAMPLE_MODULES)

        received = []
        grid.module_clicked.connect(lambda mid: received.append(mid))

        card = grid._cards[0]
        _left_click(card)
        assert received == [card.module_id]


class TestGridNoRebuildLoop:
    """Re-applying the same catalog must not rebuild the grid.

    The launcher's catalog poll previously re-applied the catalog every
    50 ms forever, rebuilding all cards (and briefly turning them into
    top-level windows) in an endless popup loop.
    """

    def test_same_catalog_keeps_cards_and_panel(self, qapp):
        """Identical re-apply keeps the same card and device panel objects."""
        from kokertechdfs.ui.main_window import MainWindow

        catalog = {"modules": _SAMPLE_MODULES}
        window = MainWindow(catalog=catalog)
        grid = window.get_grid()
        first_cards = tuple(grid._cards)
        first_panel = window.get_device_panel()

        # Emulate the launcher's poll tick on an already-loaded catalog.
        window.set_full_catalog(catalog)
        window.set_device_provider(None)  # already attached → no rebuild
        window._populate_grid()

        assert tuple(grid._cards) == first_cards
        assert window.get_device_panel() is first_panel

    def test_no_transient_top_level_windows_on_reapply(self, qapp):
        """Re-applying the catalog leaves no card as a top-level window.

        Counted by type rather than by identity: ``topLevelWidgets()`` holds
        every window in the process, so comparing ``id()`` sets also asserted
        that no unrelated widget was collected between the two reads — and a
        collected widget's id can be reused. A card that becomes top-level is
        the regression itself: it happens when a rebuild detaches the old cards
        before deleting them, which is what flashed as a popup.
        """

        from kokertechdfs.ui.main_window import MainWindow
        from kokertechdfs.ui.module_card import ModuleCard

        catalog = {"modules": _SAMPLE_MODULES}
        window = MainWindow(catalog=catalog)
        window.show()
        qapp.processEvents()

        def stray_cards() -> list[str]:
            return [
                widget.module_id
                for widget in QApplication.topLevelWidgets()
                if isinstance(widget, ModuleCard)
            ]

        assert stray_cards() == []
        window.set_full_catalog(catalog)
        # Inspect before deferred deletes run: a rebuild would leave the
        # old cards as transient top-level windows right now.
        assert stray_cards() == []


class TestMainWindowIntegration:
    """Verify MainWindow end-to-end with catalog data."""

    def test_main_window_grid_populated(self, qapp):
        """MainWindow populates the grid from catalog."""
        from kokertechdfs.ui.main_window import MainWindow

        catalog = {"modules": _SAMPLE_MODULES}
        window = MainWindow(catalog=catalog)

        grid = window.get_grid()
        assert len(grid._cards) == 3
        assert _visible_card_count(grid) == 3

    def test_main_window_search_works(self, qapp):
        """Search bar in MainWindow filters the grid."""
        from kokertechdfs.ui.main_window import MainWindow

        catalog = {"modules": _SAMPLE_MODULES}
        window = MainWindow(catalog=catalog)

        grid = window.get_grid()
        grid.search_bar.setText("exploit")

        assert _visible_card_count(grid) == 1

    def test_main_window_module_click_signal(self, qapp):
        """Clicking a card emits module_clicked on MainWindow."""
        from kokertechdfs.ui.main_window import MainWindow

        catalog = {"modules": _SAMPLE_MODULES}
        window = MainWindow(catalog=catalog)

        received = []
        window.module_clicked.connect(lambda mid: received.append(mid))

        grid = window.get_grid()
        card = grid._cards[0]
        _left_click(card)
        assert len(received) == 1
        assert received[0] == card.module_id
