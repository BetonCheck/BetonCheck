"""Reapply labels to Qt objects in place when the application language changes."""

from PySide6.QtCore import QLibraryInfo, QObject, QSignalBlocker, QTranslator
from PySide6.QtWidgets import QApplication, QTabWidget

from betoncheck.localization import language_code, set_ui_language, tr


def install_language(language):
    language = language_code(language)
    set_ui_language(language)
    app = QApplication.instance()
    translator = getattr(app, "_beton_translator", None)
    if translator is not None:
        app.removeTranslator(translator)
        translator.deleteLater()
        app._beton_translator = None
    if language == "sl":
        translator = QTranslator(app)
        if translator.load("qt_sl", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
            app.installTranslator(translator)
            app._beton_translator = translator
        else:
            translator.deleteLater()


def localize(widget, source, setter="setText"):
    bindings = getattr(widget, "_beton_text", None)
    if bindings is None:
        bindings = widget._beton_text = {}
    bindings[setter] = source
    getattr(widget, setter)(source() if callable(source) else tr(source))
    return widget


def localize_row(form, source, field):
    form.addRow(source, field)
    localize(form.labelForField(field), source)


def localize_tab(tabs, page, source, icon=None, *, position=None):
    page._beton_tab_title = source
    if position is None:
        index = tabs.addTab(page, tr(source))
    else:
        index = tabs.insertTab(position, page, tr(source))
    if icon is not None:
        tabs.setTabIcon(index, icon)
    tabs.setTabText(index, tr(source))
    tabs.setTabToolTip(index, tr(source))
    return index


def localize_item(combo, source, data=None):
    items = getattr(combo, "_beton_items", None)
    if items is None:
        items = combo._beton_items = {}
    items[combo.count()] = source
    combo.addItem(tr(source), data)


def refresh_localized(root):
    objects = [root, *root.findChildren(QObject)]
    for obj in objects:
        for setter, source in getattr(obj, "_beton_text", {}).items():
            getattr(obj, setter)(source() if callable(source) else tr(source))
        if items := getattr(obj, "_beton_items", None):
            with QSignalBlocker(obj):
                for index, source in items.items():
                    obj.setItemText(index, tr(source))
        if isinstance(obj, QTabWidget):
            for index in range(obj.count()):
                source = getattr(obj.widget(index), "_beton_tab_title", None)
                if source is not None:
                    obj.setTabText(index, tr(source))
                    obj.setTabToolTip(index, tr(source))
    for obj in objects:
        if callback := getattr(obj, "retranslate_ui", None):
            callback()
