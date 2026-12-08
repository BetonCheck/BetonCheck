"""Forward document requests to the current user's BetonCheck window."""

from hashlib import sha256
import json
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from betoncheck.core.models import PROJECT_EXTENSION


class ProjectInstance(QObject):
    requested = Signal(list)
    MAX_MESSAGE = 32_768

    def __init__(self, settings_dir, parent=None):
        super().__init__(parent)
        namespace = sha256(str(settings_dir.resolve()).encode("utf-8")).hexdigest()[:20]
        self.endpoint = f"BetonCheck-{namespace}"
        self.lock = QLockFile(str(settings_dir / "instance.lock"))
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.UserAccessOption)
        self.server.newConnection.connect(self._receive_connections)
        self.pending = {}

    def start(self, paths):
        """Return true for the primary process and forward paths from secondary launches."""
        if self.lock.tryLock(0):
            QLocalServer.removeServer(self.endpoint)
            if not self.server.listen(self.endpoint):
                self.lock.unlock()
                raise OSError(self.server.errorString())
            return True
        packet = json.dumps([str(path) for path in paths], ensure_ascii=True).encode("ascii") + b"\n"
        if len(packet) > self.MAX_MESSAGE:
            raise ValueError("Preveč projektov za odpiranje naenkrat.")
        socket = QLocalSocket(self)
        for _ in range(12):
            socket.connectToServer(self.endpoint)
            if socket.waitForConnected(200):
                break
            socket.abort()
        else:
            raise OSError("Vmesnik odprtega programa BetonCheck ni dosegljiv.")
        socket.write(packet)
        if socket.bytesToWrite() and not socket.waitForBytesWritten(1000):
            raise OSError(socket.errorString())
        socket.disconnectFromServer()
        return False

    def _receive_connections(self):
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            socket.setReadBufferSize(self.MAX_MESSAGE + 1)
            self.pending[socket] = bytearray()
            socket.readyRead.connect(lambda s=socket: self._receive(s))
            socket.disconnected.connect(lambda s=socket: self._finish(s))
            self._receive(socket)

    def _finish(self, socket):
        self.pending.pop(socket, None)
        socket.deleteLater()

    def _receive(self, socket):
        buffer = self.pending.get(socket)
        if buffer is None:
            return
        buffer.extend(bytes(socket.readAll()))
        if len(buffer) > self.MAX_MESSAGE:
            socket.abort()
            return
        if not buffer.endswith(b"\n"):
            return
        try:
            paths = json.loads(buffer)
            if isinstance(paths, list):
                self.requested.emit([Path(path) for path in paths if isinstance(path, str) and is_project_argument(path)])
        except (ValueError, TypeError):
            pass
        socket.disconnectFromServer()


def is_project_argument(value):
    path = Path(value)
    return path.suffix.casefold() == PROJECT_EXTENSION or path.name.casefold() == "project.json"
