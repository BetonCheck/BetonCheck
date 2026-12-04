"""Original line icons for the BetonCheck workspace."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


STROKES = {
    "save": (((4, 3), (16, 3), (20, 7), (20, 20), (4, 20), (4, 3)),
             ((8, 3), (8, 9), (15, 9), (15, 3)), ((7, 20), (7, 14), (17, 14), (17, 20))),
    "add": (((5, 3), (15, 3), (19, 7), (19, 20), (5, 20), (5, 3)),
            ((15, 3), (15, 7), (19, 7)), ((9, 13), (15, 13)), ((12, 10), (12, 16))),
    "open": (((3, 18), (3, 7), (9, 7), (11, 9), (21, 9), (18, 19), (3, 19), (6, 12), (19, 12)),),
    "grid": (((4, 5), (20, 5), (20, 19), (4, 19), (4, 5)),
             ((4, 10), (20, 10)), ((4, 14.5), (20, 14.5)), ((10, 5), (10, 19))),
    "chart": (((4, 4), (4, 19), (21, 19)), ((7, 15), (11, 10), (15, 13), (20, 6))),
    "paper": (((5, 3), (15, 3), (19, 7), (19, 20), (5, 20), (5, 3)),
              ((15, 3), (15, 7), (19, 7)), ((8, 11), (16, 11)), ((8, 15), (16, 15))),
    "navigator": (((3, 5), (21, 5), (21, 19), (3, 19), (3, 5)),
                  ((10, 5), (10, 19)), ((5, 9), (8, 9)), ((5, 12), (8, 12)), ((5, 15), (8, 15))),
    "beam": (((3, 8), (21, 8), (21, 13), (3, 13), (3, 8)),
             ((5, 13), (2, 18), (8, 18), (5, 13)), ((18, 13), (15, 18), (21, 18), (18, 13))),
    "column": (((6, 3), (15, 3), (18, 6), (18, 18), (15, 21), (6, 21), (6, 3)),
               ((6, 3), (9, 6), (18, 6)), ((9, 6), (9, 18), (18, 18)), ((6, 21), (9, 18))),
    "slab": (((3, 9), (14, 4), (21, 9), (10, 14), (3, 9)),
             ((3, 9), (3, 13), (10, 18), (21, 13), (21, 9)), ((10, 14), (10, 18))),
    "detail": (((4, 4), (20, 4), (20, 20), (4, 20), (4, 4)),
               ((7, 16), (7, 8), (17, 8)), ((11, 16), (11, 12), (17, 12)), ((15, 16), (18, 16))),
}


def workspace_icon(name: str) -> QIcon:
    icon = QIcon()
    for mode, color in ((QIcon.Normal, "#487cc5"), (QIcon.Disabled, "#8493a5")):
        pixmap = QPixmap(48, 48)
        pixmap.setDevicePixelRatio(2)
        pixmap.fill(Qt.transparent)
        with QPainter(pixmap) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(QPen(QColor(color), 1.65, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            for stroke in STROKES[name]:
                path = QPainterPath(QPointF(*stroke[0]))
                for point in stroke[1:]:
                    path.lineTo(QPointF(*point))
                painter.drawPath(path)
        icon.addPixmap(pixmap, mode)
    return icon


def brand_icon() -> QIcon:
    pixmap = QPixmap(48, 48)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.transparent)
    with QPainter(pixmap) as painter:
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#326bc4"))
        painter.drawRoundedRect(QRectF(1, 1, 22, 22), 3, 3)
        painter.setPen(QPen(QColor("#ffffff"), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(QRectF(6.5, 6.5, 11, 11))
        for x, y in ((9, 9), (15, 9), (9, 15), (15, 15)):
            painter.drawPoint(QPointF(x, y))
    return QIcon(pixmap)
