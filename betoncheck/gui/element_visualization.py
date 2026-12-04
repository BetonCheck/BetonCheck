"""Qt controls and export actions for the shared element diagram."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, QSize, QSizeF, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QHBoxLayout, QLabel, QMenu, QMessageBox, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from betoncheck.core.models import Element
from betoncheck.gui.export_file import choose_export_path, export_label, save_export
from betoncheck.reporting.element_diagram import HEIGHT, WIDTH, VIEW_LABELS, ElementDiagram, element_views


class ElementVisualization(QWidget):
    @staticmethod
    def supports(task_id: str) -> bool:
        return bool(element_views(task_id))

    def __init__(self, definition):
        super().__init__()
        self.setObjectName("plotPanel")
        self.definition = definition
        self.element: Element | None = None
        self.preview: SketchPreview | None = None
        self.diagram = ElementDiagram(definition, None)
        modes = element_views(definition.meta.id)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        toolbar = QHBoxLayout()
        self.mode = QComboBox()
        self.mode.setAccessibleName("Pogled elementa")
        for mode in modes:
            self.mode.addItem(VIEW_LABELS[mode], mode)
        if len(modes) > 1:
            toolbar.addWidget(self.mode)
        else:
            self.mode.hide()
            heading = QLabel(VIEW_LABELS[modes[0]])
            heading.setObjectName("sectionTitle")
            toolbar.addWidget(heading)
        toolbar.addStretch()
        self.enlarge = QPushButton("Povečaj")
        self.enlarge.setToolTip("Odpri večji prikaz skice")
        self.enlarge.clicked.connect(self.open_preview)
        toolbar.addWidget(self.enlarge)
        self.export = self.export_button(self)
        toolbar.addWidget(self.export)
        layout.addLayout(toolbar)

        self.canvas = SketchCanvas(self.definition)
        layout.addWidget(self.canvas, 1)
        self.caption = _caption_label()
        layout.addWidget(self.caption)
        self.mode.currentIndexChanged.connect(self.update_view)

    def export_button(self, parent: QWidget) -> QPushButton:
        export = QPushButton("Izvoz skice", parent)
        menu = QMenu(export)
        menu.addAction("Kopiraj kot sliko", self.copy_image)
        menu.addAction("Shrani PNG …", lambda: self.save_image(parent, "PNG"))
        menu.addAction("Shrani SVG …", lambda: self.save_image(parent, "SVG"))
        export.setMenu(menu)
        return export

    def set_element(self, element: Element | None):
        self.element = element
        self.diagram = ElementDiagram(self.definition, element)
        self.update_view()

    def update_view(self):
        mode = self.mode.currentData()
        self.canvas.set_diagram(self.diagram, mode)
        self.caption.setText("\n".join(filter(None, self.diagram.caption(mode))))
        self.canvas.setAccessibleDescription(self.caption.text())
        self.enlarge.setEnabled(self.element is not None)
        self.export.setEnabled(self.element is not None)
        if self.preview is not None and self.preview.isVisible():
            self.preview.update_diagram(self.diagram, mode, self.caption.text())

    def show_mode(self, mode: str):
        index = self.mode.findData(mode)
        if index >= 0:
            self.mode.setCurrentIndex(index)

    def open_preview(self):
        if self.element is None:
            return
        if self.preview is None:
            self.preview = SketchPreview(self)
        self.preview.update_diagram(self.diagram, self.mode.currentData(), self.caption.text())
        self.preview.show()
        self.preview.raise_()
        self.preview.activateWindow()

    def _export_svg(self, parent: QWidget) -> bytes | None:
        data = self.diagram.svg(self.mode.currentData())
        if data is None:
            QMessageBox.information(parent, "Izvoz skice", "Za izvoz skice preverite geometrijske vnose.")
        return data

    def copy_image(self):
        parent = self.preview if self.preview is not None and self.preview.isVisible() else self
        if (data := self._export_svg(parent)) is not None:
            QApplication.clipboard().setImage(_bitmap(data))

    def save_image(self, parent: QWidget, extension: str):
        data = self._export_svg(parent)
        if data is None or self.element is None:
            return
        name = export_label(self.element.name)
        safe_name = f"Skica-{name}" if name else "Skica"
        suffix = "." + extension.lower()
        path = choose_export_path(parent, f"Shrani skico {extension}", safe_name + suffix,
                                  suffix, f"{extension} (*{suffix})")
        if path is None:
            return

        def write(file):
            if extension == "SVG":
                return file.write(data) == len(data)
            return _bitmap(data).save(file, "PNG")

        save_export(parent, "Izvoz skice", path, write)


class SketchPreview(QDialog):
    def __init__(self, owner: ElementVisualization):
        super().__init__(owner)
        self.resize(930, 650)
        self.setMinimumSize(420, 350)
        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()
        self.zoom = QComboBox()
        self.zoom.setAccessibleName("Povečava skice")
        for label, scale in (("Prilagodi oknu", 0), ("100 %", 1), ("150 %", 1.5), ("200 %", 2), ("300 %", 3)):
            self.zoom.addItem(label, scale)
        self.zoom.currentIndexChanged.connect(self.update_zoom)
        toolbar.addWidget(self.zoom)
        toolbar.addStretch()
        self.export = owner.export_button(self)
        toolbar.addWidget(self.export)
        close = QPushButton("Zapri", self)
        close.clicked.connect(self.close)
        toolbar.addWidget(close)
        layout.addLayout(toolbar)
        self.viewport = QScrollArea(self)
        self.viewport.setWidgetResizable(True)
        self.canvas = SketchCanvas(owner.definition)
        self.viewport.setWidget(self.canvas)
        layout.addWidget(self.viewport, 1)
        self.caption = _caption_label()
        layout.addWidget(self.caption)

    def update_diagram(self, diagram: ElementDiagram, mode: str, caption: str):
        name = diagram.element.name if diagram.element else "Skica"
        self.setWindowTitle(f"{name} · {VIEW_LABELS[mode]}")
        self.caption.setText(caption)
        self.canvas.setAccessibleDescription(caption)
        self.canvas.set_diagram(diagram, mode)
        self.export.setEnabled(diagram.element is not None)

    def update_zoom(self):
        scale = self.zoom.currentData()
        self.canvas.setMinimumSize(int(WIDTH * scale), max(116, int(HEIGHT * scale)))


class SketchCanvas(QWidget):
    def __init__(self, definition):
        super().__init__()
        self.definition = definition
        self.diagram = None
        self.mode = None
        self.needs_render = True
        self.schematic = QSvgRenderer(self)
        self.setMinimumHeight(116)
        self.setAccessibleName("Skica obravnavanega elementa")

    def set_diagram(self, diagram: ElementDiagram, mode: str):
        self.diagram = diagram
        self.mode = mode
        self.needs_render = True
        self.update()

    def sizeHint(self):
        return QSize(WIDTH, HEIGHT)

    def paintEvent(self, _event):
        if self.diagram is None:
            return
        if self.needs_render:
            diagram = ElementDiagram(self.definition, self.diagram.element, dark=True)
            data = diagram.svg(self.mode, preview=True)
            self.schematic.load(QByteArray(data or b""))
            self.needs_render = False
        if self.schematic.isValid():
            frame = QRectF(self.rect()).adjusted(1, 1, -1, -1)
            size = QSizeF(WIDTH, HEIGHT).scaled(frame.size(), Qt.KeepAspectRatio)
            box = QRectF(frame.center().x() - size.width() / 2, frame.center().y() - size.height() / 2,
                         size.width(), size.height())
            with QPainter(self) as painter:
                painter.fillRect(self.rect(), QColor("#101c2c"))
                painter.setRenderHint(QPainter.Antialiasing)
                self.schematic.render(painter, box)


def _caption_label() -> QLabel:
    caption = QLabel()
    caption.setObjectName("mutedLabel")
    caption.setTextFormat(Qt.PlainText)
    caption.setWordWrap(True)
    caption.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return caption


def _bitmap(data: bytes) -> QImage:
    renderer = QSvgRenderer(QByteArray(data))
    image = QImage(WIDTH * 3, HEIGHT * 3, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    with QPainter(image) as painter:
        painter.setRenderHint(QPainter.Antialiasing)
        renderer.render(painter)
    return image
