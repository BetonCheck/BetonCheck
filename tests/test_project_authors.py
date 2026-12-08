import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import QBuffer, QIODevice, QPoint, Qt, QTimer
from PySide6.QtPdf import QPdfDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLineEdit, QPlainTextEdit

from betoncheck.core.models import Project, load_project_snapshot, project_path, save_project
from betoncheck.gui.main_window import MainWindow
from betoncheck.localization import set_ui_language
from preview_support import wait_for_preview


class ProjectAuthorsTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.addCleanup(set_ui_language, "sl")
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch("betoncheck.gui.main_window.appdata_dir", return_value=self.root))

    def open_legacy_project(self):
        folder = self.root / "legacy"
        folder.mkdir()
        source = {"name": "Prerez A", "author": "Kovač, Ana", "reference": "AB-17", "revision": "R02",
                  "client": "Arhivski naročnik", "report_notes": "Opomba", "company_logo_path": "logo.png"}
        (folder / "project.json").write_text(json.dumps(source), encoding="utf-8")
        project, revision = load_project_snapshot(folder)
        return folder, project, revision, source

    def test_legacy_record_preserves_metadata_and_an_explicit_empty_author_list(self):
        directory, project, revision, source = self.open_legacy_project()
        self.assertEqual(project.authors, ["Kovač, Ana"])
        project.set_authors([])
        save_project(directory, project, expected_revision=revision)
        raw = json.loads(project_path(directory).read_text(encoding="utf-8"))
        self.assertEqual(raw["authors"], [])
        self.assertEqual(raw["author"], "")
        for key in ("reference", "revision", "client", "report_notes", "company_logo_path"):
            self.assertEqual(raw[key], source[key])
        self.assertEqual(Project.from_dict(raw | {"author": "Old author"}).authors, [])

    def test_edit_add_drag_remove_and_save_authors_in_workspace(self):
        directory, project, revision, _ = self.open_legacy_project()
        window = MainWindow()
        window._startup_monitor_applied = True
        window._maximize_on_first_show = False
        self.enterContext(patch.object(window, "_confirm_close", return_value=True))
        self.addCleanup(window.close)
        window.resize(1150, 750)
        window.show()
        window.open_project_in_workspace(directory, project, revision)
        ws = window._current_workspace()
        profile = ws.ui.task_tabs.currentWidget()
        QTest.qWait(20)
        self.assertEqual(len(profile.findChildren(QLineEdit)), 3)
        self.assertEqual(profile.path_edit.text(), str(directory))
        self.assertEqual(profile.author_rows[0].edit.text(), "Kovač, Ana")
        profile.add_author.click()
        QTest.keyClicks(profile.author_rows[-1].edit, "Jan Novak")
        profile.add_author.click()
        QTest.keyClicks(profile.author_rows[-1].edit, "Lara Kos")
        QTest.qWait(20)
        first, _, last = profile.author_rows
        grip = last.grip
        target = first.grip.mapToGlobal(QPoint(first.grip.width() // 2, 0))
        QTest.mousePress(grip, Qt.LeftButton, pos=grip.rect().center())
        QTest.mouseMove(grip, grip.mapFromGlobal(target))
        QTest.mouseRelease(grip, Qt.LeftButton, pos=grip.mapFromGlobal(target))
        self.assertEqual(project.authors, ["Lara Kos", "Kovač, Ana", "Jan Novak"])
        first.remove.click()
        profile.name_edit.selectAll()
        QTest.keyClicks(profile.name_edit, "Most A")
        QTest.keyClick(profile.name_edit, Qt.Key_Return)
        QTest.qWait(900)
        self.assertFalse(ws.dirty)
        reloaded, _ = load_project_snapshot(directory)
        self.assertEqual(reloaded.name, "Most A")
        self.assertEqual(reloaded.authors, ["Lara Kos", "Jan Novak"])
        self.assertEqual(reloaded.reference, "AB-17")
        window.set_interface_language("en")
        self.assertEqual(profile.add_author.toolTip(), "Add author")
        self.assertEqual(profile.author_rows[0].edit.placeholderText(), "Full name")

    def test_report_preview_and_export_list_all_authors_in_order_in_both_languages(self):
        folder = self.root / "report"
        project = Project(name="Preskus", authors=["Živa Šubic", "Miha Kovač"], reference="SKRITI-AB", revision="R99",
                          client="Arhivski naročnik", report_notes="Opomba")
        revision = save_project(folder, project)
        window = MainWindow()
        self.enterContext(patch.object(window, "_confirm_close", return_value=True))
        self.addCleanup(window.close)
        window.open_project_in_workspace(folder, project, revision)
        ws = window._current_workspace()
        window.open_fixed_page("report_editor", ws)
        editor = ws.ui.task_tabs.currentWidget()
        for language, label in (("sl", "Avtorji"), ("en", "Authors")):
            editor.store_setting("language", language)
            editor.render_preview()
            wait_for_preview(self, editor)
            preview = editor.document.getAllText(0).text()
            self.assertIn(label, preview)
            self.assertLess(preview.index("Živa Šubic"), preview.index("Miha Kovač"))
            self.assertNotIn("SKRITI-AB", preview)
            self.assertNotIn("R99", preview)
            self.assertNotIn("Arhivski naročnik", preview)
            output = self.root / f"report-{language}.pdf"
            with patch("betoncheck.gui.main_window.choose_export_path", return_value=output):
                window.export_workspace_report(ws)
                for _ in range(250):
                    if not window._report_exports:
                        break
                    QTest.qWait(20)
            self.assertFalse(window._report_exports)
            buffer = QBuffer()
            buffer.setData(output.read_bytes())
            buffer.open(QIODevice.ReadOnly)
            pdf = QPdfDocument()
            pdf.load(buffer)
            exported = pdf.getAllText(0).text()
            self.assertIn(label, exported)
            self.assertLess(exported.index("Živa Šubic"), exported.index("Miha Kovač"))
            self.assertNotIn("SKRITI-AB", exported)
            pdf.close()

    def test_existing_report_details_and_project_move_still_work(self):
        directory, project, revision, _ = self.open_legacy_project()
        logo = directory / "logo.png"
        logo.write_bytes(b"logo placeholder")
        window = MainWindow()
        self.enterContext(patch.object(window, "_confirm_close", return_value=True))
        self.addCleanup(window.close)
        window.open_project_in_workspace(directory, project, revision)
        ws = window._current_workspace()
        window.open_fixed_page("report_editor", ws)
        editor = ws.ui.task_tabs.currentWidget()

        def update_report_notes():
            dialog = self.app.activeModalWidget()
            notes, additional = dialog.findChildren(QPlainTextEdit)
            notes.setPlainText("Posodobljena opomba")
            additional.setPlainText("Dodatek A\n\nDodatek B")
            dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Ok).click()

        QTimer.singleShot(30, update_report_notes)
        editor.report_details.click()
        self.assertEqual(project.report_notes, "Posodobljena opomba")
        target = self.root / "archive" / directory.name
        target.parent.mkdir()
        menu = window._workspace_tab_context(window.workspace_tabs.currentWidget())
        move = next(action for action in menu.actions() if action.text() == "Premakni mapo projekta …")
        with patch("betoncheck.gui.main_window.QFileDialog.getExistingDirectory", return_value=str(target.parent)):
            move.trigger()
        moved, _ = load_project_snapshot(target)
        self.assertFalse(directory.exists())
        self.assertEqual(ws.project_dir, target.resolve())
        self.assertEqual(moved.authors, ["Kovač, Ana"])
        self.assertEqual(moved.report_notes, "Posodobljena opomba")
        self.assertEqual(moved.report_blocks, ["Dodatek A", "Dodatek B"])
        self.assertEqual((target / moved.company_logo_path).read_bytes(), b"logo placeholder")

    def test_project_profile_displays_actual_folder_and_moves_with_dedicated_command(self):
        directory, project, revision, _ = self.open_legacy_project()
        window = MainWindow()
        self.enterContext(patch.object(window, "_confirm_close", return_value=True))
        self.addCleanup(window.close)
        window.open_project_in_workspace(directory, project, revision)
        ws = window._current_workspace()
        profile = ws.ui.task_tabs.currentWidget()
        target = self.root / "archive" / directory.name
        target.parent.mkdir()
        self.assertTrue(profile.path_edit.isReadOnly())
        with patch("betoncheck.gui.main_window.QFileDialog.getExistingDirectory", return_value=""):
            profile.browse_folder.click()
        self.assertTrue(directory.is_dir())
        self.assertFalse(target.exists())
        with patch("betoncheck.gui.main_window.QFileDialog.getExistingDirectory", return_value=str(target.parent)):
            profile.browse_folder.click()
        self.assertEqual(profile.path_edit.text(), str(target.resolve()))
        self.assertEqual(ws.project_dir, target.resolve())
        self.assertFalse(directory.exists())
        self.assertEqual(load_project_snapshot(target)[0].authors, ["Kovač, Ana"])
