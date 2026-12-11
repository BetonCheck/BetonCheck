import errno
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import QProcess, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from betoncheck.core.models import (
    BACKUP_DIRECTORY, MAX_PROJECT_BACKUPS, Project, ProjectSaveConflict, TaskInstance,
    load_project_snapshot, project_path, recover_project_snapshot, save_project, valid_project_name,
)
from betoncheck.core.project_files import copy_project_workspace, move_project_workspace
from betoncheck.gui.main_window import MainWindow
from betoncheck.gui.project_instance import ProjectInstance


class ProjectStorageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))

    def test_save_rename_and_legacy_migration_keep_one_document(self):
        folder = self.root / "archive"
        folder.mkdir()
        old = folder / "project.json"
        expected = Project(name="Stari projekt", authors=["Živa Test"], report_blocks=[{"text": "Ohranjeno"}])
        old.write_text(json.dumps(expected.to_dict()), encoding="utf-8")
        project, token = load_project_snapshot(folder)
        project.name = "Novi naslov"
        token = save_project(folder, project, expected_revision=token)
        self.assertFalse(old.exists())
        self.assertEqual(list(folder.glob("*.bck")), [folder / "Novi naslov.bck"])
        self.assertEqual(load_project_snapshot(project_path(folder))[0].id, expected.id)
        self.assertEqual(load_project_snapshot(folder)[0].report_blocks, [{"text": "Ohranjeno"}])
        project.name = "Poslovna stavba"
        save_project(folder, project, expected_revision=token)
        self.assertEqual(list(folder.glob("*.bck")), [folder / "Poslovna stavba.bck"])
        self.assertTrue(valid_project_name("Poslovna stavba"))
        self.assertFalse(valid_project_name("LPT1.txt"))

    def test_backup_retention_and_recovery_of_corrupted_document(self):
        folder = self.root / "recovery"
        project = Project(name="Preizkus")
        token = save_project(folder, project, expected_revision=None)
        for index in range(MAX_PROJECT_BACKUPS + 3):
            project.report_notes = str(index)
            token = save_project(folder, project, expected_revision=token)
        self.assertEqual(len(list((folder / BACKUP_DIRECTORY).glob("revizija-*.bck"))), MAX_PROJECT_BACKUPS)
        project_path(folder).write_bytes(b"corrupt")
        recovered, token = recover_project_snapshot(folder)
        self.assertEqual(recovered.report_notes, str(MAX_PROJECT_BACKUPS + 1))
        self.assertEqual(recovered.id, project.id)
        save_project(folder, recovered, expected_revision=token, recovered=True)
        self.assertEqual(load_project_snapshot(folder)[0].report_notes, recovered.report_notes)
        self.assertEqual(next((folder / BACKUP_DIRECTORY).glob("poskodovana-*.bck")).read_bytes(), b"corrupt")

    def test_interruption_during_filename_change_keeps_last_saved_payload(self):
        folder = self.root / "interruption"
        project = Project(name="Prejsnji", report_notes="Zadnja shranjena opomba")
        token = save_project(folder, project, expected_revision=None)
        project.name = "Prihodnji"
        with patch("betoncheck.core.models.write_json_atomically", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                save_project(folder, project, expected_revision=token)
        files = list(folder.glob("*.bck"))
        self.assertEqual(len(files), 1)
        restored, restored_token = load_project_snapshot(folder)
        self.assertEqual(restored.name, "Prejsnji")
        self.assertEqual(restored.report_notes, "Zadnja shranjena opomba")
        self.assertEqual(restored_token, token)

    def test_save_as_and_verified_cross_volume_move_include_assets_and_reports(self):
        source, copy, moved = (self.root / name for name in ("source", "copy", "moved"))
        logo = self.root / "logo.png"
        logo.write_bytes(b"logo")
        project = Project(name="Most", company_logo_path=str(logo), attachments=[{"path": str(logo)}])
        save_project(source, project)
        self.assertTrue(project.company_logo_path.startswith("Priloge/"))
        (source / "Poročila").mkdir()
        (source / "Poročila" / "P.pdf").write_bytes(b"stored report")
        copy_token = copy_project_workspace(source, copy, Project.from_dict(project.to_dict() | {"id": "copy"}))
        original_rename = Path.rename

        def cross_volume(path, target):
            if path == copy and target == moved:
                raise OSError(errno.EXDEV, "different volume")
            return original_rename(path, target)

        with patch.object(Path, "rename", cross_volume):
            move_project_workspace(copy, moved, copy_token)
        self.assertTrue(source.is_dir())
        self.assertFalse(copy.exists())
        independent, _ = load_project_snapshot(moved)
        self.assertEqual(independent.id, "copy")
        self.assertEqual(recover_project_snapshot(moved)[0].id, "copy")
        self.assertEqual((moved / independent.company_logo_path).read_bytes(), b"logo")
        self.assertEqual((moved / "Poročila" / "P.pdf").read_bytes(), b"stored report")

    def test_workspace_debounce_and_rename_after_editing(self):
        folder = self.root / "workspace"
        project = Project(name="Prvi", tasks=[TaskInstance(title="Račun")])
        token = save_project(folder, project)
        with patch("betoncheck.gui.main_window.appdata_dir", return_value=self.root):
            window = MainWindow()
            self.addCleanup(window.close)
            window.open_project_in_workspace(folder, project, token)
            ws = window._current_workspace()
            profile = ws.ui.task_tabs.currentWidget()
            profile.name_edit.selectAll()
            QTest.keyClicks(profile.name_edit, "Drugi")
            self.assertEqual(project_path(folder).name, "Prvi.bck")
            profile.name_edit.editingFinished.emit()
            ws.project.tasks[0].title = "Novi račun"
            window._refresh_workspace_status(ws)
            self.assertEqual(project_path(folder).name, "Prvi.bck")
            QTest.qWait(900)
            self.assertEqual(project_path(folder).name, "Drugi.bck")
            reopened, _ = load_project_snapshot(folder)
            self.assertEqual(reopened.tasks[0].title, "Novi račun")
            self.assertFalse(ws.dirty)
            window.close()

    def test_create_and_save_as_open_independent_workspaces(self):
        source = self.root / "Poslovna stavba"
        destination = self.root / "Kopija"
        destination.mkdir()
        with patch("betoncheck.gui.main_window.appdata_dir", return_value=self.root / "settings"):
            window = MainWindow()
            self.addCleanup(window.close)
            window.create_project_workspace(source, source.name, ())
            original = window._current_workspace()
            self.assertEqual(project_path(source), source / "Poslovna stavba.bck")
            self.assertIn(source.resolve(), window.recent_projects)

            original.project.report_notes = "Osnutek"
            window._refresh_workspace_status(original)
            with patch("betoncheck.gui.main_window.QFileDialog.getExistingDirectory", return_value=str(destination)):
                window.save_as()
            copied = window._current_workspace()
            self.assertNotEqual(copied.project.id, original.project.id)
            self.assertEqual(load_project_snapshot(destination)[0].report_notes, "Osnutek")
            copied.project.report_notes = "Dopolnjena kopija"
            window.save()
            self.assertEqual(original.project.report_notes, "Osnutek")

            window._open_project_path(project_path(source))
            self.assertIs(window._current_workspace(), original)
            self.assertEqual(len(window.workspace_projects), 2)
            window.close()

    def test_failed_autosave_keeps_in_memory_edit_and_recovery_draft(self):
        folder = self.root / "conflict"
        project = Project(name="Preskus")
        first_token = save_project(folder, project)
        with patch("betoncheck.gui.main_window.appdata_dir", return_value=self.root):
            window = MainWindow()
            self.enterContext(patch.object(window, "_confirm_close", return_value=True))
            self.addCleanup(window.close)
            window.open_project_in_workspace(folder, project, first_token)
            ws = window._current_workspace()
            external, token = load_project_snapshot(folder)
            external.report_notes = "Zunanja revizija"
            save_project(folder, external, expected_revision=token)
            ws.project.report_notes = "Neshranjeno moje delo"
            self.assertFalse(window._save_workspace(ws, quiet=True))
            self.assertTrue(ws.dirty)
            self.assertEqual(load_project_snapshot(folder)[0].report_notes, "Zunanja revizija")
            draft = json.loads(window._draft_path(folder).read_text(encoding="utf-8"))
            self.assertEqual(draft["project"]["report_notes"], "Neshranjeno moje delo")
            window.close()

    def test_local_secondary_launch_routes_document_to_primary(self):
        primary = ProjectInstance(self.root)
        self.assertTrue(primary.start([]))
        got = []
        primary.requested.connect(got.extend)
        document = self.root / "Dva projekta.bck"
        client = QProcess()
        client.start(sys.executable, ["-B", "-c", "import sys; from pathlib import Path; "
                                      "from PySide6.QtCore import QCoreApplication; "
                                      "from betoncheck.gui.project_instance import ProjectInstance; "
                                      "app=QCoreApplication([]); "
                                      "route=ProjectInstance(Path(sys.argv[1])); "
                                      "sys.exit(int(route.start([Path(sys.argv[2])])))",
                                      str(self.root), str(document)])
        try:
            for _ in range(200):
                if got and client.state() == QProcess.NotRunning:
                    break
                QTest.qWait(20)
            self.assertEqual(client.exitCode(), 0, bytes(client.readAllStandardError()).decode(errors="replace"))
        finally:
            if client.state() != QProcess.NotRunning:
                client.kill()
                client.waitForFinished(1000)
            primary.server.close()
            primary.lock.unlock()
        self.assertEqual(got, [document])
