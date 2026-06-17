from __future__ import annotations

UI_METRICS: dict[str, int] = {
    "pane_outer_margin": 16,
    "pane_gap": 14,
    "pane_vertical_spacing": 12,
    "side_panel_content_width": 310,
    "side_panel_padding": 16,
    "right_panel_padding": 16,
}


THEME_STYLES: dict[str, str] = {
    "dark": """
            QWidget {
                background: #18191c;
                color: #edf0ef;
                font-size: 10pt;
            }
            QMainWindow {
                background: #101114;
                color: #edf0ef;
            }
            QLabel {
                color: #edf0ef;
                background: transparent;
            }
            QLabel#startTitle {
                font-size: 25px;
                font-weight: 800;
                color: #ffffff;
            }
            QLabel#pageTitle {
                font-size: 20px;
                font-weight: 800;
                color: #ffffff;
            }
            QLabel#sectionTitle {
                font-size: 12px;
                font-weight: 800;
                color: #c9d4d0;
                margin-top: 4px;
                margin-bottom: 2px;
            }
            QLabel#mutedLabel {
                color: #9ba7a4;
                font-size: 10pt;
            }
            QLabel#resultPanel {
                background: #111315;
                color: #edf0ef;
                border: 1px solid #34383a;
                border-left: 4px solid #2f9a8f;
                border-radius: 8px;
                padding: 14px;
                line-height: 140%;
            }
            QWidget#topMenuContainer,
            QWidget#customTitleBar,
            QWidget#customTitleRightHost {
                background: #202225;
            }
            QLabel#customTitleLabel {
                color: #f7f8f8;
                font-weight: 700;
                background: transparent;
            }
            QLabel#customTitleIcon {
                background: transparent;
            }
            QToolButton#titleBarControl, QToolButton#titleBarClose {
                background: transparent;
                color: #f0f2f2;
                border: 1px solid transparent;
                border-radius: 0px;
                padding: 0px;
            }
            QToolButton#titleBarControl:hover {
                background: #313438;
                color: #ffffff;
            }
            QToolButton#titleBarControl:pressed {
                background: #444a4e;
            }
            QToolButton#titleBarClose:hover {
                background: #c43e3e;
                color: #ffffff;
            }
            QToolButton#titleBarClose:pressed {
                background: #9f2f2f;
                color: #ffffff;
            }
            QMenuBar#appMenuBar {
                background: #202225;
                border-bottom: 1px solid #303337;
                padding: 3px 8px 5px 8px;
            }
            QMenuBar#appMenuBar::item {
                padding: 6px 11px;
                border-radius: 6px;
                background: transparent;
                color: #dce2e0;
            }
            QMenuBar#appMenuBar::item:selected {
                background: #303437;
                color: #ffffff;
            }
            QMenu {
                background: #232528;
                color: #edf0ef;
                border: 1px solid #373b3f;
                border-radius: 8px;
                padding: 6px;
                margin: 0px;
            }
            QMenu::item {
                padding: 7px 24px 7px 12px;
                border-radius: 5px;
            }
            QMenu::item:selected {
                background: #33383b;
                color: #ffffff;
            }
            QWidget#startPage,
            QWidget#projectPage {
                background: #101114;
            }
            QWidget#leftPanel {
                background: #1f2222;
                border: 1px solid #343838;
                border-radius: 8px;
            }
            QWidget#rightPanel,
            QWidget#contentCard {
                background: #181b1d;
                border: 1px solid #343838;
                border-radius: 8px;
            }
            QWidget#workspaceHeader,
            QWidget#startHeader {
                background: #181b1d;
                border: 1px solid #343838;
                border-radius: 8px;
            }
            QWidget#taskSidebar {
                background: #1f2222;
                border: 1px solid #343838;
                border-radius: 8px;
            }
            QWidget#formSection {
                background: #151719;
                border: 1px solid #2f3335;
                border-radius: 8px;
            }
            QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
                background: #101214;
                color: #f4f6f5;
                border: 1px solid #393f42;
                border-radius: 7px;
                padding: 7px 9px;
                selection-background-color: #276f6a;
                selection-color: #ffffff;
            }
            QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
            QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
                border: 1px solid #2f9a8f;
                background: #0e1112;
            }
            QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled,
            QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {
                color: #818b89;
                background: #17191b;
                border: 1px solid #2d3033;
            }
            QLineEdit#inlineTabRename {
                background: #0d1012;
                color: #ffffff;
                border: 1px solid #2f9a8f;
                border-radius: 5px;
                padding: 2px 6px;
            }
            QHeaderView::section {
                background: #202426;
                color: #dce4e1;
                border: none;
                border-bottom: 1px solid #353a3d;
                padding: 7px 8px;
                font-weight: 700;
            }
            QTableWidget, QTreeWidget, QListWidget {
                background: #111315;
                color: #dfe6e3;
                border: 1px solid #343838;
                border-radius: 8px;
                outline: 0;
                padding: 4px;
                alternate-background-color: #171a1c;
                selection-background-color: #284b49;
                selection-color: #ffffff;
            }
            QTableWidget::item, QTreeWidget::item, QListWidget::item {
                border-radius: 5px;
                padding: 6px;
                margin: 1px;
            }
            QTableWidget::item:selected, QTreeWidget::item:selected, QListWidget::item:selected {
                background: #285b56;
                color: #ffffff;
            }
            QTreeWidget::branch {
                background: transparent;
            }
            QCheckBox {
                background: transparent;
                color: #dce4e1;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1px solid #51585a;
                background: #111315;
            }
            QCheckBox::indicator:checked {
                background: #2f9a8f;
                border: 1px solid #2f9a8f;
            }
            QPushButton {
                background: #24282a;
                color: #edf0ef;
                border: 1px solid #3c4345;
                border-radius: 7px;
                padding: 8px 13px;
                font-weight: 700;
                min-height: 18px;
            }
            QPushButton:hover {
                background: #2f3537;
                border-color: #4b5658;
            }
            QPushButton:pressed {
                background: #1d2123;
            }
            QPushButton:disabled {
                color: #767f7d;
                background: #1b1e20;
                border-color: #2e3234;
            }
            QPushButton#primaryButton {
                background: #2f9a8f;
                color: #ffffff;
                border: 1px solid #38b7aa;
            }
            QPushButton#primaryButton:hover {
                background: #35aa9e;
                border-color: #48c6ba;
            }
            QPushButton#primaryButton:pressed {
                background: #267d74;
            }
            QPushButton#secondaryButton {
                background: #262b2d;
                color: #e8eeec;
                border: 1px solid #4a5355;
            }
            QPushButton#dangerButton {
                background: #362323;
                color: #ffdede;
                border: 1px solid #704141;
            }
            QPushButton#dangerButton:hover {
                background: #472929;
                border-color: #9d5555;
            }
            QPushButton#exampleCard {
                background: #151719;
                border: 1px solid #343c3d;
                border-left: 4px solid #d38a32;
                border-radius: 8px;
                color: #f4f6f5;
                font-size: 13px;
                font-weight: 800;
                padding: 14px;
                text-align: left;
            }
            QPushButton#exampleCard:hover {
                background: #1d2223;
                border-color: #495255;
                border-left-color: #f0a64b;
            }
            QPushButton#panePlusButton {
                background: #2f9a8f;
                border: 1px solid #40b5aa;
                border-radius: 7px;
                color: #ffffff;
                font-size: 17px;
                font-weight: 800;
                padding: 0px;
            }
            QPushButton#panePlusButton:hover {
                background: #35aa9e;
            }
            QToolButton#dockAllButton, QToolButton#dockBackButton {
                background: transparent;
                border: none;
                padding: 0px;
            }
            QToolButton#dockAllButton:hover, QToolButton#dockBackButton:hover {
                background: #2e3436;
                border: 1px solid #4a5355;
                border-radius: 6px;
            }
            QTabWidget#workspaceTabs::pane {
                border: none;
                background: #101114;
                top: 0px;
            }
            QTabWidget#workspaceTabs QTabBar {
                qproperty-drawBase: 0;
                background: #202225;
                border: none;
            }
            QTabWidget#workspaceTabs QTabBar::tab {
                background: #1a1c1f;
                color: #b9c2bf;
                border: 1px solid #303438;
                border-bottom: none;
                padding: 8px 40px 8px 13px;
                margin-right: 3px;
                border-top-left-radius: 7px;
                border-top-right-radius: 7px;
            }
            QTabWidget#workspaceTabs QTabBar::tab:selected {
                background: #101114;
                color: #ffffff;
                border-color: #3c4447;
            }
            QTabWidget#workspaceTabs QTabBar::tab:hover {
                background: #25292c;
            }
            QTabWidget#workspaceTabs QTabBar::close-button,
            QTabWidget#taskTabs QTabBar::close-button {
                image: url("__CLOSE_ICON__");
                subcontrol-origin: padding;
                subcontrol-position: right;
                width: 12px;
                height: 12px;
                margin-right: 6px;
            }
            QTabWidget#workspaceTabs QTabBar::close-button:hover,
            QTabWidget#taskTabs QTabBar::close-button:hover {
                background: transparent;
                border-radius: 2px;
            }
            QTabWidget#taskTabs::pane {
                border: none;
                background: #181b1d;
                bottom: -1px;
            }
            QTabWidget#taskTabs QTabBar {
                qproperty-drawBase: 0;
                background: #181b1d;
            }
            QTabWidget#taskTabs QTabBar::tab {
                background: #24282a;
                color: #b9c2bf;
                border: 1px solid #343b3d;
                padding: 8px 40px 8px 13px;
                margin-right: 4px;
                border-bottom-left-radius: 7px;
                border-bottom-right-radius: 7px;
            }
            QTabWidget#taskTabs QTabBar::tab:selected {
                background: #101214;
                color: #ffffff;
                border-color: #424a4d;
            }
            QTabWidget#taskTabs QTabBar::tab:hover {
                background: #2d3335;
            }
            QSplitter::handle {
                background: #101114;
                width: 10px;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 10px;
                margin: 2px;
            }
            QScrollBar::handle:vertical {
                background: #3c4244;
                border-radius: 5px;
                min-height: 36px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            """,
    "light": """
            QWidget {
                background: #f4f6f4;
                color: #18201f;
                font-size: 10pt;
            }
            QMainWindow {
                background: #edf1ef;
                color: #18201f;
            }
            QLabel {
                color: #18201f;
                background: transparent;
            }
            QLabel#startTitle {
                font-size: 25px;
                font-weight: 800;
                color: #12201e;
            }
            QLabel#pageTitle {
                font-size: 20px;
                font-weight: 800;
                color: #12201e;
            }
            QLabel#sectionTitle {
                font-size: 12px;
                font-weight: 800;
                color: #485653;
                margin-top: 4px;
                margin-bottom: 2px;
            }
            QLabel#mutedLabel {
                color: #66736f;
                font-size: 10pt;
            }
            QLabel#resultPanel {
                background: #f8fbfa;
                color: #17211f;
                border: 1px solid #d7e0dd;
                border-left: 4px solid #247c73;
                border-radius: 8px;
                padding: 14px;
                line-height: 140%;
            }
            QWidget#topMenuContainer,
            QWidget#customTitleBar,
            QWidget#customTitleRightHost {
                background: #f7f8f6;
            }
            QLabel#customTitleLabel {
                color: #12201e;
                font-weight: 700;
                background: transparent;
            }
            QLabel#customTitleIcon {
                background: transparent;
            }
            QToolButton#titleBarControl, QToolButton#titleBarClose {
                background: transparent;
                color: #12201e;
                border: 1px solid transparent;
                border-radius: 0px;
                padding: 0px;
            }
            QToolButton#titleBarControl:hover {
                background: #e4e9e6;
                color: #12201e;
            }
            QToolButton#titleBarControl:pressed {
                background: #d2dad6;
            }
            QToolButton#titleBarClose:hover {
                background: #d83d3d;
                color: #ffffff;
            }
            QToolButton#titleBarClose:pressed {
                background: #b43030;
                color: #ffffff;
            }
            QMenuBar#appMenuBar {
                background: #f7f8f6;
                border-bottom: 1px solid #d6dfdc;
                padding: 3px 8px 5px 8px;
            }
            QMenuBar#appMenuBar::item {
                padding: 6px 11px;
                border-radius: 6px;
                background: transparent;
                color: #1b2a27;
            }
            QMenuBar#appMenuBar::item:selected {
                background: #e7eeeb;
                color: #0f1715;
            }
            QMenu {
                background: #ffffff;
                color: #18201f;
                border: 1px solid #cfd9d6;
                border-radius: 8px;
                padding: 6px;
                margin: 0px;
            }
            QMenu::item {
                padding: 7px 24px 7px 12px;
                border-radius: 5px;
            }
            QMenu::item:selected {
                background: #eef5f2;
                color: #12201e;
            }
            QWidget#startPage,
            QWidget#projectPage {
                background: #edf1ef;
            }
            QWidget#leftPanel {
                background: #ffffff;
                border: 1px solid #d5dfdb;
                border-radius: 8px;
            }
            QWidget#rightPanel,
            QWidget#contentCard {
                background: #ffffff;
                border: 1px solid #d5dfdb;
                border-radius: 8px;
            }
            QWidget#workspaceHeader,
            QWidget#startHeader {
                background: #ffffff;
                border: 1px solid #d5dfdb;
                border-radius: 8px;
            }
            QWidget#taskSidebar {
                background: #ffffff;
                border: 1px solid #d5dfdb;
                border-radius: 8px;
            }
            QWidget#formSection {
                background: #f8fbfa;
                border: 1px solid #dbe4e1;
                border-radius: 8px;
            }
            QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
                background: #ffffff;
                color: #14201d;
                border: 1px solid #c9d5d1;
                border-radius: 7px;
                padding: 7px 9px;
                selection-background-color: #d9eeeb;
                selection-color: #14201d;
            }
            QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
            QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
                border: 1px solid #247c73;
                background: #ffffff;
            }
            QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled,
            QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {
                color: #8a9692;
                background: #f2f5f4;
                border: 1px solid #dbe2df;
            }
            QLineEdit#inlineTabRename {
                background: #ffffff;
                color: #12201e;
                border: 1px solid #247c73;
                border-radius: 5px;
                padding: 2px 6px;
            }
            QHeaderView::section {
                background: #eef4f1;
                color: #26322f;
                border: none;
                border-bottom: 1px solid #d8e2df;
                padding: 7px 8px;
                font-weight: 700;
            }
            QTableWidget, QTreeWidget, QListWidget {
                background: #ffffff;
                color: #18201f;
                border: 1px solid #d5dfdb;
                border-radius: 8px;
                outline: 0;
                padding: 4px;
                alternate-background-color: #f8fbfa;
                selection-background-color: #d9eeeb;
                selection-color: #12201e;
            }
            QTableWidget::item, QTreeWidget::item, QListWidget::item {
                border-radius: 5px;
                padding: 6px;
                margin: 1px;
            }
            QTableWidget::item:selected, QTreeWidget::item:selected, QListWidget::item:selected {
                background: #d5ebe7;
                color: #12201e;
            }
            QTreeWidget::branch {
                background: transparent;
            }
            QCheckBox {
                background: transparent;
                color: #26322f;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1px solid #a9b9b4;
                background: #ffffff;
            }
            QCheckBox::indicator:checked {
                background: #247c73;
                border: 1px solid #247c73;
            }
            QPushButton {
                background: #ffffff;
                color: #18201f;
                border: 1px solid #cbd8d4;
                border-radius: 7px;
                padding: 8px 13px;
                font-weight: 700;
                min-height: 18px;
            }
            QPushButton:hover {
                background: #f6faf8;
                border-color: #aebfba;
            }
            QPushButton:pressed {
                background: #e8f0ed;
            }
            QPushButton:disabled {
                color: #8b9793;
                background: #f3f6f5;
                border-color: #dbe3e0;
            }
            QPushButton#primaryButton {
                background: #247c73;
                color: #ffffff;
                border: 1px solid #247c73;
            }
            QPushButton#primaryButton:hover {
                background: #2b9085;
                border-color: #2b9085;
            }
            QPushButton#primaryButton:pressed {
                background: #1d655e;
            }
            QPushButton#secondaryButton {
                background: #ffffff;
                color: #1b2a27;
                border: 1px solid #afbeb9;
            }
            QPushButton#dangerButton {
                background: #fff7f6;
                color: #9a2f2f;
                border: 1px solid #e0b9b6;
            }
            QPushButton#dangerButton:hover {
                background: #ffedeb;
                border-color: #d79591;
            }
            QPushButton#exampleCard {
                background: #f8fbfa;
                border: 1px solid #d7e2df;
                border-left: 4px solid #d98d28;
                border-radius: 8px;
                color: #17211f;
                font-size: 13px;
                font-weight: 800;
                padding: 14px;
                text-align: left;
            }
            QPushButton#exampleCard:hover {
                background: #ffffff;
                border-color: #bccdc8;
                border-left-color: #bf6f18;
            }
            QPushButton#panePlusButton {
                background: #247c73;
                border: 1px solid #247c73;
                border-radius: 7px;
                color: #ffffff;
                font-size: 17px;
                font-weight: 800;
                padding: 0px;
            }
            QPushButton#panePlusButton:hover {
                background: #2b9085;
                border-color: #2b9085;
            }
            QToolButton#dockAllButton, QToolButton#dockBackButton {
                background: transparent;
                border: none;
                padding: 0px;
            }
            QToolButton#dockAllButton:hover, QToolButton#dockBackButton:hover {
                background: #eef4f1;
                border: 1px solid #cbd8d4;
                border-radius: 6px;
            }
            QTabWidget#workspaceTabs::pane {
                border: none;
                background: #edf1ef;
                top: 0px;
            }
            QTabWidget#workspaceTabs QTabBar {
                qproperty-drawBase: 0;
                background: #f7f8f6;
                border: none;
            }
            QTabWidget#workspaceTabs QTabBar::tab {
                background: #e9efec;
                color: #40504c;
                border: 1px solid #d4dedb;
                border-bottom: none;
                padding: 8px 40px 8px 13px;
                margin-right: 3px;
                border-top-left-radius: 7px;
                border-top-right-radius: 7px;
            }
            QTabWidget#workspaceTabs QTabBar::tab:selected {
                background: #edf1ef;
                color: #12201e;
                border-color: #c7d4cf;
            }
            QTabWidget#workspaceTabs QTabBar::tab:hover {
                background: #f4f8f6;
            }
            QTabWidget#workspaceTabs QTabBar::close-button,
            QTabWidget#taskTabs QTabBar::close-button {
                image: url("__CLOSE_ICON__");
                subcontrol-origin: padding;
                subcontrol-position: right;
                width: 12px;
                height: 12px;
                margin-right: 6px;
            }
            QTabWidget#workspaceTabs QTabBar::close-button:hover,
            QTabWidget#taskTabs QTabBar::close-button:hover {
                background: transparent;
                border-radius: 2px;
            }
            QTabWidget#taskTabs::pane {
                border: none;
                background: #ffffff;
                bottom: -1px;
            }
            QTabWidget#taskTabs QTabBar {
                qproperty-drawBase: 0;
                background: #ffffff;
            }
            QTabWidget#taskTabs QTabBar::tab {
                background: #eef4f1;
                color: #40504c;
                border: 1px solid #d4dedb;
                padding: 8px 40px 8px 13px;
                margin-right: 4px;
                border-bottom-left-radius: 7px;
                border-bottom-right-radius: 7px;
            }
            QTabWidget#taskTabs QTabBar::tab:selected {
                background: #ffffff;
                color: #12201e;
                border-color: #c3d1cc;
            }
            QTabWidget#taskTabs QTabBar::tab:hover {
                background: #f6faf8;
            }
            QSplitter::handle {
                background: #edf1ef;
                width: 10px;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 10px;
                margin: 2px;
            }
            QScrollBar::handle:vertical {
                background: #c1ceca;
                border-radius: 5px;
                min-height: 36px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            """,
}
