from time import monotonic

from PySide6.QtTest import QTest


def wait_for_preview(test, editor):
    deadline = monotonic() + 10
    while editor.preview_pending and monotonic() < deadline:
        QTest.qWait(10)
    test.assertFalse(editor.preview_pending, "PDF preview did not finish")
