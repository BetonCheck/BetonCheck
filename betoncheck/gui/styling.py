from __future__ import annotations

UI_METRICS: dict[str, int] = {
    "pane_outer_margin": 14,
    "pane_gap": 14,
    "pane_vertical_spacing": 10,
    "side_panel_content_width": 300,
    "side_panel_padding": 14,
    "right_panel_padding": 12,
}


THEME_STYLES: dict[str, str] = {
    "dark": """
            QWidget {
                background: #212A33;
                color: #dbdbdb;
            }
            QMainWindow {
                background: #151b21;
                color: #dbdbdb;
            }
            QLabel {
                color: #dbdbdb;
                background: transparent;
            }
            QWidget#topMenuContainer {
                background: #283340;
            }
            QWidget#customTitleBar {
                background: #283340;
                border-bottom: none;
            }
            QWidget#customTitleRightHost {
                background: #283340;
            }
            QLabel#customTitleLabel {
                color: #dbdbdb;
                font-weight: 600;
                background: transparent;
            }
            QLabel#customTitleIcon {
                background: transparent;
            }
            QToolButton#titleBarControl, QToolButton#titleBarClose {
                background: #283340;
                color: #dbdbdb;
                border: 1px solid transparent;
                border-radius: 0px;
                padding: 0px;
            }
            QToolButton#titleBarControl:hover {
                background: #636363;
                color: #1a1a1a;
                border-color: transparent;
            }
            QToolButton#titleBarControl:pressed {
                background: #8e9399;
                color: #000000;
                border-color: transparent;
            }
            QToolButton#titleBarClose:hover {
                background: #d34c4c;
                color: #ffffff;
                border-color: transparent;
            }
            QToolButton#titleBarClose:pressed {
                background: #b54141;
                color: #ffffff;
                border-color: transparent;
            }
            QMenuBar#appMenuBar {
                background: #283340;
                border-bottom: 1px solid #3b3b3b;
                padding: 4px 8px;
            }
            QMenuBar#appMenuBar::item {
                padding: 6px 10px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                border-bottom-left-radius: 0px;
                border-bottom-right-radius: 0px;
                background: transparent;
                color: #dbdbdb;
            }
            QMenuBar#appMenuBar::item:selected {
                background: #636363;
                color: #ffffff;
            }
            QMenu {
                background: #212A33;
                color: #dbdbdb;
                border: 1px solid #3b3b3b;
                padding: 0px;
                margin: 0px;
            }
            QMenu::item {
                padding: 7px 22px 7px 12px;
                border-radius: 0px;
            }
            QMenu::item:selected {
                background: #636363;
            }
            QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
                background: #111b27;
                color: #e7eef6;
                border: 1px solid #2f4256;
                selection-background-color: #2a4058;
                selection-color: #f7fbff;
            }
            QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {
                color: #8aa0b6;
                background: #0f1720;
                border: 1px solid #263647;
            }
            QHeaderView::section {
                background: #13202d;
                color: #e6eef7;
                border: 1px solid #2b3a4d;
                padding: 4px 6px;
            }
            QTabWidget#workspaceTabs::pane {
                border-left: 1px solid #2b3a4d;
                border-right: 1px solid #2b3a4d;
                border-bottom: 1px solid #2b3a4d;
                border-top: none;
                border-radius: 0px;
                background: #25313d;
                top: 0px;
            }
            QTabWidget#workspaceTabs QTabBar {
                qproperty-drawBase: 0;
                background: #25313d;
                border: none;
            }
            QTabWidget#workspaceTabs QTabBar::tab {
                background: #182430;
                color: #aabdd0;
                border: 1px solid #2b3a4d;
                border-bottom: none;
                padding: 8px 40px 8px 12px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
            }
            QTabWidget#workspaceTabs QTabBar::tab:selected {
                background: #212A33;
                color: #f2f6fb;
            }
            QTabWidget#workspaceTabs QTabBar::tab:hover {
                background: #2a3c50;
            }
            QTabWidget#workspaceTabs QTabBar::close-button {
                image: url("__CLOSE_ICON__");
                subcontrol-origin: padding;
                subcontrol-position: right;
                width: 12px;
                height: 12px;
                margin-right: 5px;
            }
            QTabWidget#workspaceTabs QTabBar::close-button:hover {
                background: transparent;
                border-radius: 0px;
            }
            QTabWidget#taskTabs::pane {
                border: 1px solid #2b3a4d;
                border-top-left-radius: 10px;
                border-top-right-radius: 10px;
                border-bottom-left-radius: 0px;
                border-bottom-right-radius: 10px;
                background: #0f1720;
                bottom: -1px;
            }
            QTabWidget#taskTabs QTabBar::tab {
                background: #1f2d3c;
                color: #aabdd0;
                border: 1px solid #2b3a4d;
                border-top: none;
                padding: 8px 42px 8px 12px;
                margin-right: 4px;
                border-top-left-radius: 0px;
                border-top-right-radius: 0px;
                border-bottom-left-radius: 8px;
                border-bottom-right-radius: 8px;
            }
            QTabWidget#taskTabs QTabBar::tab:selected {
                background: #0f1720;
                color: #f2f6fb;
            }
            QTabWidget#taskTabs QTabBar::tab:hover {
                background: #2a3c50;
            }
            QTabWidget#taskTabs QTabBar::close-button {
                image: url("__CLOSE_ICON__");
                subcontrol-origin: padding;
                subcontrol-position: right;
                width: 12px;
                height: 12px;
                right: 14px;
            }
            QTabWidget#taskTabs QTabBar::close-button:hover {
                background: transparent;
                border-radius: 0px;
            }
            QSplitter::handle {
                background: #2b3a4d;
                width: 1px;
            }
            QSplitter#projectPaneSplitter::handle {
                background: transparent;
            }
            QTreeWidget, QListWidget {
                background: #111b27;
                color: #d7e1ec;
                border: 1px solid #2b3a4d;
                border-radius: 10px;
                outline: 0;
                padding: 4px;
                alternate-background-color: #142232;
                selection-background-color: #2a4058;
                selection-color: #f2f6fb;
            }
            QTreeWidget#projectTree QHeaderView::section {
                background: #111b27;
                color: #d7e1ec;
                border: none;
                padding: 2px 2px 8px 2px;
            }
            QTreeWidget::item, QListWidget::item {
                border-radius: 6px;
                padding: 6px;
                margin: 1px;
            }
            QTreeWidget::item:selected, QListWidget::item:selected {
                background: #2a4058;
                color: #f2f6fb;
            }
            QTreeWidget::item:disabled, QListWidget::item:disabled {
                color: #90a4b9;
            }
            QPushButton {
                background: #162331;
                color: #d7e1ec;
                border: 1px solid #314457;
                border-radius: 10px;
                padding: 8px 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #1f3145;
                border-color: #3f5670;
            }
            QPushButton:pressed {
                background: #2b3f57;
            }
            QPushButton:disabled {
                color: #71849a;
                background: #111b27;
                border-color: #28384b;
            }
            QLabel#startTitle {
                font-size: 24px;
                font-weight: 700;
                color: #f2f6fb;
            }
            QLabel#sectionTitle {
                font-size: 14px;
                font-weight: 700;
                color: #bccbda;
                margin-top: 4px;
                margin-bottom: 2px;
            }
            QWidget#leftPanel, QWidget#rightPanel {
                background: #111b27;
                border: 1px solid #2b3a4d;
                border-radius: 12px;
            }
            QPushButton#exampleCard {
                background: #162331;
                border: 1px dashed #36506a;
                border-radius: 12px;
            }
            QPushButton#panePlusButton {
                background: transparent;
                border: none;
                color: #a8bdd3;
                font-size: 18px;
                font-weight: 600;
                padding: 0px;
            }
            QPushButton#panePlusButton:hover {
                color: #f2f6fb;
                background: transparent;
                border: none;
            }
            QPushButton#panePlusButton:pressed {
                color: #ffffff;
                background: transparent;
                border: none;
            }
            QToolButton#dockAllButton, QToolButton#dockBackButton {
                background: transparent;
                border: none;
                padding: 0px;
            }
            QToolButton#dockAllButton:hover, QToolButton#dockBackButton:hover {
                background: #213246;
                border: 1px solid #3a5168;
                border-radius: 6px;
            }
            """,
    "light": """
            QMainWindow {
                background:  #d4d4d4;
                color: #000000;
            }
            QWidget#topMenuContainer {
                background: #e3e3e3;
            }
            QWidget#customTitleBar {
                background: #e3e3e3;
                border-bottom: none;
            }
            QWidget#customTitleRightHost {
                background: #e3e3e3;
            }
            QLabel#customTitleLabel {
                color: #000000;
                font-weight: 600;
                background: transparent;
            }
            QLabel#customTitleIcon {
                background: transparent;
            }
            QToolButton#titleBarControl, QToolButton#titleBarClose {
                background: transparent;
                color: #000000;
                border: 1px solid transparent;
                border-radius: 0px;
                padding: 0px;
            }
            QToolButton#titleBarControl:hover {
                background: #c9c9c9;
                color: #1a1a1a;
                border-color: transparent;
            }
            QToolButton#titleBarControl:pressed {
                background: #ababab;
                color: #000000;
                border-color: transparent;
            }
            QToolButton#titleBarClose:hover {
                background: #e81123;
                color: #ffffff;
                border-color: transparent;
            }
            QToolButton#titleBarClose:pressed {
                background: #bf0f1d;
                color: #ffffff;
                border-color: transparent;
            }
            QMenuBar#appMenuBar {
                background: #e3e3e3;
                border-bottom: 1px solid #999999;
                padding: 4px 8px;
            }
            QMenuBar#appMenuBar::item {
                padding: 6px 10px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                border-bottom-left-radius: 0px;
                border-bottom-right-radius: 0px;
                background: transparent;
                color: #000000;
            }
            QMenuBar#appMenuBar::item:selected {
                background: #c7c7c7;
                color: #000000;
            }
            QMenu {
                background: #f4f6f9;
                color: #000000;
                border: 1px solid #8f8f8f;
                padding: 0px;
                margin: 0px;
            }
            QMenu::item {
                padding: 7px 22px 7px 12px;
                border-radius: 0px;
            }
            QMenu::item:selected {
                background: #e7ebf0;
            }
            QTabWidget#workspaceTabs::pane {
                border-left: 1px solid #dbe2ea;
                border-right: 1px solid #dbe2ea;
                border-bottom: 1px solid #dbe2ea;
                border-top: none;
                border-radius: 0px;
                background: #e3e3e3;
                top: 0px;
            }
            QTabWidget#workspaceTabs QTabBar {
                qproperty-drawBase: 0;
                border: none;
            }
            QTabWidget#workspaceTabs QTabBar::tab {
                background: #e7ecf3;
                color: #243447;
                border: 1px solid #dbe2ea;
                border-bottom: none;
                padding: 8px 40px 8px 12px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
            }
            QTabWidget#workspaceTabs QTabBar::tab:selected {
                background: #e3e3e3;
                color: #0f172a;
            }
            QTabWidget#workspaceTabs QTabBar::tab:hover {
                background: #dde6f1;
            }
            QTabWidget#workspaceTabs QTabBar::close-button {
                image: url("__CLOSE_ICON__");
                subcontrol-origin: padding;
                subcontrol-position: right;
                width: 12px;
                height: 12px;
                margin-right: 5px;
            }
            QTabWidget#workspaceTabs QTabBar::close-button:hover {
                background: #e2e8f0;
                border-radius: 2px;
            }
            QTabWidget#taskTabs::pane {
                border: 1px solid #dbe2ea;
                border-top-left-radius: 10px;
                border-top-right-radius: 10px;
                border-bottom-left-radius: 0px;
                border-bottom-right-radius: 10px;
                background: #ffffff;
                bottom: -1px;
            }
            QTabWidget#taskTabs QTabBar::tab {
                background: #e7ecf3;
                color: #243447;
                border: 1px solid #dbe2ea;
                border-top: none;
                padding: 8px 42px 8px 12px;
                margin-right: 4px;
                border-top-left-radius: 0px;
                border-top-right-radius: 0px;
                border-bottom-left-radius: 8px;
                border-bottom-right-radius: 8px;
            }
            QTabWidget#taskTabs QTabBar::tab:selected {
                background: #ffffff;
                color: #0f172a;
            }
            QTabWidget#taskTabs QTabBar::tab:hover {
                background: #dde6f1;
            }
            QTabWidget#taskTabs QTabBar::close-button {
                image: url("__CLOSE_ICON__");
                subcontrol-origin: padding;
                subcontrol-position: right;
                width: 12px;
                height: 12px;
                right: 14px;
            }
            QTabWidget#taskTabs QTabBar::close-button:hover {
                background: #e2e8f0;
                border-radius: 2px;
            }
            QSplitter::handle {
                background: #e5eaf1;
                width: 1px;
            }
            QSplitter#projectPaneSplitter::handle {
                background: transparent;
            }
            QTreeWidget, QListWidget {
                background: #ffffff;
                border: 1px solid #dbe2ea;
                border-radius: 10px;
                outline: 0;
                padding: 4px;
            }
            QTreeWidget#projectTree QHeaderView::section {
                background: #ffffff;
                color: #1f2937;
                border: none;
                padding: 2px 2px 8px 2px;
            }
            QTreeWidget::item, QListWidget::item {
                border-radius: 6px;
                padding: 6px;
                margin: 1px;
            }
            QTreeWidget::item:selected, QListWidget::item:selected {
                background: #dce9ff;
                color: #0f172a;
            }
            QPushButton {
                background: #ffffff;
                color: #1f2937;
                border: 1px solid #cfd9e5;
                border-radius: 10px;
                padding: 8px 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #f4f8ff;
                border-color: #b7c8df;
            }
            QPushButton:pressed {
                background: #eaf1fb;
            }
            QPushButton:disabled {
                color: #95a1b1;
                background: #f4f6f8;
                border-color: #dfe5ec;
            }
            QLabel#startTitle {
                font-size: 24px;
                font-weight: 700;
                color: #0f172a;
            }
            QLabel#sectionTitle {
                font-size: 14px;
                font-weight: 700;
                color: #334155;
                margin-top: 4px;
                margin-bottom: 2px;
            }
            QWidget#leftPanel, QWidget#rightPanel {
                background: #f8fafc;
                border: 1px solid #dbe2ea;
                border-radius: 12px;
            }
            QPushButton#exampleCard {
                background: #f8fbff;
                border: 1px dashed #c8d7ea;
                border-radius: 12px;
            }
            QPushButton#panePlusButton {
                background: transparent;
                border: none;
                color: #324860;
                font-size: 18px;
                font-weight: 600;
                padding: 0px;
            }
            QPushButton#panePlusButton:hover {
                color: #111827;
                background: transparent;
                border: none;
            }
            QPushButton#panePlusButton:pressed {
                color: #0f172a;
                background: transparent;
                border: none;
            }
            QToolButton#dockAllButton, QToolButton#dockBackButton {
                background: transparent;
                border: none;
                padding: 0px;
            }
            QToolButton#dockAllButton:hover, QToolButton#dockBackButton:hover {
                background: #eef3fa;
                border: 1px solid #d4dbe5;
                border-radius: 6px;
            }
            """,
}
