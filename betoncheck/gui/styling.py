from __future__ import annotations

from string import Template


UI_METRICS = {
    "pane_gap": 5,
    "side_panel_content_width": 286,
    "side_panel_padding": 12,
}

PALETTES = {
    "light": {
        "window": "#e9edf3", "chrome": "#f0f3f8", "panel": "#f7f9fc", "surface": "#ffffff",
        "raised": "#e9eef6", "edge": "#c8d3e2", "soft_edge": "#dce4ef", "text": "#17273e",
        "muted": "#4c5f78", "accent": "#154eab", "focus": "#3676cf", "hover": "#dce8f8",
        "selected": "#d6e5fa", "button": "#1857b6", "button_hover": "#104594", "scroll": "#9caec6",
        "pass_bg": "#e7f2eb", "pass_fg": "#235637", "error_bg": "#fceaea", "error": "#a12934",
        "warn": "#845214", "done_bg": "#e1ecfd",
    },
    "dark": {
        "window": "#121b28", "chrome": "#182334", "panel": "#192637", "surface": "#202e41",
        "raised": "#25354b", "edge": "#3e526d", "soft_edge": "#30425a", "text": "#e6eefb",
        "muted": "#a8bad2", "accent": "#9ec4ff", "focus": "#649cf1", "hover": "#2b4668",
        "selected": "#304d74", "button": "#225cac", "button_hover": "#306fc6", "scroll": "#5c7495",
        "pass_bg": "#213a33", "pass_fg": "#b6ebca", "error_bg": "#482933", "error": "#ffb5b4",
        "warn": "#f8c677", "done_bg": "#223c5d",
    },
}


_STYLESHEET = Template("""
QWidget {
    color: $text;
    background-color: $window;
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
    font-size: 19px;
    font-weight: 600;
}
QLabel#startTitle {
    font-size: 29px;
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
QToolButton#titleBarClose:hover { background: #ad263b; color: white; }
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
QPushButton#primaryButton, QPushButton#panePlusButton {
    background: $button;
    border-color: $button;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#primaryButton:hover, QPushButton#panePlusButton:hover { background: $button_hover; }
QPushButton#primaryButton:disabled { background: $raised; border-color: $edge; color: $muted; }
QPushButton#dangerButton { color: $error; }
QPushButton#panePlusButton { padding: 0; font-size: 17px; }
QToolButton#dockBackButton, QToolButton#dockAllButton, QToolButton#navigatorClose {
    padding: 0;
    border: 0;
    background: transparent;
}
QToolButton#navigatorClose:hover { background: $hover; }
QWidget#commandStrip {
    background: $panel;
    border-bottom: 1px solid $edge;
}
QWidget#commandGroup { background: transparent; border-right: 1px solid $soft_edge; }
QLabel#commandGroupName { color: $muted; font-size: 11px; }
QToolButton#workspaceCommand {
    background: transparent;
    border: 1px solid transparent;
    padding: 2px 6px;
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
QTabBar { qproperty-drawBase: 0; background: $chrome; }
QTabBar::tab {
    background: $chrome;
    color: $muted;
    border: 1px solid $edge;
    padding: 5px 10px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background: $surface;
    color: $text;
    border-top: 2px solid $focus;
}
QTabBar::tab:hover { background: $hover; }
QTabWidget#workspaceTabs::pane { border-top: 1px solid $edge; }
QTabWidget#taskTabs::pane { border-bottom: 1px solid $edge; }
QTabWidget#workspaceTabs > QTabBar::tab, QTabWidget#taskTabs > QTabBar::tab { padding-left: 12px; }
QTabWidget#taskTabs > QTabBar::tab:selected { border-top: 1px solid $edge; border-bottom: 2px solid $focus; }
QTabBar::close-button {
    image: url(__CLOSE_ICON__);
    width: 13px;
    height: 13px;
    margin-right: 4px;
}
QTabBar QToolButton { padding: 1px; }
QTabWidget#calculationSections::pane { border-top: 1px solid $edge; }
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

THEME_STYLES = {name: _STYLESHEET.substitute(palette) for name, palette in PALETTES.items()}
