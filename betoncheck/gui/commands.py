"""Shared presentation and activation of desktop commands."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut

from betoncheck.gui.ui_language import localize


def menu_command(menu, label, callback, *, icon=None, keys=None, enabled=True):
    action = menu.addAction("")
    localize(action, label)
    if icon is not None:
        action.setIcon(icon)
    if keys is not None:
        action.setShortcut(QKeySequence(keys))
        action.setShortcutContext(Qt.WidgetShortcut)
    action.setEnabled(enabled)
    action.triggered.connect(lambda checked=False: callback())
    return action


def bind_shortcut(widget, keys, callback, *, context=Qt.WidgetShortcut):
    shortcut = QShortcut(QKeySequence(keys), widget)
    shortcut.setContext(context)
    shortcut.activated.connect(callback)
    return shortcut
