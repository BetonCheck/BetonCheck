"""Startup progress and license dialogs shared by both interface languages."""
from datetime import datetime, timezone
import math
from threading import Thread

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QGridLayout, QProgressBar, QPushButton, QVBoxLayout, QWidget)

from betoncheck.gui.workspace_icons import brand_icon
from betoncheck.localization import tr
from betoncheck.versioning import APP_VERSION


STATUS = {
    "valid": "Licenca je veljavna.",
    "offline": "Licenca je veljavna v začasnem načinu brez povezave.",
    "unactivated": "Ta naprava še ni aktivirana.",
    "expired": "Licenca je potekla.",
    "revoked": "Licenca je preklicana.",
    "blocked": "Licenca je začasno blokirana.",
    "other_device": "Doseženo je dovoljeno število naprav ali je licenca vezana na staro napravo.",
    "invalid_key": "Licenčni ključ ni veljaven.",
    "unavailable": "Licenčni strežnik ni dosegljiv. Poskusite znova, ko bo povezava na voljo.",
    "rate_limited": "Preveč zahtev za aktivacijo. Poskusite znova čez minuto.",
    "error": "Licence ni bilo mogoče preveriti. Preverite uro računalnika ali se obrnite na podporo.",
    "inactive": "Licenca je deaktivirana.",
    "not_started": "Veljavnost licence se še ni začela.",
    "device_reset": "Aktivacija te naprave je bila ponastavljena.",
    "configuration": "Licenčni strežnik ali javni ključ za preverjanje še ni nastavljen.",
}
KINDS = {"free": "Brezplačna", "trial": "Preizkusna", "commercial": "Komercialna", "permanent": "Trajna"}
PLANS = {"demo": "Demo – 7 dni", "student": "Študentska – 1 leto", "monthly": "Komercialna – 1 mesec",
         "annual": "Komercialna – 1 leto", "permanent": "Trajna"}
LICENSES_URL = "https://betoncheck.bolt.host/licence"
SUPPORT_URL = "mailto:milan.hapok@gmail.com"


class _Sketch(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(105)
        self.phase = 0
        self.timer = QTimer(self, interval=24)
        self.timer.timeout.connect(self.advance)

    def advance(self):
        self.phase = (self.phase + 1) % 120
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(self.width() / 2, self.height() / 2)
        painter.setPen(QPen(QColor("#e2ecf5"), 1))
        for x in range(-130, 131, 20):
            painter.drawLine(x, -49, x, 49)
        for y in range(-40, 41, 20):
            painter.drawLine(-130, y, 130, y)
        painter.setBrush(QColor("#f1f7fb"))
        painter.setPen(QPen(QColor("#648eaa"), 1.5))
        painter.drawRect(QRectF(-69, -34, 138, 68))
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor("#a6c4d9"), 1))
        painter.drawRoundedRect(QRectF(-60, -25, 120, 50), 6, 6)
        opacity = (1 + math.cos(self.phase * math.tau / 120)) * 0.25 + 0.47
        painter.setOpacity(opacity)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#3677a3"))
        for x in (-51, -17, 17, 51):
            painter.drawEllipse(QPointF(x, 17), 3.2, 3.2)
            painter.drawEllipse(QPointF(x, -17), 3.2, 3.2)
        painter.end()


class StartupSplash(QWidget):
    def __init__(self):
        super().__init__(None, Qt.SplashScreen | Qt.FramelessWindowHint)
        self.setObjectName("startupSplash")
        self.setStyleSheet("#startupSplash { background: white; border: 1px solid #cbd9e5; }")
        self.resize(430, 250)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 20, 25, 20)
        line = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(brand_icon().pixmap(35, 35))
        line.addWidget(logo)
        title = QLabel("BetonCheck")
        title.setStyleSheet("font-size: 19px; font-weight: 600; color: #233c52;")
        line.addWidget(title)
        line.addStretch()
        line.addWidget(QLabel(APP_VERSION))
        layout.addLayout(line)
        self.sketch = _Sketch()
        layout.addWidget(self.sketch, 1)
        self.stage = QLabel()
        layout.addWidget(self.stage)
        progress = QProgressBar()
        progress.setRange(0, 0)
        progress.setTextVisible(False)
        progress.setMaximumHeight(5)
        layout.addWidget(progress)
        screen = QApplication.primaryScreen()
        if screen:
            self.move(screen.availableGeometry().center() - self.rect().center())

    def show_stage(self, stage):
        self.stage.setText(tr(stage))
        self.sketch.timer.start()
        self.show()

    def hideEvent(self, event):
        self.sketch.timer.stop()
        super().hideEvent(event)


class LicenseWorker(QObject):
    """Serialize network operations and deliver results on the Qt main thread."""

    completed = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.callback = None
        self.completed.connect(self._receive, Qt.QueuedConnection)

    def submit(self, operation, callback):
        if self.callback is not None:
            return False
        self.callback = callback
        Thread(target=self._perform, args=(operation,), name="BetonCheck licensing", daemon=True).start()
        return True

    def _perform(self, operation):
        try:
            result = operation()
        except Exception as error:
            result = error
        try:
            self.completed.emit(result)
        except RuntimeError:
            # The GUI can close while the network request is still in flight.
            pass

    @Slot(object)
    def _receive(self, result):
        callback, self.callback = self.callback, None
        callback(result)


