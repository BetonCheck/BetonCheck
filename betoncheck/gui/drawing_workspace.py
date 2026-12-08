"""A shared graphic and inspector layout for calculation editors."""
from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import QPushButton, QScrollArea, QSplitter, QTabWidget, QVBoxLayout, QWidget

from betoncheck.gui.element_visualization import ElementVisualization
from betoncheck.gui.ui_language import localize, localize_tab
from betoncheck.gui.workspace_icons import workspace_icon
from betoncheck.localization import tr


DRAWING_MINIMUM = 300
INSPECTOR_MINIMUM = 390
DEFAULT_INSPECTOR_SHARE = 0.40


class DrawingWorkspace(QWidget):
    inspector_share_changed = Signal(float)
    def __init__(self, inspector: QTabWidget, drawing: ElementVisualization | None, parent=None):
        super().__init__(parent)
        self.inspector = inspector
        self.drawing = drawing
        self.drawing_tab = None
        self.split = False
        self.inspector_share = DEFAULT_INSPECTOR_SHARE
        self.inspector_focused = False
        self.focus_button = None
        self.content_width = None
        self._inspector_page = inspector.currentWidget()
        self._prefer_drawing = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        if drawing is None:
            layout.addWidget(inspector)
            return
        self.divider = QSplitter(Qt.Horizontal)
        self.divider.setHandleWidth(5)
        self.divider.setChildrenCollapsible(False)
        layout.addWidget(self.divider)

        self.drawing_host = QWidget()
        self.drawing_host.setObjectName("plotPanel")
        self.drawing_host.setMinimumWidth(DRAWING_MINIMUM)
        self.drawing_layout = QVBoxLayout(self.drawing_host)
        self.drawing_layout.setContentsMargins(0, 0, 0, 0)
        self.divider.addWidget(self.drawing_host)
        self.divider.addWidget(inspector)
        self.divider.setStretchFactor(0, 1)
        self.divider.setStretchFactor(1, 1)
        self.divider.splitterMoved.connect(self._remember_width)
        self.drawing_host.hide()

        self.drawing_tab = QScrollArea()
        self.drawing_tab.setWidgetResizable(True)
        compact_host = QWidget()
        self.drawing_tab.setWidget(compact_host)
        self.tab_layout = QVBoxLayout(compact_host)
        self.tab_layout.setContentsMargins(0, 0, 0, 0)
        self.tab_layout.addWidget(drawing)
        localize_tab(inspector, self.drawing_tab, "Skica", workspace_icon("section"), position=2)
        inspector.currentChanged.connect(self._remember_inspector_page)
        inspector.tabBarClicked.connect(self._remember_inspector_page)
        drawing.inspector_toggle.toggled.connect(self._toggle_inspector)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.drawing is not None:
            wide = event.size().width() >= (760 if self.split else 800)
            if wide != self.split:
                self.set_split(wide)
            elif wide:
                self._size_panes(event.size().width())
            self.drawing.set_compact_viewport(not wide and event.size().height() < 235)

    def set_split(self, wide: bool):
        if self.drawing_tab is None or wide == self.split:
            return
        self.split = wide
        index = self.inspector.indexOf(self.drawing_tab)
        if wide:
            self._prefer_drawing = self.inspector.currentWidget() is self.drawing_tab
            self.drawing_layout.addWidget(self.drawing)
            self.inspector.setMinimumWidth(INSPECTOR_MINIMUM)
            with QSignalBlocker(self.inspector):
                self.inspector.setTabVisible(index, False)
                if self._inspector_page is not None and self.inspector.indexOf(self._inspector_page) >= 0:
                    self.inspector.setCurrentWidget(self._inspector_page)
            self.drawing.inspector_toggle.show()
        else:
            show_drawing = not self.inspector_focused and (self._prefer_drawing or not self.drawing.inspector_toggle.isChecked())
            self.drawing.inspector_toggle.hide()
            self.inspector.setMinimumWidth(0)
            self.inspector.show()
            self.tab_layout.addWidget(self.drawing)
            with QSignalBlocker(self.inspector):
                self.inspector.setTabVisible(index, True)
                if show_drawing:
                    self.inspector.setCurrentWidget(self.drawing_tab)
        self._update_panes()
        self.drawing.show()

    def _remember_inspector_page(self, index):
        page = self.inspector.widget(index)
        if page is not None and page is not self.drawing_tab:
            self._inspector_page = page
            self._prefer_drawing = False
            self.refresh_split()

    def _toggle_inspector(self, _visible):
        self._update_panes()

    def make_focus_button(self):
        button = QPushButton()
        button.setIcon(workspace_icon("navigator"))
        button.setCheckable(True)
        button.toggled.connect(self.set_inspector_focus)
        self.focus_button = button
        self._update_focus_button()
        return button

    def set_inspector_focus(self, focused):
        self.inspector_focused = focused
        self._update_panes()

    def _update_focus_button(self):
        if self.focus_button is not None:
            with QSignalBlocker(self.focus_button):
                self.focus_button.setVisible(self.split or self.inspector_focused)
                self.focus_button.setChecked(self.inspector_focused)
            localize(self.focus_button, "Povrni razdeljeni pogled" if self.inspector_focused else "Razširi rezultate")

    def _update_panes(self):
        self._update_focus_button()
        if self.drawing is not None:
            self.drawing_host.setVisible(self.split and not self.inspector_focused)
            self.inspector.setVisible(not self.split or self.inspector_focused or self.drawing.inspector_toggle.isChecked())
            self._size_panes(self.width())

    def _size_panes(self, width):
        if self.split and not self.inspector_focused and self.drawing.inspector_toggle.isChecked():
            available = width - self.divider.handleWidth()
            preferred = round(available * self.inspector_share)
            if self.content_width is not None and self.inspector_share == DEFAULT_INSPECTOR_SHARE:
                preferred = max(preferred, min(self.content_width(), round(available * 0.56)))
            right_width = max(INSPECTOR_MINIMUM, min(preferred, available - DRAWING_MINIMUM))
            self.divider.setSizes([available - right_width, right_width])

    def refresh_split(self):
        self._size_panes(self.width())

    def _remember_width(self, *_):
        if self.split and not self.inspector_focused and self.drawing.inspector_toggle.isChecked():
            left, right = self.divider.sizes()
            if left and right:
                self.inspector_share = right / (left + right)
                self.inspector_share_changed.emit(self.inspector_share)

    def show_drawing(self):
        if self.inspector_focused:
            self.set_inspector_focus(False)
        if self.split:
            self._prefer_drawing = True
        elif self.drawing_tab is not None:
            self.inspector.setCurrentWidget(self.drawing_tab)
