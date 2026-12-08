"""Window placement in Qt's device-independent screen coordinates."""

from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QTabBar, QTabWidget, QToolButton, QWidget

from betoncheck.gui.ui_language import localize


TAB_CLOSE_ICON = Path(__file__).with_name("assets") / "close_tab.svg"


def saved_bounds(data):
    if not isinstance(data, list) or len(data) != 4 or any(type(value) is not int for value in data):
        return QRect()
    x, y, width, height = data
    if max(map(abs, data)) > 1_000_000 or width <= 0 or height <= 0:
        return QRect()
    return QRect(x, y, width, height)


def fit_window(saved: QRect, screens: list[QRect], preferred: QRect) -> QRect:
    def overlap(screen):
        available = screen.intersected(saved)
        return available.width() * available.height()

    screen = max(screens, key=overlap, default=preferred)
    if not saved.isValid() or not overlap(screen):
        screen = preferred
    width = min(screen.width(), saved.width() if saved.isValid() else 1260)
    height = min(screen.height(), saved.height() if saved.isValid() else 760)
    if not saved.isValid() or not overlap(screen):
        return QRect(screen.x() + (screen.width() - width) // 2, screen.y() + (screen.height() - height) // 2,
                     width, height)
    x = max(screen.left(), min(saved.x(), screen.right() - width + 1))
    y = max(screen.top(), min(saved.y(), screen.bottom() - height + 1))
    return QRect(x, y, width, height)


def size_dialog(dialog, width: int, height: int):
    screen = dialog.screen()
    if screen is not None:
        area = screen.availableGeometry()
        width = min(width, max(1, area.width() - 24))
        height = min(height, max(1, area.height() - 24))
    dialog.resize(width, height)


RESIZE_BAND = 7
RESIZE_CURSORS = {
    Qt.LeftEdge: Qt.SizeHorCursor, Qt.RightEdge: Qt.SizeHorCursor,
    Qt.TopEdge: Qt.SizeVerCursor, Qt.BottomEdge: Qt.SizeVerCursor,
    Qt.TopEdge | Qt.LeftEdge: Qt.SizeFDiagCursor, Qt.BottomEdge | Qt.RightEdge: Qt.SizeFDiagCursor,
    Qt.TopEdge | Qt.RightEdge: Qt.SizeBDiagCursor, Qt.BottomEdge | Qt.LeftEdge: Qt.SizeBDiagCursor,
}


def resized_frame(frame: QRect, delta: QPoint, edges: Qt.Edges, minimum: QSize, maximum: QSize) -> QRect:
    result = QRect(frame)
    if edges & (Qt.LeftEdge | Qt.RightEdge):
        left = bool(edges & Qt.LeftEdge)
        width = max(minimum.width(), min(maximum.width(), frame.width() + (-delta.x() if left else delta.x())))
        result.setWidth(width)
        if left:
            result.moveRight(frame.right())
    if edges & (Qt.TopEdge | Qt.BottomEdge):
        top = bool(edges & Qt.TopEdge)
        height = max(minimum.height(), min(maximum.height(), frame.height() + (-delta.y() if top else delta.y())))
        result.setHeight(height)
        if top:
            result.moveBottom(frame.bottom())
    return result


class _ResizeHandle(QWidget):
    def __init__(self, resize, edges):
        super().__init__(resize.window)
        self.resize_frame = resize
        self.edges = edges
        self.drag_origin = None
        self.setCursor(RESIZE_CURSORS[edges])
        self.setAttribute(Qt.WA_NoSystemBackground)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            super().mousePressEvent(event)
            return
        window = self.resize_frame.window
        self.resize_frame.started.emit()
        handle = window.windowHandle()
        if handle is None or not handle.startSystemResize(self.edges):
            self.drag_origin = (event.globalPosition().toPoint(), window.geometry())
        event.accept()

    def mouseMoveEvent(self, event):
        if self.drag_origin is None or not event.buttons() & Qt.LeftButton:
            super().mouseMoveEvent(event)
            return
        window = self.resize_frame.window
        origin, geometry = self.drag_origin
        minimum = QSize(1, 1).expandedTo(window.minimumSizeHint()).expandedTo(window.minimumSize()).boundedTo(window.maximumSize())
        resized = resized_frame(geometry, event.globalPosition().toPoint() - origin, self.edges, minimum, window.maximumSize())
        if resized != window.geometry():
            window.setGeometry(resized)
        event.accept()

    def mouseReleaseEvent(self, event):
        self.drag_origin = None
        super().mouseReleaseEvent(event)


