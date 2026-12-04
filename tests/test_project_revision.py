from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QLockFile

from betoncheck.core.models import (
    Project, ProjectSaveConflict, load_project_snapshot, project_file_revision, save_project,
)


class ProjectRevisionTests(unittest.TestCase):
    def test_external_change_preserves_disk_and_unsaved_work(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            project = Project(name="Preskus", reference="AB-014", revision="R02", client="Naročnik")
            original = save_project(folder, project, expected_revision=None)
            editor, editor_revision = load_project_snapshot(folder)
            self.assertEqual(editor_revision, original)
            self.assertEqual(editor.reference, "AB-014")
            self.assertEqual(editor.revision, "R02")
            self.assertEqual(editor.client, "Naročnik")

            project.report_notes = "Zapis druge delovne seje."
            updated = save_project(folder, project, expected_revision=original)
            editor.report_notes = "Neshranjeni popravki."
            with self.assertRaises(ProjectSaveConflict):
                save_project(folder, editor, expected_revision=editor_revision)

            persisted, current = load_project_snapshot(folder)
            self.assertEqual(current, updated)
            self.assertEqual(persisted.report_notes, "Zapis druge delovne seje.")
            self.assertEqual(editor.report_notes, "Neshranjeni popravki.")
            copy = folder / "copy"
            save_project(copy, editor, expected_revision=None)
            self.assertEqual(load_project_snapshot(copy)[0].report_notes, "Neshranjeni popravki.")

    def test_new_project_and_locked_project_preserve_existing_data(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            project = Project(name="Izvirnik")
            revision = save_project(folder, project, expected_revision=None)
            with self.assertRaises(ProjectSaveConflict):
                save_project(folder, Project(name="Prepis"), expected_revision=None)

            lock = QLockFile(str(folder / ".project.lock"))
            self.assertTrue(lock.tryLock(0))
            try:
                with self.assertRaises(ProjectSaveConflict):
                    save_project(folder, project, expected_revision=revision)
            finally:
                lock.unlock()
            self.assertEqual(project_file_revision(folder), revision)

    def test_atomic_write_failure_keeps_previous_revision_and_releases_lock(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            project = Project(name="Izvirnik")
            original = save_project(folder, project, expected_revision=None)
            project.name = "Popravljeno"
            with patch.object(Path, "replace", side_effect=PermissionError("Datoteka je zasedena.")):
                with self.assertRaises(PermissionError):
                    save_project(folder, project, expected_revision=original)
            self.assertEqual(project_file_revision(folder), original)
            self.assertEqual(list(folder.glob(".project.json.*.tmp")), [])
            replacement = save_project(folder, project, expected_revision=original)
            self.assertEqual(load_project_snapshot(folder)[0].name, "Popravljeno")
            self.assertNotEqual(replacement, original)


if __name__ == "__main__":
    unittest.main()
