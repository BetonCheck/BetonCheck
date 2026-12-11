"""Fit engineering data without squeezing numerical values or units."""

from PySide6.QtCore import QEvent, QObject, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QHeaderView, QStyle, QStyledItemDelegate, QStyleOptionViewItem


class ContentColumns(QObject):
    preferences_changed = Signal(list)
    compact_changed = Signal(bool)

    def __init__(self, view, header, *, wrapped_columns, rows_changed=None):
        super().__init__(view)
        self.view = view
        self.header = header
        self.wrapped_columns = wrapped_columns
        self.rows_changed = rows_changed
        self.rows = ()
        self.preferences = [0] * header.count()
        self.user_hidden = set()
        self.compact = False
        self.applying = False
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.fit)
        header.setStretchLastSection(False)
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setMinimumSectionSize(26)
        header.sectionResized.connect(self.column_resized)
        header.sectionHandleDoubleClicked.connect(self.fit_column)
        view.viewport().installEventFilter(self)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Resize and self.view.isVisible() and not self.applying:
            self.fit(event.size().width())
        elif event.type() in (QEvent.Resize, QEvent.Show, QEvent.FontChange):
            self.schedule()
        return super().eventFilter(watched, event)

    def set_rows(self, rows):
        self.rows = tuple(rows)
        self.schedule()

    def schedule(self):
        self.timer.start(0)

    def load_preferences(self, widths):
        if isinstance(widths, list) and len(widths) == self.header.count():
            self.preferences = [width if type(width) is int and 0 <= width <= 4000 else 0 for width in widths]
        self.schedule()

    def set_column_visible(self, column, visible):
        if visible:
            self.user_hidden.discard(column)
        else:
            self.user_hidden.add(column)
        self.schedule()

    def column_resized(self, column, _old, width):
        if not self.applying and not self.compact and not self.header.isSectionHidden(column) and width > 0:
            self.preferences[column] = width
            self.preferences_changed.emit(self.preferences.copy())
            self.schedule()

    def fit_column(self, column):
        self.preferences[column] = 0
        self.preferences_changed.emit(self.preferences.copy())
        self.schedule()

    def fit_all(self):
        self.preferences = [0] * self.header.count()
        self.preferences_changed.emit(self.preferences.copy())
        self.schedule()

    def content_widths(self, columns):
        metrics = self.view.fontMetrics()
        header_metrics = self.header.fontMetrics()
        headers = self.view.model()
        minima, natural = {}, {}
        for column in columns:
            caption = str(headers.headerData(column, Qt.Horizontal) or "")
            heading = header_metrics.horizontalAdvance(caption) + 32
            cells = [row[column] for row in self.rows]
            content = max((metrics.horizontalAdvance(text) for text in cells), default=0) + 18
            if column in self.wrapped_columns:
                longest = max((metrics.horizontalAdvance(word) for text in cells for word in text.split()), default=0)
                minima[column] = max(heading, self.wrapped_columns[column], min(245, longest + 18))
                natural[column] = max(minima[column], min(content, 460))
            else:
                minima[column] = natural[column] = max(heading, content)
        return minima, natural

    def minimum_content_width(self):
        minima, _ = self.content_widths(range(self.header.count()))
        return sum(minima.values())

    def fit(self, available=None):
        if available is None:
            available = self.view.viewport().width()
        if available < 30:
            return
        columns = [index for index in range(self.header.count()) if index not in self.user_hidden]
        minima, natural = self.content_widths(columns)
        compact = sum(minima.values()) > available
        self.applying = True
        try:
            if compact != self.compact:
                self.compact = compact
                self.compact_changed.emit(compact)
            for index in range(self.header.count()):
                self.header.setSectionHidden(index, index not in columns or (compact and index != 0))
            if compact:
                self.header.resizeSection(0, available)
            else:
                widths = [minima[index] for index in columns]
                desired = [max(width, self.preferences[index] or natural[index]) for index, width in zip(columns, widths)]
                extra = available - sum(widths)
                wanted = sum(desired) - sum(widths)
                if wanted:
                    widths = [width + (goal - width) * min(extra, wanted) // wanted for width, goal in zip(widths, desired)]
                fill = [index for index, column in enumerate(columns) if column in self.wrapped_columns and not self.preferences[column]]
                if not fill:
                    fill = [next((index for index, column in enumerate(columns) if not self.preferences[column]), 0)]
                leftover = available - sum(widths)
                for position, index in enumerate(fill):
                    widths[index] += leftover // len(fill) + (position < leftover % len(fill))
                for index, width in zip(columns, widths):
                    self.header.resizeSection(index, width)
        finally:
            self.applying = False
        if self.rows_changed is not None:
            self.rows_changed()


class WrappedTreeLabels(QStyledItemDelegate):
    def __init__(self, tree, columns=(0,)):
        super().__init__(tree)
        self.tree = tree
        self.columns = columns
        tree.setWordWrap(True)
        tree.setUniformRowHeights(False)
        tree.setItemDelegate(self)
        tree.header().sectionResized.connect(lambda *_: tree.scheduleDelayedItemsLayout())

    def sizeHint(self, option, index):
        base = super().sizeHint(option, index)
        if index.column() not in self.columns:
            return base
        entry = QStyleOptionViewItem(option)
        self.initStyleOption(entry, index)
        inset = 0
        if index.column() == 0:
            parent = index.parent()
            level = int(self.tree.rootIsDecorated())
            while parent.isValid():
                level += 1
                parent = parent.parent()
            inset = level * self.tree.indentation()
        entry.rect = QRect(0, 0, max(40, self.tree.columnWidth(index.column()) - inset), 100000)
        width = self.text_rect(entry).width()
        height = entry.fontMetrics.boundingRect(QRect(0, 0, width, 100000), Qt.TextWordWrap, entry.text).height()
        return QSize(base.width(), max(25, height + 9))

    def text_rect(self, option):
        return self.tree.style().subElementRect(QStyle.SE_ItemViewItemText, option, self.tree).adjusted(3, 0, -4, 0)

    def paint(self, painter, option, index):
        if index.column() not in self.columns:
            super().paint(painter, option, index)
            return
        entry = QStyleOptionViewItem(option)
        self.initStyleOption(entry, index)
        text = entry.text
        text_rect = self.text_rect(entry)
        entry.text = ""
        self.tree.style().drawControl(QStyle.CE_ItemViewItem, entry, painter, self.tree)
        painter.save()
        color = QPalette.HighlightedText if entry.state & QStyle.State_Selected else QPalette.Text
        painter.setPen(entry.palette.color(color))
        painter.setFont(entry.font)
        painter.setClipRect(text_rect, Qt.IntersectClip)
        painter.drawText(text_rect, Qt.TextWordWrap | Qt.AlignLeft | Qt.AlignVCenter, text)
        painter.restore()
