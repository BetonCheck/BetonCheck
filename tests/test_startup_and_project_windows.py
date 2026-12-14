import datetime as dt
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox, QPushButton, QWidget

from betoncheck.core.models import Project, TaskInstance, save_project
from betoncheck.gui.main_window import MainWindow
from betoncheck.gui.window_layout import FrameResize, RESIZE_BAND, RESIZE_CURSORS, resized_frame
from betoncheck.update_manager import UpdateConfig, UpdateError, UpdateManager
from betoncheck.versioning import APP_VERSION


class PolicyServer(BaseHTTPRequestHandler):
    def do_GET(self):
        code, body = self.server.response
        self.send_response(code)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


class VersionPolicyTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.state = Path(directory.name) / "update_state.json"
        patcher = patch("betoncheck.core.update_storage.update_state_file", return_value=self.state)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_release_starts_with_no_server_without_using_an_old_cache(self):
        self.state.write_text("invalid JSON", encoding="utf-8")
        with patch("betoncheck.update_manager.requests.get") as fetch:
            result = UpdateManager(UpdateConfig(url="")).check_on_startup()
        self.assertEqual(result.source, "release")
        self.assertEqual(result.policy["latest_version"], APP_VERSION)
        fetch.assert_not_called()
        self.assertEqual(self.state.read_text(encoding="utf-8"), "invalid JSON")

    def test_real_http_policy_and_offline_cache_expiry(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), PolicyServer)
        with server:
            server.response = (200, json.dumps({"min_required_version": APP_VERSION}).encode())
            port = server.server_port
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                settings = UpdateConfig(url=f"http://127.0.0.1:{port}/policy.json", timeout_s=1)
                manager = UpdateManager(settings)
                self.assertEqual(manager.check_on_startup().source, "online")
                server.response = (404, b"Not found")
                self.assertEqual(manager.check_on_startup().source, "cache")
                server.response = (200, b'{"min_required_version":"invalid"}')
                self.assertEqual(manager.check_on_startup().source, "cache")
            finally:
                server.shutdown()
                worker.join()
        self.assertEqual(manager.check_on_startup().source, "cache")
        with patch.object(manager, "_now_utc", return_value=manager._now_utc() + dt.timedelta(hours=25)):
            with self.assertRaisesRegex(UpdateError, "poteklo"):
                manager.check_on_startup()
        other = UpdateManager(UpdateConfig(url=settings.url + "?other", timeout_s=1))
        with self.assertRaisesRegex(UpdateError, "veljavnega predpomnilnika"):
            other.check_on_startup()

    def test_mandatory_update_cannot_be_avoided_using_cached_policy(self):
        manager = UpdateManager(UpdateConfig(url="https://policy.example.test/version.json"))
        with patch.object(manager, "fetch_policy_online", return_value={"min_required_version": "9.0.0", "latest_version": "9.0.0"}):
            with self.assertRaisesRegex(UpdateError, "prestara"):
                manager.check_on_startup()
        with patch.object(manager, "fetch_policy_online", side_effect=UpdateError("Offline")):
            with self.assertRaisesRegex(UpdateError, "prestara"):
                manager.check_on_startup()

    def test_published_policy_accepts_bolt_fields_and_rejects_redirects(self):
        manager = UpdateManager(UpdateConfig(url="https://policy.example.test/version"))
        with patch("betoncheck.update_manager.requests.get") as fetch:
            response = fetch.return_value.__enter__.return_value
            response.status_code = 200
            response.json.return_value = {"latest_version": "99.0.0", "min_required_version": "0.0.0"}
            self.assertEqual(manager.check_on_startup().latest_available, "99.0.0")
            fetch.assert_called_once_with(manager.cfg.url, timeout=manager.cfg.timeout_s, allow_redirects=False)
            response.status_code = 302
            self.assertEqual(manager.check_on_startup().source, "cache")
            response.json.assert_called_once()


class ProjectWindowsTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        patcher = patch("betoncheck.gui.main_window.appdata_dir", return_value=self.directory)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_drag_geometry_keeps_the_opposite_edge_and_minimum(self):
        rect, minimum, maximum = QRect(50, 80, 600, 450), QSize(340, 250), QSize(900, 600)
        for edge, movement, expected in (
            (Qt.LeftEdge, QPoint(400, 0), QRect(310, 80, 340, 450)),
            (Qt.RightEdge, QPoint(200, 150), QRect(50, 80, 800, 450)),
            (Qt.TopEdge, QPoint(300, -20), QRect(50, 60, 600, 470)),
            (Qt.BottomEdge, QPoint(100, 400), QRect(50, 80, 600, 600)),
            (Qt.TopEdge | Qt.LeftEdge, QPoint(80, 100), QRect(130, 180, 520, 350)),
            (Qt.TopEdge | Qt.RightEdge, QPoint(80, 100), QRect(50, 180, 680, 350)),
            (Qt.BottomEdge | Qt.LeftEdge, QPoint(-80, -100), QRect(-30, 80, 680, 350)),
            (Qt.BottomEdge | Qt.RightEdge, QPoint(80, 100), QRect(50, 80, 680, 550)),
        ):
            self.assertEqual(resized_frame(rect, movement, edge, minimum, maximum), expected)

    def test_all_eight_resize_handles_have_the_system_cursor_and_hide_when_maximized(self):
        window = QWidget(None, Qt.Window | Qt.FramelessWindowHint)
        self.addCleanup(window.close)
        window.resize(600, 400)
        resize = FrameResize(window)
        window.show()
        self.app.processEvents()
        self.assertEqual(len(resize.handles), 8)
        for edge, handle in resize.handles.items():
            self.assertTrue(handle.isVisible())
            self.assertEqual(handle.cursor().shape(), RESIZE_CURSORS[edge])
            self.assertEqual(min(handle.width(), handle.height()), RESIZE_BAND)
            self.assertIs(window.childAt(handle.geometry().center()), handle)
        self.assertIsNone(window.childAt(window.rect().center()))
        window.showMaximized()
        self.app.processEvents()
        self.assertFalse(any(handle.isVisible() for handle in resize.handles.values()))

    def test_plus_menu_opens_the_dialog_and_finds_existing_project_without_resetting_it(self):
        window = MainWindow()
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.hide)
        window.default_project_root = self.directory
        window._startup_monitor_applied = True
        window._maximize_on_first_show = False
        window.show()
        button = window.new_project_pane_btn
        self.assertIn("Desni klik", button.toolTip())
        new, open_existing = window.project_tab_menu.actions()
        self.assertEqual([new.text(), open_existing.text()], ["Nov projekt", "Odpri obstoječi projekt"])
        with patch("betoncheck.gui.main_window.NewProjectDialog") as factory:
            dialog = factory.return_value
            dialog.exec.return_value = QDialog.Rejected
            QTest.mouseClick(button, Qt.LeftButton)
            dialog.exec.assert_called_once()
            dialog.path_edit.setText.assert_called_once_with(str(self.directory))
            self.assertFalse(window.project_tab_menu.isVisible())
            position = button.rect().center()
            QApplication.sendEvent(button, QContextMenuEvent(QContextMenuEvent.Mouse, position, button.mapToGlobal(position)))
            self.assertTrue(window.project_tab_menu.isVisible())
            dialog.exec.assert_called_once()
            window.project_tab_menu.hide()
            new.trigger()
            self.assertEqual(dialog.exec.call_count, 2)

        first, second = (self.directory / name for name in ("A", "B"))
        project = Project(name="A", tasks=[TaskInstance(definition_id="sls_rect", title="Prerez A")])
        save_project(first, project)
        save_project(second, Project(name="B"))
        start_open = next(button for button in window.start_tab.findChildren(QPushButton) if button.text() == "Odpri projekt")
        with patch.object(QFileDialog, "getExistingDirectory", side_effect=(str(first), str(second), str(first), "")) as choose:
            start_open.click()
            workspace = window._current_workspace()
            window.open_task(project.tasks[0].id, workspace)
            original_module = workspace.ui.task_tabs.currentWidget()
            workspace.project.report_notes = "Neshranjena sprememba A"
            open_existing.trigger()
            self.assertEqual(window._current_workspace().project.name, "B")
            # Opening A again must activate the live workspace even if disk contents changed.
            with patch("betoncheck.gui.main_window.load_project_snapshot") as load:
                open_existing.trigger()
            load.assert_not_called()
            self.assertIs(window._current_workspace(), workspace)
            self.assertEqual(workspace.project.report_notes, "Neshranjena sprememba A")
            self.assertIs(workspace.ui.task_tabs.currentWidget(), original_module)
            self.assertEqual(len(window.workspace_projects), 2)
            open_existing.trigger()
            self.assertIs(window._current_workspace(), workspace)
            self.assertEqual(choose.call_count, 4)
            self.assertTrue(all(call.args[1] == "Odpri mapo projekta" for call in choose.call_args_list))

        empty = self.directory / "Empty"
        empty.mkdir()
        with (patch.object(QFileDialog, "getExistingDirectory", return_value=str(empty)),
              patch.object(QMessageBox, "warning") as warning):
            open_existing.trigger()
        warning.assert_called_once_with(window, "BetonCheck", "Izbrana mapa ne vsebuje projekta BetonCheck.")
        self.assertIs(window._current_workspace(), workspace)

        window.set_interface_language("en")
        self.assertEqual([new.text(), open_existing.text()], ["New project", "Open existing project"])
        self.assertIn("Right-click", button.toolTip())
