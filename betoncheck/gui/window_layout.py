"""Window placement in Qt's device-independent screen coordinates."""

from PySide6.QtCore import QEvent, QRect, QSize, Signal
from PySide6.QtWidgets import QBoxLayout, QSizeGrip, QTabWidget, QWidget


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


class FrameGrip(QSizeGrip):
    """Keep the native resize grip accessible on a frameless window."""

    def __init__(self, window):
        super().__init__(window)
        window.installEventFilter(self)
        self._position(window)

    def eventFilter(self, watched, event):
        if watched is self.parentWidget() and event.type() in (QEvent.Resize, QEvent.Show, QEvent.WindowStateChange):
            self._position(watched)
        return super().eventFilter(watched, event)

    def _position(self, window):
        size = self.sizeHint()
        self.setGeometry(window.width() - size.width(), window.height() - size.height(), size.width(), size.height())
        self.setVisible(not window.isMaximized() and not window.isFullScreen())
        self.raise_()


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

    def minimumSizeHint(self):
        minimum = super().minimumSizeHint()
        return QSize(min(300, minimum.width()), min(self.tabBar().sizeHint().height() + 120, minimum.height()))


class ProjectPage(QWidget):
    compact_changed = Signal(bool)
    short_changed = Signal(bool)

    def __init__(self):
        super().__init__()
        self.compact = None
        self.short = None

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = event.size().width() < 880
        if compact != self.compact:
            self.compact = compact
            self.compact_changed.emit(compact)
        short = event.size().height() < 370
        if short != self.short:
            self.short = short
            self.short_changed.emit(short)