class FrameResize(QObject):
    """Invisible native resize handles for the custom-framed top-level windows."""

    started = Signal()

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.handles = {edges: _ResizeHandle(self, edges) for edges in RESIZE_CURSORS}
        window.installEventFilter(self)
        self._position()

    def eventFilter(self, watched, event):
        if watched is self.window and event.type() in (QEvent.Resize, QEvent.Show, QEvent.WindowStateChange):
            self._position()
        return super().eventFilter(watched, event)

    def _position(self):
        window = self.window
        width, height, band = window.width(), window.height(), RESIZE_BAND
        x, y = width - band, height - band
        visible = not (window.isMaximized() or window.isFullScreen() or window.isMinimized())
        horizontal = window.minimumWidth() < window.maximumWidth()
        vertical = window.minimumHeight() < window.maximumHeight()
        regions = {
            Qt.LeftEdge: (0, band, band, height - 2 * band),
            Qt.RightEdge: (x, band, band, height - 2 * band),
            Qt.TopEdge: (band, 0, width - 2 * band, band),
            Qt.BottomEdge: (band, y, width - 2 * band, band),
            Qt.TopEdge | Qt.LeftEdge: (0, 0, band, band),
            Qt.TopEdge | Qt.RightEdge: (x, 0, band, band),
            Qt.BottomEdge | Qt.LeftEdge: (0, y, band, band),
            Qt.BottomEdge | Qt.RightEdge: (x, y, band, band),
        }
        for edges, handle in self.handles.items():
            active = (horizontal or not edges & (Qt.LeftEdge | Qt.RightEdge)) and (
                vertical or not edges & (Qt.TopEdge | Qt.BottomEdge))
            if visible and active:
                handle.setGeometry(*regions[edges])
                handle.show()
                handle.raise_()
            else:
                handle.drag_origin = None
                handle.hide()


class AdaptiveRow(QWidget):
    """Keep groups in one row until their minimum widths no longer fit."""

    def __init__(self, *widgets):
        super().__init__()
        self.box = QBoxLayout(QBoxLayout.LeftToRight, self)
        self.box.setContentsMargins(0, 0, 0, 0)
        for widget in widgets:
            self.box.addWidget(widget)

    def widths(self):
        return [item.widget().minimumSizeHint().width() for index in range(self.box.count())
                if (item := self.box.itemAt(index)) and item.widget() is not None and not item.widget().isHidden()]

    def minimumSizeHint(self):
        return QSize(max(self.widths(), default=0), super().minimumSizeHint().height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        widths = self.widths()
        if widths:
            minimum = sum(widths) + self.box.spacing() * (len(widths) - 1)
            self.box.setDirection(QBoxLayout.LeftToRight if event.size().width() >= minimum else QBoxLayout.TopToBottom)


class WorkspaceTabs(QTabWidget):
    """Keep inactive tabs from expanding the main window on smaller displays."""

    def eventFilter(self, watched, event):
        if watched is self.tabBar() and event.type() == QEvent.MouseButtonRelease and event.button() == Qt.MiddleButton:
            index = watched.tabAt(event.position().toPoint())
            if self.tabsClosable() and index >= 0:
                self.tabCloseRequested.emit(index)
                return True
        return super().eventFilter(watched, event)

    def tabInserted(self, index):
        super().tabInserted(index)
        if not self.tabsClosable():
            return
        page = self.widget(index)
        bar = self.tabBar()
        bar.installEventFilter(self)
        slot = QWidget(bar)
        layout = QHBoxLayout(slot)
        layout.setContentsMargins(2, 0, 4, 0)
        button = QToolButton(slot)
        button.setObjectName("tabCloseButton")
        button.setFocusPolicy(Qt.NoFocus)
        button.setIcon(QIcon(str(TAB_CLOSE_ICON)))
        button.setIconSize(QSize(13, 13))
        button.setFixedSize(18, 18)
        localize(button, "Zapri zavihek", "setAccessibleName")
        localize(button, "Zapri zavihek", "setToolTip")
        layout.addWidget(button, 0, Qt.AlignVCenter)
        slot.setFixedSize(layout.sizeHint())
        native_button = bar.tabButton(index, QTabBar.RightSide)
        bar.setTabButton(index, QTabBar.RightSide, slot)
        if native_button is not None:
            native_button.deleteLater()
        button.clicked.connect(lambda: self.close_page(page))

    def close_page(self, page):
        index = self.indexOf(page)
        if index >= 0:
            self.tabCloseRequested.emit(index)

    def minimumSizeHint(self):
        minimum = super().minimumSizeHint()
        return QSize(min(300, minimum.width()), min(self.tabBar().sizeHint().height() + 120, minimum.height()))


class TabActionSpace(QWidget):
    def sizeHint(self):
        # QTabWidget sizes the corner from the hint even when the widget is fixed-size.
        return self.minimumSize()


class ProjectPage(QWidget):
    compact_changed = Signal(bool)
    short_changed = Signal(bool)

    def __init__(self):
        super().__init__()
        self.compact = None
        self.short = None

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = event.size().width() < 1030
        if compact != self.compact:
            self.compact = compact
            self.compact_changed.emit(compact)
        short = event.size().height() < 370
        if short != self.short:
            self.short = short
            self.short_changed.emit(short)
