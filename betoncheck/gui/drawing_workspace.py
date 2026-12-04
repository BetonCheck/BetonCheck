"""A shared graphic and inspector layout for calculation editors."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QTabWidget, QVBoxLayout, QWidget

from betoncheck.gui.element_visualization import ElementVisualization


class DrawingWorkspace(QWidget):
    def __init__(self, inspector: QTabWidget, drawing: ElementVisualization | None, parent=None):
        super().__init__(parent)
        self.inspector = inspector
        self.drawing = drawing
        self.drawing_tab = None
        self.split = False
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
        self.divider.setStretchFactor(0, 3)
        self.divider.setStretchFactor(1, 2)
        self.drawing_host.hide()

        self.drawing_tab = QWidget()
        self.tab_layout = QVBoxLayout(self.drawing_tab)
        self.tab_layout.setContentsMargins(0, 0, 0, 0)
        self.tab_layout.addWidget(drawing)
        inspector.insertTab(2, self.drawing_tab, "Skica")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.drawing is not None:
            wide = event.size().width() >= (760 if self.split else 800)
            if wide != self.split:
                self.set_split(wide)

    def set_split(self, wide: bool):
        index = self.inspector.indexOf(self.drawing_tab)
        if wide:
            self.drawing_layout.addWidget(self.drawing)
            self.drawing_host.show()
            self.inspector.setTabVisible(index, False)
            available = self.width()
            right_width = max(335, min(520, round(available * 0.39)))
            self.divider.setSizes([available - right_width, right_width])
        else:
            self.tab_layout.addWidget(self.drawing)
            self.inspector.setTabVisible(index, True)
            self.drawing_host.hide()
        self.drawing.show()
        self.split = wide

    def show_drawing(self):
        if self.drawing_tab is not None and not self.split:
            self.inspector.setCurrentWidget(self.drawing_tab)
