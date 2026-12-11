"""Shared dimensions and label alignment for engineering input forms."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFormLayout, QHBoxLayout, QLabel, QWidget

from betoncheck.gui.ui_language import localize


NUMBER_WIDTH = 126


def configure_form(form):
    form.setRowWrapPolicy(QFormLayout.WrapLongRows)
    form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
    form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    form.setFormAlignment(Qt.AlignLeft | Qt.AlignTop)
    form.setHorizontalSpacing(12)
    form.setVerticalSpacing(6)


def engineering_row(form, source, edit, *, unit="", width=NUMBER_WIDTH):
    label = localize(QLabel(), source)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    label.setMinimumWidth(146)
    label.setMaximumWidth(185)
    label.setBuddy(edit)
    if unit:
        localize(edit, lambda: f"{label.text()} [{unit}]", "setAccessibleName")
    edit.setMaximumWidth(width)
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(7)
    # Give free width to the field up to its cap, then to the trailing space.
    layout.addWidget(edit, 1)
    if unit:
        unit_label = localize(QLabel(), unit)
        unit_label.setObjectName("mutedLabel")
        layout.addWidget(unit_label)
    layout.addStretch()
    form.addRow(label, row)
