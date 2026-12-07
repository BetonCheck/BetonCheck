"""A shared graphic and inspector layout for calculation editors."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QScrollArea, QSplitter, QTabWidget, QVBoxLayout, QWidget

from betoncheck.gui.element_visualization import ElementVisualization
from betoncheck.gui.ui_language import localize_tab
from betoncheck.gui.workspace_icons import workspace_icon


class DrawingWorkspace(QWidget):
    inspector_width_changed = Signal(int)
    def __init__(self, inspector: QTabWidget, drawing: ElementVisualization | None, parent=None):
        super().__init__(parent)
        self.inspector = inspector
        self.drawing = drawing
        self.drawing_tab = None
        self.split = False
        self.inspector_width = 0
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
        self.drawing_host.setMinimumWidth(300)
        self.drawing_layout = QVBoxLayout(self.drawing_host)
        self.drawing_layout.setContentsMargins(0, 0, 0, 0)
        self.divider.addWidget(self.drawing_host)
        self.divider.addWidget(inspector)
        self.divider.setStretchFactor(0, 1)
        self.divider.setStretchFactor(1, 0)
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
        drawing.inspector_toggle.toggled.connect(self._toggle_inspector)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.drawing is not None:
            wide = event.size().width() >= (760 if self.split else 800)
            if wide != self.split:
                self.set_split(wide)
            self.drawing.set_compact_viewport(not wide and event.size().height() < 235)

    def set_split(self, wide: bool):
        index = self.inspector.indexOf(self.drawing_tab)
        if wide:
            self.drawing_layout.addWidget(self.drawing)
            self.drawing_host.show()
            self.inspector.setTabVisible(index, False)
            self.drawing.inspector_toggle.show()
            self._toggle_inspector(self.drawing.inspector_toggle.isChecked())
        else:
            self.drawing.inspector_toggle.hide()
            self.inspector.show()
            self.tab_layout.addWidget(self.drawing)
            self.inspector.setTabVisible(index, True)
            self.drawing_host.hide()
        self.drawing.show()
        self.split = wide

    def _toggle_inspector(self, visible):
        self.inspector.setVisible(visible)
        if visible:
            available = self.width()
            preferred = self.inspector_width or max(320, min(470, round(available * 0.38)))
            right_width = min(preferred, max(270, available - 300))
            self.divider.setSizes([available - right_width, right_width])

    def _remember_width(self, *_):
        if self.split and self.drawing.inspector_toggle.isChecked():
            self.inspector_width = self.divider.sizes()[1]
            self.inspector_width_changed.emit(self.inspector_width)

    def show_drawing(self):
        if self.drawing_tab is not None and not self.split:
            self.inspector.setCurrentWidget(self.drawing_tab)
