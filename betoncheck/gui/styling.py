from __future__ import annotations

from string import Template
from pathlib import Path

from PySide6.QtGui import QColor, QPalette

from betoncheck.design import COLORS


UI_METRICS = {
    "pane_gap": 5,
    "side_panel_content_width": 286,
}

_STYLESHEET = Template("""
QWidget {
    color: $text;
    font-family: "Segoe UI";
    font-size: 13px;
}
QLabel, QCheckBox, QRadioButton, QToolButton {
    background-color: transparent;
}
QLabel:disabled, QCheckBox:disabled, QToolButton:disabled {
    color: $muted;
}
QLabel#pageTitle {
    font-size: 17px;
    font-weight: 600;
}
QLabel#startTitle {
    font-size: 24px;
    font-weight: 600;
}
QLabel#sectionTitle {
    font-size: 13px;
    font-weight: 600;
}
QLabel#mutedLabel, QLabel#workspaceSaveState, QLabel#workspaceStatusProject {
    color: $muted;
}
QLabel#workspaceSaveState[dirty="true"] { color: $warn; font-weight: 600; }
QLabel#fieldGroupHeading {
    background: $raised;
    color: $accent;
    font-weight: 600;
    padding: 5px 8px;
    border-bottom: 1px solid $soft_edge;
}
QWidget#customTitleBar, QWidget#topMenuContainer, QMenuBar#appMenuBar {
    background: $chrome;
}
QLabel#customTitleLabel { font-weight: 600; }
QToolButton#titleBarControl, QToolButton#titleBarClose {
    color: $text;
    border: none;
    padding: 0;
}
QToolButton#titleBarControl:hover { background: $hover; }
QToolButton#titleBarClose:hover { background: $error; color: $surface; }
QMenuBar {
    border-bottom: 1px solid $edge;
    padding: 0 7px;
}
QMenuBar::item { padding: 4px 11px; background: transparent; }
QMenuBar::item:selected, QMenu::item:selected { background: $hover; }
QMenu {
    background: $surface;
    border: 1px solid $edge;
    padding: 4px 0;
}
QMenu::item { padding: 6px 24px 6px 18px; }
QMenu::separator { height: 1px; margin: 3px 8px; background: $edge; }
QPushButton, QToolButton {
    border: 1px solid $edge;
    background: $panel;
    padding: 5px 10px;
    border-radius: 2px;
}
QPushButton:hover, QToolButton:hover { background: $hover; border-color: $focus; }
QPushButton:checked, QToolButton:checked { background: $selected; border-color: $focus; }
QPushButton:focus, QToolButton:focus, QCheckBox:focus {
    border-color: $focus;
}
QPushButton:disabled, QToolButton:disabled { background: $chrome; border-color: $soft_edge; color: $muted; }
QPushButton#primaryButton {
    background: $button;
    border-color: $highlight;
    color: $text;
    font-weight: 600;
}
QPushButton#primaryButton:hover { background: $button_hover; }
QPushButton#primaryButton:disabled { background: $raised; border-color: $edge; color: $muted; }
QPushButton#dangerButton { color: $error; }
QToolButton#dockBackButton, QToolButton#dockAllButton, QToolButton#navigatorClose {
    padding: 0;
    border: 0;
    background: transparent;
}
QToolButton#navigatorClose:hover { background: $hover; }
QToolBar#commandStrip {
    background: $panel;
    border: 0;
    border-bottom: 1px solid $edge;
    spacing: 3px;
    padding: 3px 6px;
}
QToolBar#commandStrip QToolButton#qt_toolbar_ext_button {
    background-image: url(__OVERFLOW_ICON__);
    background-position: center;
    background-repeat: no-repeat;
}
QToolButton#workspaceCommand {
    background: transparent;
    border: 1px solid transparent;
    padding: 4px 8px;
}
QToolButton#workspaceCommand:hover, QToolButton#workspaceCommand:focus { background: $hover; border-color: $focus; }
QToolButton#workspaceCommand:checked { background: $selected; border-color: $edge; }
QWidget#workspaceStatus, QWidget#calculationCommandBar {
    background: $panel;
    border-top: 1px solid $edge;
}
QWidget#plotPanel { background: $panel; }
QWidget#landingPanel { background: $panel; border: 1px solid $edge; }
QToolButton#templateTile {
    background: $surface;
    border: 1px solid $edge;
    padding: 8px;
    font-size: 15px;
    font-weight: 600;
}
QToolButton#templateTile:hover, QToolButton#templateTile:focus { border-color: $focus; background: $hover; }
QWidget#leftPanel, QWidget#rightPanel, QWidget#taskSidebar, QWidget#contentCard, QWidget#formSection {
    background: $panel;
}
QWidget#leftPanel { border-right: 1px solid $edge; }
QWidget#navigationCaption { background: $raised; border-bottom: 1px solid $edge; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit, QTextBrowser {
    border: 1px solid $edge;
    background: $surface;
    selection-background-color: $selected;
    selection-color: $text;
    padding: 4px 7px;
    border-radius: 2px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus,
QTextEdit:focus, QTextBrowser:focus, QTreeWidget:focus, QTableWidget:focus {
    border-color: $focus;
}
QLineEdit[invalidInput="true"], QComboBox[invalidInput="true"] { border: 2px solid $error; }
QComboBox QAbstractItemView { background: $surface; selection-background-color: $selected; }
QScrollArea { border: 0; background: $panel; }
QTreeWidget, QListWidget, QTableWidget {
    border: 1px solid $edge;
    background: $surface;
    alternate-background-color: $panel;
    selection-background-color: $selected;
    selection-color: $text;
    gridline-color: $soft_edge;
}
QTreeWidget::item, QListWidget::item { min-height: 23px; padding: 1px 5px; }
QTreeWidget::item:hover, QListWidget::item:hover { background: $hover; }
QTreeWidget#projectTree {
    border: none;
    background: $panel;
    alternate-background-color: $panel;
}
QTreeWidget#projectTree::item { min-height: 24px; padding: 1px 3px; }
QHeaderView::section {
    background: $raised;
    color: $text;
    border: none;
    border-bottom: 1px solid $edge;
    border-right: 1px solid $soft_edge;
    padding: 5px 8px;
    font-weight: 600;
}
QTableWidget#calculationResults::item { padding: 0; margin: 0; }
QScrollBar:vertical, QScrollBar:horizontal { background: $chrome; border: none; }
QScrollBar:vertical { width: 10px; }
QScrollBar:horizontal { height: 10px; }
QScrollBar::handle { background: $scroll; border: 2px solid $chrome; min-height: 24px; min-width: 24px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QSplitter::handle:horizontal { background: $edge; width: 5px; }
QSplitter::handle:horizontal:hover { background: $focus; }
QTabWidget::pane { border: 0; background: $panel; }
QTabBar {
    qproperty-drawBase: 0;
    qproperty-iconSize: 16px 16px;
    background: $window;
}
QTabBar::tab {
    background: $window;
    color: $muted;
    border: 1px solid $soft_edge;
    border-radius: 4px;
    min-height: 22px;
    padding: 2px 10px;
    margin: 2px 2px 2px 0;
    font-weight: 500;
}
QTabBar::tab:hover { background: $hover; color: $text; border-color: $edge; }
QTabBar::tab:selected {
    background: $selected;
    color: $accent;
    border-color: $focus;
}
QToolButton#panePlusButton {
    background: $window;
    border: 1px solid $soft_edge;
    border-radius: 4px;
    margin: 2px;
    padding: 0;
}
QToolButton#panePlusButton:hover { background: $hover; border-color: $edge; }
QToolButton#panePlusButton:pressed, QToolButton#panePlusButton:focus { background: $selected; border-color: $focus; }
QToolButton#panePlusButton::menu-indicator { image: none; width: 0; height: 0; }
QMenu#projectTabMenu::item { padding: 5px 16px 5px 10px; }
QTabWidget#workspaceTabs::pane { border-top: 1px solid $edge; }
QTabWidget#taskTabs::pane { border-bottom: 1px solid $edge; }
QTabBar QToolButton { padding: 1px; }
QTabBar QToolButton#tabCloseButton { padding: 0; border: 0; background: transparent; }
QTabBar QToolButton#tabCloseButton:hover { background: $button_hover; border-radius: 3px; }
QTabWidget#calculationSections::pane { border-top: 1px solid $edge; }
QFrame#checkInspection { background: $hover; border: 1px solid $highlight; border-radius: 3px; }
QLabel#inspectionTitle { font-weight: 600; }
QLineEdit[inspectionInput="true"], QComboBox[inspectionInput="true"], QDoubleSpinBox[inspectionInput="true"], QSpinBox[inspectionInput="true"] {
    border: 2px solid $focus; background: $hover;
}
QLineEdit[invalidInput="true"][inspectionInput="true"], QComboBox[invalidInput="true"][inspectionInput="true"] { border-color: $error; }
QLabel#calculationStatus {
    background: $raised;
    color: $muted;
    padding: 5px 8px;
    font-weight: 600;
}
QLabel#calculationStatus[resultState="pass"] { background: $pass_bg; color: $pass_fg; }
QLabel#calculationStatus[resultState="fail"] { background: $error_bg; color: $error; }
QLabel#calculationStatus[resultState="done"] { background: $done_bg; color: $accent; }
QLabel#resultPanel { background: $surface; border: 1px solid $edge; padding: 8px; }
QToolTip { color: $text; background: $surface; border: 1px solid $edge; padding: 4px; }
""")

def apply_application_style(app):
    if app.style().objectName().lower() != "fusion":
        app.setStyle("Fusion")
    palette = QPalette()
    role_colors = {
        QPalette.Window: "window", QPalette.WindowText: "text", QPalette.Base: "surface",
        QPalette.AlternateBase: "window", QPalette.Text: "text", QPalette.Button: "panel",
        QPalette.ButtonText: "text", QPalette.Highlight: "selected", QPalette.HighlightedText: "text",
        QPalette.PlaceholderText: "secondary", QPalette.Link: "accent",
        QPalette.ToolTipBase: "surface", QPalette.ToolTipText: "text",
    }
    for role, name in role_colors.items():
        palette.setColor(role, QColor(COLORS[name]))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        palette.setColor(QPalette.Disabled, role, QColor(COLORS["secondary"]))
    app.setPalette(palette)
    assets = Path(__file__).resolve().parent / "assets"
    style = _STYLESHEET.substitute(COLORS)
    style = style.replace("__OVERFLOW_ICON__", (assets / "toolbar_more.svg").as_posix())
    app.setStyleSheet(style)
