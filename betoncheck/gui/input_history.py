"""Undoable edits to existing element input keys."""

from PySide6.QtGui import QUndoCommand


_MISSING = object()


class InputEdit(QUndoCommand):
    def __init__(self, element, key, value, label, apply, session=None):
        super().__init__(label)
        self.element = element
        self.key = key
        self.before = element.inputs.get(key, _MISSING)
        self.after = value
        self.apply = apply
        self.session = session

    def id(self):
        return 1 if self.session is not None else -1

    def mergeWith(self, other):
        if self.session is not other.session or self.element is not other.element or self.key != other.key:
            return False
        self.after = other.after
        self.setObsolete(self.before == self.after)
        return True

    def undo(self):
        self._apply(self.before)

    def redo(self):
        self._apply(self.after)

    def _apply(self, value):
        if value is _MISSING:
            self.element.inputs.pop(self.key, None)
        else:
            self.element.inputs[self.key] = value
        self.apply(self.element, self.key)
