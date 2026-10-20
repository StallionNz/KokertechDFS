"""Build the Qt stylesheet (QSS) from design tokens.

Qt doesn't support CSS transitions, so motion values from tokens are
only used in code (QPropertyAnimation).  This module produces a static
stylesheet that covers colors, typography, borders, and widget-specific
styling.

Usage::

    from kokertechdfs.theme.qss import build_stylesheet
    app.setStyleSheet(build_stylesheet())
"""

from __future__ import annotations

from kokertechdfs.theme.tokens import COLORS, FONT_FAMILY, FONT_SIZE_MD, FONT_SIZE_SM


def build_stylesheet(theme_name: str | None = None, zoom: float = 1.0) -> str:
    """Return the complete QSS stylesheet for the selected theme and zoom factor."""
    if theme_name is not None:
        from kokertechdfs.theme.tokens import set_theme

        set_theme(theme_name)
    c = COLORS
    font_md = max(10, int(FONT_SIZE_MD * zoom))
    font_sm = max(9, int(FONT_SIZE_SM * zoom))
    return f"""
/* ── Global ──────────────────────────────────────────────────────── */
* {{
    font-family: {FONT_FAMILY};
    font-size: {font_md}px;
    color: {c["text_primary"]};
    selection-background-color: {c["accent"]};
    selection-color: {c["text_on_accent"]};
}}

QMainWindow {{
    background-color: {c["bg_base"]};
}}

QWidget {{
    background-color: transparent;
}}

/* ── Scroll bars ────────────────────────────────────────────────── */
QScrollBar:vertical {{
    background: {c["bg_surface"]};
    width: 8px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {c["accent_dim"]};
    min-height: 24px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical:hover {{
    background: {c["accent"]};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
}}

QScrollBar:horizontal {{
    background: {c["bg_surface"]};
    height: 8px;
    margin: 0;
}}
QScrollBar::handle:horizontal {{
    background: {c["accent_dim"]};
    min-width: 24px;
    border-radius: 4px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {c["accent"]};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}

/* ── Labels ─────────────────────────────────────────────────────── */
QLabel {{
    background: transparent;
    padding: 0;
}}

/* ── Buttons ────────────────────────────────────────────────────── */
QPushButton {{
    background-color: {c["bg_elevated"]};
    border: 1px solid {c["border"]};
    border-radius: 4px;
    padding: 6px 16px;
    color: {c["text_primary"]};
}}
QPushButton:hover {{
    background-color: {c["bg_hover"]};
    border-color: {c["accent"]};
}}
QPushButton:pressed {{
    background-color: {c["bg_selected"]};
}}
QPushButton:disabled {{
    color: {c["text_dim"]};
    border-color: {c["border"]};
}}

/* ── Line edit / text input ─────────────────────────────────────── */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: {c["bg_input"]};
    border: 1px solid {c["border"]};
    border-radius: 3px;
    padding: 4px 8px;
    color: {c["text_primary"]};
    selection-background-color: {c["accent"]};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:on {{
    border-color: {c["accent"]};
}}

QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox QAbstractItemView {{
    background-color: {c["bg_elevated"]};
    border: 1px solid {c["border"]};
    color: {c["text_primary"]};
    selection-background-color: {c["bg_selected"]};
}}

/* ── Check box ──────────────────────────────────────────────────── */
QCheckBox {{
    spacing: 8px;
    color: {c["text_primary"]};
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid {c["border"]};
    border-radius: 3px;
    background-color: {c["bg_input"]};
}}
QCheckBox::indicator:checked {{
    background-color: {c["accent"]};
    border-color: {c["accent"]};
}}

/* ── Plain text (log viewer) ────────────────────────────────────── */
QPlainTextEdit {{
    background-color: {c["bg_input"]};
    border: 1px solid {c["border"]};
    border-radius: 3px;
    color: {c["accent"]};
    font-family: {FONT_FAMILY};
    font-size: {FONT_SIZE_SM}px;
}}

/* ── Tree view (result data) ────────────────────────────────────── */
QTreeView {{
    background-color: {c["bg_surface"]};
    border: 1px solid {c["border"]};
    border-radius: 3px;
    color: {c["text_primary"]};
    alternate-background-color: {c["bg_elevated"]};
}}
QTreeView::item {{
    padding: 2px 4px;
}}
QTreeView::item:selected {{
    background-color: {c["bg_selected"]};
    color: {c["accent"]};
}}
QTreeView::branch {{
    background: {c["bg_surface"]};
}}

/* ── Table view (forensic grid) ─────────────────────────────────── */
QTableView, QTableWidget {{
    background-color: {c["bg_surface"]};
    border: 1px solid {c["border"]};
    border-radius: 3px;
    gridline-color: {c["border"]};
    color: {c["text_primary"]};
    alternate-background-color: {c["bg_elevated"]};
    selection-background-color: {c["bg_selected"]};
    selection-color: {c["accent"]};
}}
QTableView::item, QTableWidget::item {{
    padding: 4px 6px;
}}
QHeaderView::section {{
    background-color: {c["bg_elevated"]};
    color: {c["text_secondary"]};
    padding: 4px 8px;
    border: 1px solid {c["border"]};
    font-weight: bold;
    font-size: {font_sm}px;
}}

/* ── Tab widget ─────────────────────────────────────────────────── */
QTabWidget::pane {{
    border: 1px solid {c["border"]};
    background: {c["bg_surface"]};
}}
QTabBar::tab {{
    background: {c["bg_elevated"]};
    border: 1px solid {c["border"]};
    border-bottom: none;
    padding: 6px 16px;
    color: {c["text_secondary"]};
}}
QTabBar::tab:selected {{
    background: {c["bg_surface"]};
    color: {c["accent"]};
    border-bottom: 2px solid {c["accent"]};
}}

/* ── Dock widget (device panel) ─────────────────────────────────── */
QDockWidget {{
    color: {c["text_primary"]};
}}
QDockWidget::title {{
    background: {c["bg_elevated"]};
    padding: 6px;
    border-bottom: 1px solid {c["border"]};
}}

/* ── Splitter ───────────────────────────────────────────────────── */
QSplitter::handle {{
    background: {c["border"]};
}}
QSplitter::handle:horizontal {{
    width: 1px;
}}
QSplitter::handle:vertical {{
    height: 1px;
}}

/* ── Menu bar ───────────────────────────────────────────────────── */
QMenuBar {{
    background: {c["bg_elevated"]};
    border-bottom: 1px solid {c["border"]};
    color: {c["text_primary"]};
}}
QMenuBar::item:selected {{
    background: {c["bg_selected"]};
}}
QMenu {{
    background: {c["bg_elevated"]};
    border: 1px solid {c["border"]};
    color: {c["text_primary"]};
}}
QMenu::item:selected {{
    background: {c["bg_selected"]};
}}

/* ── Tool tip ───────────────────────────────────────────────────── */
QToolTip {{
    background: {c["bg_elevated"]};
    border: 1px solid {c["accent"]};
    color: {c["text_primary"]};
    padding: 4px;
}}

/* ── Status bar ─────────────────────────────────────────────────── */
QStatusBar {{
    background: {c["bg_elevated"]};
    border-top: 1px solid {c["border"]};
    color: {c["text_secondary"]};
    font-size: {FONT_SIZE_SM}px;
}}

/* ── Scroll area ────────────────────────────────────────────────── */
QScrollArea {{
    border: none;
    background: transparent;
}}

/* ── Module window specific ─────────────────────────────────────── */
#moduleTitle {{
    font-size: 20px;
    font-weight: bold;
    color: {c["text_primary"]};
    padding: 4px 0 8px 0;
    border-bottom: 2px solid {c["accent_dim"]};
    margin-bottom: 4px;
}}

/* ── Result view specific ───────────────────────────────────────── */
#resultBanner {{
    font-size: {FONT_SIZE_SM}px;
    font-weight: bold;
    padding: 8px 12px;
    border-radius: 4px;
    border-left: 3px solid {c["accent"]};
    background: {c["bg_surface"]};
    color: {c["text_primary"]};
}}

#openReportButton {{
    min-width: 130px;
    padding: 6px 16px;
    border: 1px solid {c["accent_dim"]};
    border-radius: 4px;
    background: {c["bg_elevated"]};
    color: {c["text_primary"]};
}}
#openReportButton:hover {{
    background: {c["bg_hover"]};
    border-color: {c["accent"]};
}}
#openReportButton:disabled {{
    color: {c["text_dim"]};
    border-color: {c["border"]};
}}

/* ── Export buttons (compact) ──────────────────────────────────── */
#exportJSONButton, #exportHTMLButton, #exportPDFButton, #exportBundleButton {{
    padding: 5px 12px;
    font-size: {FONT_SIZE_SM}px;
    border: 1px solid {c["border"]};
    border-radius: 3px;
    background: {c["bg_elevated"]};
    color: {c["text_secondary"]};
}}
#exportJSONButton:hover, #exportHTMLButton:hover, #exportPDFButton:hover, #exportBundleButton:hover {{
    background: {c["bg_hover"]};
    border-color: {c["accent"]};
    color: {c["text_primary"]};
}}
#exportJSONButton:disabled, #exportHTMLButton:disabled, #exportPDFButton:disabled, #exportBundleButton:disabled {{
    color: {c["text_dim"]};
    border-color: {c["border"]};
}}

/* ── Action list items ────────────────────────────────────────── */
QListWidget {{
    background: {c["bg_surface"]};
    border: 1px solid {c["border"]};
    border-radius: 4px;
    outline: none;
}}
QListWidget::item {{
    padding: 8px 10px;
    border-bottom: 1px solid {c["bg_surface"]};
    color: {c["text_primary"]};
}}
QListWidget::item:selected {{
    background: {c["bg_selected"]};
    color: {c["accent"]};
    border-left: 3px solid {c["accent"]};
}}
QListWidget::item:hover {{
    background: {c["bg_hover"]};
}}
"""
