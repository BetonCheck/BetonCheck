"""Qt controls and export actions for the shared element diagram."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QEvent, QMimeData, QPointF, QRectF, QSize, QSizeF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QHBoxLayout, QLabel, QMenu, QMessageBox, QPushButton,
    QLineEdit, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from betoncheck.gui.ui_language import localize, localize_item
from betoncheck.gui.commands import menu_command
from betoncheck.gui.workspace_icons import workspace_icon
from betoncheck.localization import tr
from betoncheck.core.models import Element
from betoncheck.design import COLORS
from betoncheck.gui.export_file import choose_export_path, export_label, save_export
from betoncheck.gui.window_layout import AdaptiveRow, size_dialog
from betoncheck.reporting.element_diagram import HEIGHT, WIDTH, VIEW_LABELS, ElementDiagram, element_views


BAR_GROUPS = (
    ("Spodnja armatura", ("n", "diameter", "a")),
    ("Zgornja armatura", ("nt", "diameter_top", "at")),
    ("Bočni odmik osi palic", ("side_axis",)),
)


class ElementVisualization(QWidget):
    @staticmethod
    def supports(task_id: str) -> bool:
        return bool(element_views(task_id))

    def __init__(self, definition, *, edit_parameter=None):
        super().__init__()
        self.setObjectName("plotPanel")
        self.definition = definition
        self.element: Element | None = None
        self.preview: SketchPreview | None = None
        self.compact_viewport = False
        self.add_to_report = None
        self.diagram = ElementDiagram(definition, None, tr)
        modes = element_views(definition.meta.id)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        edit_controls, view_controls = QWidget(), QWidget()
        toolbar = QHBoxLayout(edit_controls)
        toolbar.setContentsMargins(0, 0, 0, 0)
        view_bar = QHBoxLayout(view_controls)
        view_bar.setContentsMargins(0, 0, 0, 0)
        self.mode = QComboBox()
        localize(self.mode, "Pogled elementa", "setAccessibleName")
        for mode in modes:
            localize_item(self.mode, VIEW_LABELS[mode], mode)
        if len(modes) > 1:
            toolbar.addWidget(self.mode)
        else:
            self.mode.hide()
            heading = localize(QLabel(), VIEW_LABELS[modes[0]])
            heading.setObjectName("sectionTitle")
            toolbar.addWidget(heading)
        self.canvas = SketchCanvas(self.definition, edit_parameter=edit_parameter, owner=self)
        self.parameters = localize(QPushButton(""), "Uredi prerez")
        self.parameters.setMenu(QMenu(self.parameters))
        self.parameters.setIcon(workspace_icon("section"))
        toolbar.addWidget(self.parameters)
        self.inspector_toggle = localize(QPushButton(""), "Lastnosti")
        localize(self.inspector_toggle, "Prikaži ali skrij lastnosti in rezultate", "setToolTip")
        self.inspector_toggle.setCheckable(True)
        self.inspector_toggle.setChecked(True)
        self.inspector_toggle.setIcon(workspace_icon("navigator"))
        self.inspector_toggle.hide()
        toolbar.addWidget(self.inspector_toggle)
        toolbar.addStretch()
        fit = localize(QPushButton(""), "Prilagodi")
        localize(fit, "Prilagodi skico prostoru za risanje", "setToolTip")
        fit.clicked.connect(self.canvas.fit_view)
        view_bar.addWidget(fit)
        self.enlarge = localize(QPushButton(""), "Povečaj")
        localize(self.enlarge, "Odpri večji prikaz skice", "setToolTip")
        self.enlarge.clicked.connect(self.open_preview)
        view_bar.addWidget(self.enlarge)
        self.export = self.export_button(self)
        view_bar.addWidget(self.export)
        view_bar.addStretch()
        row = AdaptiveRow(edit_controls, view_controls)
        row.box.setStretch(0, 1)
        layout.addWidget(row)

        layout.addWidget(self.canvas, 1)
        self.caption = _caption_label()
        layout.addWidget(self.caption)
        self.mode.currentIndexChanged.connect(self.update_view)

    def export_button(self, parent: QWidget) -> QPushButton:
        export = localize(QPushButton("", parent), "Izvoz skice")
        menu = QMenu(export)
        self.add_export_commands(menu, parent)
        export.setMenu(menu)
        return export

    def add_export_commands(self, menu, parent):
        menu_command(menu, "Kopiraj kot sliko", self.copy_image)
        menu_command(menu, "Kopiraj kot SVG", self.copy_svg)
        menu_command(menu, "Shrani PNG …", lambda: self.save_image(parent, "PNG"))
        menu_command(menu, "Shrani SVG …", lambda: self.save_image(parent, "SVG"))

    def copy_svg(self):
        if data := self._export_svg(self):
            clipboard_content = QMimeData()
            clipboard_content.setData("image/svg+xml", QByteArray(data))
            clipboard_content.setImageData(_bitmap(data))
            QApplication.clipboard().setMimeData(clipboard_content)

    def set_element(self, element: Element | None):
        self.element = element
        self.diagram = ElementDiagram(self.definition, element, tr)
        self.update_view()

    def retranslate_ui(self):
        self.update_view()
        if self.canvas.field_key is not None:
            label = self.canvas.field_label(self.canvas.field_key)
            self.canvas.inline.setAccessibleName(label)
            self.canvas.inline.setPlaceholderText(label)

    def update_view(self):
        mode = self.mode.currentData()
        self.canvas.set_diagram(self.diagram, mode)
        menu = self.parameters.menu()
        menu.clear()
        groups = self.canvas.parameter_groups()
        self.parameters.setVisible(bool(groups))
        for title, keys in groups:
            target = menu.addMenu(tr(title)) if len(keys) > 1 else menu
            for key in keys:
                target.addAction(self.canvas.field_label(key), lambda key=key: self.canvas.begin_edit(key))
        lines = list(self.diagram.caption(mode))
        if groups:
            if self.definition.meta.id == "sls_rect":
                lines.append(tr("Kliknite koto ali sloj palic za urejanje."))
            lines.append(tr("Shift med vlečenjem ročice uporabi korak 5 mm. Kolesce poveča pogled, srednji gumb ga premakne."))
        self.full_caption = "\n".join(filter(None, lines))
        self.canvas.setAccessibleDescription(self.full_caption)
        self.caption.setToolTip(self.full_caption)
        self._refresh_caption()
        self.enlarge.setEnabled(self.element is not None)
        self.export.setEnabled(self.element is not None)
        if self.preview is not None and self.preview.isVisible():
            self.preview.update_diagram(self.diagram, mode, self.full_caption)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "full_caption"):
            self._refresh_caption()

    def _refresh_caption(self):
        note, loads = self.diagram.caption(self.mode.currentData())
        compact = self.height() < 260
        self.caption.setWordWrap(not compact)
        self.caption.setVisible(not self.compact_viewport and self.height() >= 170)
        self.caption.setText((loads or note) if compact else self.full_caption)

    def set_compact_viewport(self, compact: bool):
        if compact != self.compact_viewport:
            self.compact_viewport = compact
            self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored if compact else QSizePolicy.Preferred)
            self._refresh_caption()

    def show_mode(self, mode: str):
        index = self.mode.findData(mode)
        if index >= 0:
            self.mode.setCurrentIndex(index)

    def open_preview(self):
        if self.element is None:
            return
        if self.preview is None:
            self.preview = SketchPreview(self)
        self.preview.update_diagram(self.diagram, self.mode.currentData(), self.full_caption)
        self.preview.show()
        self.preview.raise_()
        self.preview.activateWindow()

    def _export_svg(self, parent: QWidget) -> bytes | None:
        data = self.diagram.svg(self.mode.currentData())
        if data is None:
            QMessageBox.information(parent, tr("Izvoz skice"), tr("Za izvoz skice preverite geometrijske vnose."))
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
        safe_name = f"Skica-{name}" if name else tr("Skica")
        suffix = "." + extension.lower()
        path = choose_export_path(parent, f"Shrani skico {extension}", safe_name + suffix,
                                  suffix, f"{extension} (*{suffix})")
        if path is None:
            return

        def write(file):
            if extension == "SVG":
                return file.write(data) == len(data)
            return _bitmap(data).save(file, "PNG")

        save_export(parent, tr("Izvoz skice"), path, write)


class SketchPreview(QDialog):
    def __init__(self, owner: ElementVisualization):
        super().__init__(owner)
        size_dialog(self, 930, 650)
        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()
        self.zoom = QComboBox()
        localize(self.zoom, "Povečava skice", "setAccessibleName")
        for label, scale in (("Prilagodi oknu", 0), ("100 %", 1), ("150 %", 1.5), ("200 %", 2), ("300 %", 3)):
            localize_item(self.zoom, label, scale)
        self.zoom.currentIndexChanged.connect(self.update_zoom)
        toolbar.addWidget(self.zoom)
        toolbar.addStretch()
        self.export = owner.export_button(self)
        toolbar.addWidget(self.export)
        close = localize(QPushButton("", self), "Zapri")
        close.clicked.connect(self.close)
        toolbar.addWidget(close)
        layout.addLayout(toolbar)
        self.viewport = QScrollArea(self)
        self.viewport.setWidgetResizable(True)
        self.canvas = SketchCanvas(owner.definition, owner=owner)
        self.viewport.setWidget(self.canvas)
        layout.addWidget(self.viewport, 1)
        self.caption = _caption_label()
        layout.addWidget(self.caption)

    def update_diagram(self, diagram: ElementDiagram, mode: str, caption: str):
        name = diagram.element.name if diagram.element else tr("Skica")
        self.setWindowTitle(f"{name} · {tr(VIEW_LABELS[mode])}")
        self.caption.setText(caption)
        self.canvas.setAccessibleDescription(caption)
        self.canvas.set_diagram(diagram, mode)
        self.export.setEnabled(diagram.element is not None)

    def update_zoom(self):
        scale = self.zoom.currentData()
        self.canvas.setMinimumSize(int(WIDTH * scale), max(116, int(HEIGHT * scale)))


class SketchCanvas(QWidget):
    def __init__(self, definition, *, edit_parameter=None, owner=None):
        super().__init__()
        self.owner = owner
        self.show_dimensions = True
        self.definition = definition
        self.edit_parameter = edit_parameter
        self.fields = {field.key: field for field in getattr(definition, "fields", ())}
        self.diagram = None
        self.mode = None
        self.preview_diagram = None
        self.scale = 1.0
        self.offset = QPointF()
        self.pan_at = None
        self.drag = None
        self.hovered = None
        self.inspection_target = None
        self.needs_render = True
        self.schematic = QSvgRenderer(self)
        self.inline = QLineEdit(self)
        self.inline.setMaxLength(128)
        self.inline.hide()
        self.inline.installEventFilter(self)
        self.inline.returnPressed.connect(self.commit_edit)
        self.field_key = None
        self.setMouseTracking(True)
        self.setMinimumHeight(75)
        localize(self, "Skica obravnavanega elementa", "setAccessibleName")

    def set_diagram(self, diagram: ElementDiagram, mode: str):
        context_changed = self.diagram is None or self.diagram.element is not diagram.element or self.mode != mode
        self.diagram = diagram
        self.mode = mode
        if context_changed:
            self.close_edit()
            self.drag = None
            self.fit_view()
        self.needs_render = True
        self.update()

    def parameter_groups(self):
        if self.edit_parameter is None or self.mode != "section" or not self.diagram.element:
            return ()
        keys = tuple(key for key in ("b", "h", "D") if key in self.fields)
        groups = ((tr("Geometrija"), keys),) if keys else ()
        if self.definition.meta.id == "sls_rect":
            groups += (*BAR_GROUPS, (tr("Vplivi na prerez"), ("N", "M")))
        return groups

    def field_label(self, key):
        field = self.fields[key]
        return f"{tr(field.label)} [{field.unit}]" if field.unit else tr(field.label)

    def fit_view(self):
        self.scale = 1.0
        self.offset = QPointF()
        self.update()

    def highlight_inspection(self, target):
        self.inspection_target = target
        self.update()

    def inspection_area(self):
        if self.preview_diagram is None or self.inspection_target is None:
            return None
        diagram = self.preview_diagram
        key = self.inspection_target
        if key in ("a", "n", "diameter", "at", "nt", "diameter_top", "side_axis"):
            zone = diagram.bar_zones.get(key in ("at", "nt", "diameter_top"))
            if zone is not None:
                return zone
        return diagram.dimension_labels.get(key) or diagram.inspection_zones.get(key)

    def _box(self):
        frame = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        size = QSizeF(WIDTH, HEIGHT).scaled(frame.size(), Qt.KeepAspectRatio) * self.scale
        return QRectF(frame.center() + self.offset - QPointF(size.width() / 2, size.height() / 2), size)

    def _screen(self, point):
        box = self._box()
        return box.topLeft() + point * (box.width() / WIDTH)

    def _logical(self, point):
        box = self._box()
        return (point - box.topLeft()) * (WIDTH / box.width())

    def _dimension_at(self, point):
        if self.preview_diagram is None or not self.parameter_groups():
            return None
        return next((key for key, rect in self.preview_diagram.dimension_labels.items()
                     if key in self.fields and rect.contains(self._logical(point))), None)

    def _bars_at(self, point):
        if self.preview_diagram is None or not self.parameter_groups():
            return None
        return next((BAR_GROUPS[int(top)] for top, rect in self.preview_diagram.bar_zones.items()
                     if rect.contains(self._logical(point))), None)

    def _parameter_menu(self, point, groups, *, include_view=False):
        menu = QMenu(self)
        for title, keys in groups:
            target = menu.addMenu(tr(title)) if len(groups) > 1 and len(keys) > 1 else menu
            for key in keys:
                menu_command(target, lambda key=key: self.field_label(key), lambda key=key: self.begin_edit(key, point=point))
        if include_view:
            if groups:
                menu.addSeparator()
            menu_command(menu, "Prilagodi pogled", self.fit_view)
            if self.mode not in {"stress", "moment", "deflections"}:
                dimensions = localize(menu.addAction(""), "Prikaži kotirnice")
                dimensions.setCheckable(True)
                dimensions.setChecked(self.show_dimensions)
                dimensions.toggled.connect(self.set_dimensions_visible)
            if self.owner is not None:
                export = localize(menu.addMenu(""), "Izvoz skice", "setTitle")
                self.owner.add_export_commands(export, self)
                if self.owner.add_to_report is not None and self.owner.element is not None:
                    menu_command(menu, "Vključi skice kontrole v poročilo",
                                 lambda: self.owner.add_to_report(self.owner.element))
        menu.exec(self.mapToGlobal(point.toPoint()))
        menu.deleteLater()

    def set_dimensions_visible(self, visible):
        self.show_dimensions = visible
        self.needs_render = True
        self.update()

    def contextMenuEvent(self, event):
        groups = self.parameter_groups()
        if groups or (self.diagram and self.diagram.element):
            self._parameter_menu(QPointF(event.pos()), groups, include_view=True)
        else:
            super().contextMenuEvent(event)

    def _handles(self):
        if self.preview_diagram is None or not self.parameter_groups():
            return {}
        rect = self.preview_diagram.section_rect
        if rect is None:
            return {}
        if "D" in self.fields:
            return {"D": self._screen(QPointF(rect.right(), rect.center().y()))}
        return {key: self._screen(point) for key, point in (
            ("b", QPointF(rect.right(), rect.center().y())),
            ("h", QPointF(rect.center().x(), rect.top())),
        ) if key in self.fields}

    def begin_edit(self, key, *, raw=None, point=None):
        self.field_key = key
        rect = self.preview_diagram.dimension_labels.get(key) if self.preview_diagram else None
        if point is None:
            point = self._screen(rect.center()) if rect is not None else QRectF(self.rect()).center()
        width = min(265, self.width() - 12)
        x = max(6, min(round(point.x() - width / 2), self.width() - width - 6))
        y = max(4, min(round(point.y() - 16), self.height() - 36))
        self.inline.setGeometry(x, y, width, 32)
        self.inline.setAccessibleName(self.field_label(key))
        self.inline.setPlaceholderText(self.field_label(key))
        self.inline.setToolTip(self.field_label(key))
        self._mark_inline_invalid(False)
        self.inline.setText(str(self.diagram.element.inputs.get(key, "") if raw is None else raw))
        self.inline.show()
        self.inline.setFocus()
        self.inline.selectAll()

    def commit_edit(self):
        if self.field_key is None:
            return False
        try:
            self.edit_parameter(self.field_key, self.inline.text())
        except ValueError as exc:
            self._mark_inline_invalid(True)
            self.inline.setToolTip(tr(str(exc)))
            from PySide6.QtWidgets import QToolTip
            QToolTip.showText(self.inline.mapToGlobal(self.inline.rect().bottomLeft()), tr(str(exc)), self.inline)
            return False
        self.close_edit()
        return True

    def close_edit(self):
        self.field_key = None
        self.inline.hide()

    def _mark_inline_invalid(self, invalid: bool):
        self.inline.setProperty("invalidInput", invalid)
        self.inline.style().unpolish(self.inline)
        self.inline.style().polish(self.inline)

    def eventFilter(self, watched, event):
        if watched is self.inline and event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Escape:
                self.close_edit()
                return True
            if event.key() in (Qt.Key_Tab, Qt.Key_Backtab) and self.field_key is not None:
                keys = [key for _, group in self.parameter_groups() for key in group]
                index = keys.index(self.field_key)
                direction = -1 if event.key() == Qt.Key_Backtab else 1
                if self.commit_edit():
                    self.begin_edit(keys[(index + direction) % len(keys)])
                return True
        return super().eventFilter(watched, event)

    def wheelEvent(self, event):
        if self.edit_parameter is None or not self.schematic.isValid():
            return super().wheelEvent(event)
        anchor = self._logical(event.position())
        self.scale = min(6.0, max(1.0, self.scale * 1.2 ** (event.angleDelta().y() / 120)))
        self.offset += event.position() - self._screen(anchor)
        self.close_edit()
        self.update()
        event.accept()

    def mousePressEvent(self, event):
        point = event.position()
        if self.edit_parameter is not None and event.button() == Qt.MiddleButton:
            self.pan_at = point
            self.setCursor(Qt.ClosedHandCursor)
            self.close_edit()
            return
        if event.button() == Qt.LeftButton:
            for key, handle in self._handles().items():
                if (handle - point).manhattanLength() <= 13:
                    old = self.preview_diagram.values[key]
                    section = self.preview_diagram.section_rect
                    extent = section.height() if key == "h" else section.width()
                    self.drag = (key, point, handle, old, old / (extent * self._box().width() / WIDTH), old)
                    self.close_edit()
                    return
            if key := self._dimension_at(point):
                self.begin_edit(key, point=point)
                return
            if group := self._bars_at(point):
                self._parameter_menu(point, (group,))
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        point = event.position()
        if self.pan_at is not None:
            self.offset += point - self.pan_at
            self.pan_at = point
            self.update()
        elif self.drag is not None:
            self.drag = (*self.drag[:5], self._drag_value(point, event.modifiers()))
            self.update()
        else:
            over_handle = any((handle - point).manhattanLength() <= 13 for handle in self._handles().values())
            hovered = self._dimension_at(point)
            if hovered != self.hovered:
                self.hovered = hovered
                self.update()
            interactive = over_handle or hovered or self._bars_at(point)
            self.setCursor(Qt.PointingHandCursor if interactive else Qt.ArrowCursor)

    def leaveEvent(self, event):
        self.hovered = None
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MiddleButton and self.pan_at is not None:
            self.pan_at = None
            self.unsetCursor()
        elif event.button() == Qt.LeftButton and self.drag is not None:
            key, _, _, old, _, _ = self.drag
            value = self._drag_value(event.position(), event.modifiers())
            self.drag = None
            self.update()
            if value != old:
                self.edit_parameter(key, str(value))
        else:
            super().mouseReleaseEvent(event)

    def _drag_value(self, point, modifiers):
        key, start, _, old, mm_per_pixel, _ = self.drag
        delta = start.y() - point.y() if key == "h" else point.x() - start.x()
        step = 5 if modifiers & Qt.ShiftModifier else 1
        field = self.fields[key]
        return max(field.minimum, min(field.maximum, round((old + delta * mm_per_pixel) / step) * step))

    def sizeHint(self):
        return QSize(WIDTH, HEIGHT)

    def paintEvent(self, _event):
        if self.diagram is None:
            return
        if self.needs_render:
            self.preview_diagram = ElementDiagram(self.definition, self.diagram.element, tr,
                                                  show_dimensions=self.show_dimensions)
            data = self.preview_diagram.svg(self.mode, preview=True)
            self.schematic.load(QByteArray(data or b""))
            self.needs_render = False
        if self.schematic.isValid():
            with QPainter(self) as painter:
                painter.fillRect(self.rect(), QColor(COLORS["sketch_background"]))
                painter.setRenderHint(QPainter.Antialiasing)
                self.schematic.render(painter, self._box())
                painter.setPen(QPen(QColor(COLORS["focus"]), 1.5))
                painter.setBrush(QColor(COLORS["surface"]))
                for point in self._handles().values():
                    painter.drawRect(QRectF(point.x() - 4, point.y() - 4, 8, 8))
                if label := self.preview_diagram.dimension_labels.get(self.hovered):
                    painter.setBrush(Qt.NoBrush)
                    painter.drawRoundedRect(QRectF(self._screen(label.topLeft()), self._screen(label.bottomRight())), 3, 3)
                if area := self.inspection_area():
                    color = QColor(COLORS["focus"])
                    painter.setPen(QPen(color, 2.2, Qt.DashLine))
                    color.setAlpha(42)
                    painter.setBrush(color)
                    region = QRectF(self._screen(area.topLeft()), self._screen(area.bottomRight())).adjusted(-3, -3, 3, 3)
                    painter.drawRoundedRect(region, 5, 5)
                if self.drag is not None:
                    key, _, point, old, mm_per_pixel, value = self.drag
                    delta = (value - old) / mm_per_pixel
                    end = point + (QPointF(0, -delta) if key == "h" else QPointF(delta, 0))
                    painter.drawLine(point, end)
                    painter.drawText(end + QPointF(8, -8), f"{value:g} mm")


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
