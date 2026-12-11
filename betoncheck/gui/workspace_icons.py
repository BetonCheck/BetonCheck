"""Original line icons for the BetonCheck workspace."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from betoncheck.design import COLORS


STROKES = {
    "plus": (((6, 12), (18, 12)), ((12, 6), (12, 18))),
    "close": (((7, 7), (17, 17)), ((17, 7), (7, 17))),
    "grip": (((8, 8), (16, 8)), ((8, 12), (16, 12)), ((8, 16), (16, 16))),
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
    "home": (((3, 11), (12, 4), (21, 11)), ((5, 10), (5, 20), (19, 20), (19, 10)),
             ((10, 20), (10, 14), (14, 14), (14, 20))),
    "section": (((4, 4), (17, 4), (17, 17), (4, 17), (4, 4)), ((4, 12), (17, 12)),
                ((20, 4), (20, 17)), ((18.5, 4), (21.5, 4)), ((18.5, 17), (21.5, 17)),
                ((4, 20), (17, 20)), ((4, 18.5), (4, 21.5)), ((17, 18.5), (17, 21.5))),
    "round": (((16, 5), (19, 8), (20, 12), (19, 16), (16, 19), (12, 20), (8, 19), (5, 16),
               (4, 12), (5, 8), (8, 5), (12, 4), (16, 5)), ((4, 12), (20, 12)),
              ((9, 8), (9.5, 8)), ((14.5, 8), (15, 8)), ((9, 16), (9.5, 16)), ((14.5, 16), (15, 16))),
    "rebar": (((5, 4), (19, 4), (19, 20), (5, 20), (5, 4)), ((8, 7), (16, 7), (16, 17), (8, 17), (8, 7)),
              ((8, 7), (8.5, 7)), ((16, 7), (16.5, 7)), ((8, 17), (8.5, 17)), ((16, 17), (16.5, 17))),
    "punch": (((3, 3), (21, 3), (21, 21), (3, 21), (3, 3)), ((9, 9), (15, 9), (15, 15), (9, 15), (9, 9)),
              ((6, 8), (8, 6), (16, 6), (18, 8), (18, 16), (16, 18), (8, 18), (6, 16), (6, 8))),
    "shear": (((3, 6), (21, 6), (21, 18), (3, 18), (3, 6)), ((6, 16), (11, 8)),
              ((11, 16), (16, 8)), ((16, 16), (20, 9))),
    "deflection": (((3, 8), (21, 8)), ((3, 8), (6, 13), (9, 16), (12, 17), (15, 16), (18, 13), (21, 8)),
                   ((3, 8), (1.5, 12), (4.5, 12), (3, 8)), ((21, 8), (19.5, 12), (22.5, 12), (21, 8))),
    "interaction": (((3, 4), (3, 20), (21, 20)), ((3, 6), (9, 6), (16, 9), (19, 13), (17, 17), (7, 17), (3, 15)),
                    ((11, 12), (12, 12))),
    "loads": (((3, 16), (21, 16)), ((6, 5), (6, 13)), ((3.5, 10.5), (6, 13), (8.5, 10.5)),
              ((12, 5), (12, 13)), ((9.5, 10.5), (12, 13), (14.5, 10.5)), ((18, 5), (18, 13)),
              ((15.5, 10.5), (18, 13), (20.5, 10.5))),
}

TASK_ICONS = {
    "shear_slab": "shear", "rc_beam": "beam", "rc_slab_flexure": "slab", "rc_punching": "punch",
    "uls_shear_detail": "shear", "uls_reinforcement": "rebar", "sls_rect": "section", "sls_round": "round",
    "sls_slenderness": "deflection", "sls_deflection": "deflection", "sls_stress_limits": "chart",
    "ec2_cover": "section", "ec2_anchorage": "rebar", "ec2_wall_detail": "rebar",
    "ec2_local_bearing": "loads", "ec2_rect_uls": "interaction", "ec2_column_second_order": "column",
    "ec0_combinations": "loads", "ec2_strip_shear": "shear", "ec2_strip_steel_min": "rebar",
    "sls_round_nonlinear": "round", "ec2_punching_links": "punch",
}


def task_icon(task_id: str) -> QIcon:
    return workspace_icon(TASK_ICONS.get(task_id, "section"))


def workspace_icon(name: str) -> QIcon:
    icon = QIcon()
    for mode, color in ((QIcon.Normal, COLORS["icon"]), (QIcon.Disabled, COLORS["icon_disabled"])):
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
        painter.setBrush(QColor(COLORS["icon"]))
        painter.drawRoundedRect(QRectF(1, 1, 22, 22), 3, 3)
        painter.setPen(QPen(QColor("#ffffff"), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(QRectF(6.5, 6.5, 11, 11))
        for x, y in ((9, 9), (15, 9), (9, 15), (15, 15)):
            painter.drawPoint(QPointF(x, y))
    return QIcon(pixmap)