class LicenseDialog(QDialog):
    requested = Signal(str, str)
    save_requested = Signal()

    def __init__(self, result, *, managing=False, can_save_projects=False, parent=None):
        super().__init__(parent)
        self.managing = managing
        self.setWindowIcon(brand_icon())
        self.setWindowTitle(tr("Licenca BetonCheck" if managing else "Aktivacija BetonChecka"))
        self.setMinimumWidth(420)
        self.setModal(True)
        layout = QVBoxLayout(self)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.fields = QFormLayout()
        layout.addLayout(self.fields)
        self.values = {}
        for label in ("Imetnik licence", "Vrsta licence", "Datum aktivacije", "Velja do",
                      "Preostali dnevi", "Zadnje preverjanje", "Aktivacija naprave", "Licenčni ključ"):
            value = QLabel()
            value.setTextFormat(Qt.PlainText)
            value.setWordWrap(True)
            self.fields.addRow(tr(label), value)
            self.values[label] = value
        credentials = QHBoxLayout()
        self.key = QLineEdit()
        self.key.setMaxLength(128)
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setPlaceholderText(tr("Vnesite licenčni ključ"))
        self.key.setAccessibleName(tr("Licenčni ključ"))
        self.paste = QPushButton(tr("Prilepi"))
        self.paste.clicked.connect(lambda: self.key.setText(QApplication.clipboard().text().strip()))
        credentials.addWidget(self.key, 1)
        credentials.addWidget(self.paste)
        layout.addLayout(credentials)
        self.key.textChanged.connect(self._update_activate)
        self.key.returnPressed.connect(self._activate)
        actions = QHBoxLayout()
        self.activate = QPushButton(tr("Spremeni ključ" if managing else "Aktiviraj"))
        self.activate.clicked.connect(self._activate)
        self.retry = QPushButton(tr("Preveri znova"))
        self.retry.clicked.connect(lambda: self.requested.emit("verify", ""))
        self.deactivate = QPushButton(tr("Deaktiviraj napravo"))
        self.deactivate.clicked.connect(lambda: self.requested.emit("deactivate", ""))
        actions.addWidget(self.activate)
        actions.addWidget(self.retry)
        if managing:
            actions.addWidget(self.deactivate)
        layout.addLayout(actions)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
        self.progress.hide()
        layout.addWidget(self.progress)
        links = QGridLayout()
        if managing:
            links.addWidget(self._link_button("Podaljšaj licenco", LICENSES_URL), 0, 0)
        else:
            links.addWidget(self._link_button("Pridobi demo licenco", f"{LICENSES_URL}#demo"), 0, 0)
            links.addWidget(self._link_button("Kupi licenco", LICENSES_URL), 0, 1)
        layout.addLayout(links)
        footer = QHBoxLayout()
        close = QPushButton(tr("Zapri" if managing else "Zapri program"))
        close.setAutoDefault(False)
        close.clicked.connect(self.reject)
        footer.addWidget(self._link_button("Kontaktiraj podporo", SUPPORT_URL))
        if can_save_projects:
            save = QPushButton(tr("Shrani odprte projekte"))
            save.setAutoDefault(False)
            save.clicked.connect(self.save_requested.emit)
            links.addWidget(save, links.rowCount(), 0, 1, 2)
        footer.addStretch()
        footer.addWidget(close)
        layout.addLayout(footer)
        self.set_result(result)

    def _link_button(self, label, address):
        button = QPushButton(tr(label), self)
        button.setAutoDefault(False)
        button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(address)))
        return button

    def _update_activate(self):
        if hasattr(self, "activate"):
            self.activate.setEnabled(self.key.isEnabled() and bool(self.key.text().strip()))

    def _activate(self):
        if self.activate.isEnabled():
            self.requested.emit("activate", self.key.text())

    def set_busy(self, busy):
        for control in (self.key, self.paste, self.retry):
            control.setEnabled(not busy)
        self._update_activate()
        self.deactivate.setEnabled(not busy and self.has_activation)
        self.progress.setVisible(busy)

    def set_result(self, result, *, retained_claims=None):
        self.status.setText(tr(STATUS[result.status]))
        claims = result.claims or retained_claims or {}
        self.has_activation = bool(claims)
        activation = ("Aktivirana na tej napravi" if result.valid else "Ni potrjena") if claims else ""
        expiration = claims.get("expires_at")
        activated = claims.get("activated_at")
        checked = claims.get("checked_at")
        values = {
            "Imetnik licence": claims.get("holder"),
            "Vrsta licence": tr(PLANS.get(claims.get("plan_code"), KINDS[claims["kind"]])) if claims else "",
            "Datum aktivacije": self._date(activated) if activated else "",
            "Velja do": self._date(expiration) if expiration else tr("Brez časovne omejitve"),
            "Preostali dnevi": self._remaining_days(expiration) if expiration else "",
            "Zadnje preverjanje": self._date(checked) if checked else "",
            "Aktivacija naprave": tr(activation) if activation else "",
            "Licenčni ključ": claims.get("masked_key"),
        }
        for label, widget in self.values.items():
            value = values[label] or ""
            self.fields.setRowVisible(widget, bool(claims and value))
            widget.setText(value)
        if result.valid or result.status == "unactivated":
            self.key.clear()
        self.set_busy(False)

    @staticmethod
    def _date(value):
        return datetime.fromisoformat(value).astimezone().strftime("%Y-%m-%d %H:%M")

    @staticmethod
    def _remaining_days(expiration):
        remaining = datetime.fromisoformat(expiration) - datetime.now(timezone.utc)
        return str(max(0, math.ceil(remaining.total_seconds() / 86400)))
