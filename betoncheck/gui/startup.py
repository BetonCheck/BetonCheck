"""Orchestrate the primary instance, license checks and Qt startup."""
from datetime import timedelta
from importlib import import_module

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtWidgets import QMessageBox

from betoncheck.gui.license_ui import LicenseDialog, LicenseWorker, StartupSplash
from betoncheck.gui.ui_language import localize
from betoncheck.licensing.manager import LicenseResult, instant, now_utc
from betoncheck.licensing.settings import configured_manager
from betoncheck.localization import tr
from betoncheck.update_manager import UpdateConfig, UpdateError, UpdateManager
from betoncheck.versioning import APP_VERSION


class Startup(QObject):
    def __init__(self, app, directory, policy, documents):
        super().__init__(app)
        self.app = app
        self.directory = directory
        self.policy = policy
        self.pending = list(documents)
        self.window = None
        self.dialog = None
        self.suspended_windows = []
        self.manager = None
        self.result = LicenseResult("unactivated")
        self.splash = StartupSplash()
        self.worker = LicenseWorker(self)
        self.recheck = QTimer(self, singleShot=True)
        self.recheck.timeout.connect(self.check_in_background)
        self.app.setQuitOnLastWindowClosed(False)

    def start(self):
        self.splash.show_stage("Zagon programa …")
        QTimer.singleShot(0, self.check_license)

    def accept_documents(self, documents):
        if self.window is None or not self.result.valid:
            self.pending.extend(documents)
            if self.dialog:
                self.dialog.raise_()
                self.dialog.activateWindow()
            return
        if not documents:
            if self.window.isMinimized():
                self.window.showNormal()
            else:
                self.window.show()
            self.window.raise_()
            self.window.activateWindow()
        for path in documents:
            self.window._open_project_path(path)

    def check_license(self):
        self.splash.show_stage("Preverjanje licence …")
        try:
            self.manager = configured_manager(self.directory)
        except (KeyError, OSError, TypeError, ValueError):
            self.manager = None
        if self.manager is None:
            self.require_activation(LicenseResult("configuration"))
            return
        self.worker.submit(self.manager.verify, self.initial_check)

    def initial_check(self, result):
        result = self._license_result(result)
        if result.valid:
            self.result = result
            self.check_updates()
        else:
            self.require_activation(result)

    def require_activation(self, result):
        self.recheck.stop()
        self.result = result
        self.app.setQuitOnLastWindowClosed(False)
        if self.window is not None:
            for detached in self.window.detached_workspace_tabs.values():
                if detached.isVisible():
                    self.suspended_windows.append(detached)
                    detached.hide()
            self.window.hide()
        self.splash.hide()
        dialog = self.dialog = LicenseDialog(result, can_save_projects=self.window is not None)
        dialog.requested.connect(self.dialog_request)
        dialog.save_requested.connect(self.save_open_projects)
        dialog.rejected.connect(self.close_activation)
        dialog.show()

    def close_activation(self):
        self.dialog.deleteLater()
        self.dialog = None
        if self.window is None or self.window.close():
            self.app.quit()
        else:
            self.require_activation(self.result)

    def save_open_projects(self):
        if self.window is None or self.dialog is None:
            return
        failures = self.window.save_open_projects()
        message = QMessageBox(self.dialog)
        message.setWindowTitle("BetonCheck")
        message.setTextFormat(Qt.PlainText)
        if failures:
            message.setIcon(QMessageBox.Warning)
            message.setText(tr("Nekaterih projektov ni bilo mogoče shraniti."))
            message.setDetailedText("\n\n".join(failures))
        else:
            message.setIcon(QMessageBox.Information)
            message.setText(tr("Vse spremembe shranjene"))
        message.exec()

    def dialog_request(self, action, key):
        dialog = self.dialog
        if not dialog:
            return
        if self.manager is None:
            try:
                self.manager = configured_manager(self.directory)
            except (KeyError, OSError, TypeError, ValueError):
                return
            if self.manager is None:
                return
        if action == "deactivate":
            answer = QMessageBox.question(dialog, tr("Deaktiviraj napravo"),
                                          tr("Želite sprostiti aktivacijo te naprave?"))
            if answer != QMessageBox.Yes:
                return
        operations = {"activate": lambda: self.manager.activate(key), "verify": self.manager.verify,
                      "deactivate": self.manager.deactivate}
        if self.worker.submit(operations[action], lambda result: self.dialog_result(dialog, action, result)):
            dialog.set_busy(True)

    def dialog_result(self, dialog, action, result):
        result = self._license_result(result)
        if result.valid:
            self.result = result
            if not dialog.managing:
                if self.dialog is dialog:
                    self.dialog = None
                    dialog.accept()
                    dialog.deleteLater()
                    if self.window is None:
                        self.check_updates()
                    else:
                        self.app.setQuitOnLastWindowClosed(True)
                        self.window.show()
                        for detached in self.suspended_windows:
                            detached.show()
                        self.suspended_windows.clear()
                        self.accept_documents(self.take_pending())
                        self.schedule_recheck()
                return
            if self.dialog is dialog:
                dialog.set_result(result)
            self.schedule_recheck()
        elif dialog.managing and action == "verify":
            self.lock_workbench(result)
        elif dialog.managing and action == "deactivate" and result.status == "unactivated":
            self.lock_workbench(result)
        elif self.dialog is dialog:
            dialog.set_result(result, retained_claims=self.result.claims if dialog.managing else None)

    def lock_workbench(self, result):
        if self.dialog is not None:
            previous, self.dialog = self.dialog, None
            previous.reject()
        self.require_activation(result)

    def check_updates(self):
        self.splash.show_stage("Preverjanje posodobitev …")
        update = UpdateManager(UpdateConfig())
        operation = (lambda: update.check_local_policy(self.policy)) if self.policy else update.check_on_startup
        self.worker.submit(operation, self.update_checked)

    def update_checked(self, result):
        if isinstance(result, Exception):
            self.splash.hide()
            message = tr(str(result)) if isinstance(result, UpdateError) else tr("Preverjanje posodobitev ni uspelo.")
            QMessageBox.critical(None, "BetonCheck", message)
            self.app.quit()
            return
        if result.latest_available:
            QMessageBox.information(self.splash, "BetonCheck",
                                    tr("Na voljo je nova verzija: {latest} (trenutna {current}).",
                                       latest=result.latest_available, current=APP_VERSION))
        self.splash.show_stage("Nalaganje računskih modulov …")
        self.worker.submit(lambda: import_module("betoncheck.tasks.registry"),
                           lambda loaded: self.modules_loaded(loaded, result))

    def modules_loaded(self, loaded, update):
        if isinstance(loaded, Exception):
            self.splash.hide()
            QMessageBox.critical(None, "BetonCheck", tr("Računskih modulov ni bilo mogoče naložiti."))
            self.app.quit()
            return
        self.build_window(update)

    def build_window(self, update):
        from betoncheck.gui.main_window import MainWindow
        self.splash.show_stage("Priprava delovnega okolja …")
        self.window = MainWindow()
        if self.policy:
            localize(self.window, "BetonCheck · razvojni zagon", "setWindowTitle")
        self.window.license_action.triggered.connect(self.show_license)
        self.window.show()
        self.splash.close()
        self.app.setQuitOnLastWindowClosed(True)
        self.accept_documents(self.take_pending())
        self.schedule_recheck()
        if update.source == "cache":
            self.window.statusBar().showMessage(tr("Spletna politika ni dosegljiva. Uporabljena je zadnja veljavna politika različic."), 10000)
        if self.result.status == "offline":
            self.window.statusBar().showMessage(tr("Licenca je veljavna v začasnem načinu brez povezave."), 12000)
        expires = self.result.claims.get("expires_at")
        if expires and instant(expires) - now_utc() <= timedelta(days=14):
            self.window.statusBar().showMessage(
                tr("Licenca poteče {date}.", date=LicenseDialog._date(expires)), 15000)

    def take_pending(self):
        paths, self.pending = self.pending, []
        return list(dict.fromkeys(paths))

    def show_license(self):
        if self.dialog:
            self.dialog.raise_()
            return
        dialog = self.dialog = LicenseDialog(self.result, managing=True, parent=self.window)
        dialog.requested.connect(self.dialog_request)
        dialog.finished.connect(lambda: self.dismiss_management(dialog))
        dialog.show()

    def dismiss_management(self, dialog):
        if dialog is self.dialog:
            self.dialog = None
        dialog.deleteLater()

    def schedule_recheck(self):
        claims = self.result.claims
        now = now_utc()
        horizons = [now + timedelta(minutes=15)]
        if claims["expires_at"]:
            horizons.append(instant(claims["expires_at"]))
        if claims["offline_until"] != claims["checked_at"]:
            horizons.append(instant(claims["offline_until"]))
        seconds = (min(horizons) - now).total_seconds()
        self.recheck.start(max(1000, int(seconds * 1000)))

    def check_in_background(self):
        if not self.worker.submit(self.manager.verify, self.background_checked):
            self.recheck.start(1000)

    def background_checked(self, result):
        result = self._license_result(result)
        if result.valid:
            self.result = result
            if self.dialog and self.dialog.managing:
                self.dialog.set_result(result)
            self.schedule_recheck()
        else:
            self.lock_workbench(result)

    @staticmethod
    def _license_result(result):
        return result if isinstance(result, LicenseResult) else LicenseResult("error")
