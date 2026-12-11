"""Shared element sketch geometry used by screen, image exports and PDF reports."""

from __future__ import annotations

from math import cos, isfinite, pi, sin, sqrt, tau
from re import sub
from xml.sax.saxutils import escape

from PySide6.QtCore import QRectF
from reportlab.graphics.renderSVG import drawToString
from reportlab.graphics.shapes import Circle, Drawing, Ellipse, Line, Path, Polygon, Rect, String
from reportlab.lib.colors import HexColor

from betoncheck.core.models import Element
from betoncheck.design import COLORS
from betoncheck.localization import report_tr
from betoncheck.reporting.interaction_plot import axis_limits
from betoncheck.tasks.concrete_checks import FieldInputError, display_value, report_font_name, report_styles
from betoncheck.tasks.service_checks import validate_rectangular_rows


WIDTH, HEIGHT = 620, 355

RECTANGULAR = {
    "rc_beam", "rc_slab_flexure", "uls_shear_detail", "uls_reinforcement", "sls_rect", "sls_deflection",
    "ec2_rect_uls", "ec2_column_second_order", "ec2_strip_shear", "ec2_strip_steel_min", "shear_slab",
}
CIRCULAR = {"sls_round", "sls_round_nonlinear"}
PUNCHING = {"rc_punching", "ec2_punching_links"}

VIEW_LABELS = {
    "section": "Prečni prerez", "plan": "Tloris preboja", "span": "Vzdolžni pogled",
    "wall": "Pogled na steno", "cover": "Detajl krovnega sloja",
    "anchorage": "Detajl palice", "bearing": "Območje lokalnega tlaka", "slenderness": "Razpon in statična višina",
    "moment": "Diagram momentov", "deflections": "Diagram pomikov", "stress": "Napetosti",
}

LEGACY_FIELDS = {
    "b": ("b_cm", 10), "h": ("h_cm", 10), "a": ("a_s_tension_cm", 10),
    "VEd": ("VEd_kN", 1), "N": ("NEd_kN", 1), "s": ("s_cm", 10),
    "phi": ("phi_mm", 1), "legs": ("n_legs", 1), "as_long": ("Asl_cm2", 100),
}

LOAD_KEYS = (
    "N", "NEd", "M", "MEd", "V", "VEd", "M0", "Mqp", "Mx", "My", "q",
    "MA", "MB", "V_x", "V_y", "N_x", "N_y", "force",
)


def numeric(value):
    try:
        result = float(str(value).replace(",", "."))
    except (ValueError, TypeError):
        return None
    return result if isfinite(result) else None



def element_views(task_id: str) -> tuple[str, ...]:
    if task_id in PUNCHING:
        return ("plan",)
    if task_id in RECTANGULAR | CIRCULAR:
        if task_id == "sls_deflection":
            return ("section", "span", "moment", "deflections")
        return ("section", "stress") if task_id == "sls_rect" else ("section",)
    detail = {
        "ec2_wall_detail": "wall", "ec2_cover": "cover", "ec2_anchorage": "anchorage",
        "ec2_local_bearing": "bearing", "sls_slenderness": "slenderness",
    }.get(task_id)
    return (detail,) if detail else ()


class ElementDiagram:
    def __init__(self, definition, element: Element | None, translate=report_tr, *, show_dimensions=True, print_style=False):
        self.definition = definition
        self.task_id = definition.meta.id
        self.element = element
        self.translate = translate
        self.show_dimensions = show_dimensions
        self.print_style = print_style
        self.section_rect: QRectF | None = None
        self.dimension_labels: dict[str, QRectF] = {}
        self.bar_zones: dict[bool, QRectF] = {}
        self.inspection_zones: dict[str, QRectF] = {}
        self.values = self.read_values()
        self.steps = {
            row["label"]: numeric(row["value"]) for row in (element.results or {}).get("steps", ())
            if isinstance(row, dict) and "label" in row and "value" in row
        } if element else {}
        profile = (element.results or {}).get("span_profile") if element else None
        self.span_profile = profile if isinstance(profile, dict) else {}
        profile = (element.results or {}).get("section_profile") if element else None
        self.section_profile = profile if isinstance(profile, dict) else {}
        self.font = report_font_name()
        self.background, self.grid, self.ink, self.concrete, self.steel, self.accent, self.zone = (
            HexColor(COLORS[key]) for key in ("sketch_background", "sketch_grid", "text", "sketch_concrete",
                                            "sketch_steel", "accent", "sketch_zone")
        )
        if print_style:
            self.background = HexColor("#ffffff")
            self.concrete = HexColor("#f1f3f5")
            self.steel = HexColor("#3d4d5c")

    def read_values(self):
        if self.element is None:
            return {}
        element = self.element
        if self.task_id == "shear_slab":
            data = {
                **self.definition.default_element_inputs(), **self.definition.default_chosen_reinf(),
                **element.inputs, **element.chosen_reinf,
            }
            return {
                key: value * factor for key, (source, factor) in LEGACY_FIELDS.items()
                if (value := numeric(data.get(source))) is not None
            }

        values = {}
        for field in self.definition.fields:
            try:
                value = field.read(element.inputs)
            except FieldInputError:
                continue
            if value is not None:
                values[field.key] = value
        return values

    def caption(self, mode: str) -> tuple[str, str]:
        loads = []
        for field in getattr(self.definition, "fields", ()):
            if field.key in LOAD_KEYS and field.key in self.values:
                symbol = field.label.split(" · ", 1)[0].strip("|")
                loads.append(f"{symbol} = {display_value(self.values[field.key], field.unit)}")
        if self.task_id == "shear_slab":
            for key, symbol in (("VEd", "VEd"), ("N", "NEd (+ tlak)")):
                if key in self.values:
                    loads.append(f"{self.translate(symbol)} = {display_value(self.values[key], 'kN')}")

        note = "Shematski prikaz. Kotirane vrednosti so iz trenutnih vnosov."
        if mode == "plan":
            note = "Tloris polnih kontrolnih obsegov. Oddaljenosti do robov in odprtin so med vhodnimi podatki."
        elif mode == "span":
            note = "Puščice prikazujejo predznak q. Podporna simbola označujeta krajišči modela."
        elif mode == "moment":
            note = "Upogibni moment M(x) po razponu. Pozitivni predznak pomeni nateg spodaj."
        elif mode == "deflections":
            note = "Pomik glede na tetivo med podporama. Pozitivni predznak je navzdol."
        elif mode == "stress":
            note = "Tlak je pozitiven, nateg negativen. Beton in armatura imata ločeno merilo vodoravne osi."
        elif mode == "section" and self.task_id == "sls_round_nonlinear":
            depth = self.steps.get("Višina tlačne cone") or 0
            if depth and self.steps.get("Ukrivljenost") is not None:
                note = "Barvno polje prikazuje tlačno cono."
                if depth < self.values.get("D", 0):
                    note += " Črtkana črta označuje nevtralno os znotraj prereza."
        elif self.task_id in {"shear_slab", "uls_shear_detail"}:
            v = self.values
            if all(key in v for key in ("legs", "phi", "s")):
                reinforcement = self.translate(
                    "Strižna armatura: {legs} krakov × Ø{diameter}, razmik {spacing}.",
                    legs=display_value(v["legs"], ""), diameter=display_value(v["phi"], "mm"),
                    spacing=display_value(v["s"], "mm"),
                )
                return f"{self.translate(note)} {reinforcement}", "  ·  ".join(loads)
        return self.translate(note), "  ·  ".join(loads)

    def drawing(self, mode: str, *, preview: bool = False) -> Drawing | None:
        self.section_rect = None
        self.dimension_labels.clear()
        self.bar_zones.clear()
        self.inspection_zones.clear()
        drawing = Drawing(WIDTH, HEIGHT)
        if preview or not self.print_style:
            drawing.add(Rect(0, 0, WIDTH, HEIGHT, fillColor=self.background, strokeColor=None if preview else self.grid))
        if preview:
            for x in range(34, 600, 24):
                self.line(drawing, x, 20, x, 335, self.grid, 0.6)
            for y in range(23, 333, 24):
                self.line(drawing, 32, y, 588, y, self.grid, 0.6)

        renderer = {
            "section": self.section, "plan": self.plan, "span": self.span, "wall": self.wall,
            "cover": self.cover, "anchorage": self.anchorage, "bearing": self.bearing,
            "slenderness": self.slenderness, "stress": self.stress_profile,
            "moment": lambda surface: self.span_chart(surface, mode),
            "deflections": lambda surface: self.span_chart(surface, mode),
        }.get(mode)
        if renderer is None:
            return None
        if not renderer(drawing):
            if not preview:
                return None
            message = (
                "Za prikaz diagrama izračunajte izbrani element."
                if self.element is not None and mode in {"moment", "deflections", "stress"}
                else "Za prikaz izberite element in preverite vnose."
            )
            self.text(drawing, 310, 170, self.translate(message), centered=True)
        return drawing

    def svg(self, mode: str, *, preview: bool = False) -> bytes | None:
        diagram = self.drawing(mode, preview=preview)
        if diagram is None:
            return None
        data = drawToString(diagram)
        note, loads = self.caption(mode)
        view = self.translate(VIEW_LABELS[mode])
        title = f"{self.element.name} · {view}" if self.element else view
        data = sub(r"<!DOCTYPE svg[^>]*>\s*", "", data, count=1)
        data = data.replace("<title>...</title>", f"<title>{escape(title)}</title>")
        data = data.replace("<desc>...</desc>", f"<desc>{escape(' '.join(filter(None, (note, loads))))}</desc>")
        return data.replace(f"font-family: {self.font};", "font-family: sans-serif;").encode("utf-8")

    def text(self, p, x, y, text, *, centered=False, color=None):
        p.add(String(x, HEIGHT - y, self.translate(text), textAnchor="middle" if centered else "start",
                     fontName=self.font, fontSize=16, fillColor=color or self.ink))

    @staticmethod
    def line(p, x1, y1, x2, y2, color, width=1.5, dash=False):
        p.add(Line(x1, HEIGHT - y1, x2, HEIGHT - y2, strokeColor=color, strokeWidth=width,
                   strokeDashArray=[6, 4] if dash else None))

    def circular_zone(self, p, rect, top, depth):
        radius, cx, cy = rect.width() / 2, rect.center().x(), rect.center().y()
        low, high = max(rect.top(), top), min(rect.bottom(), top + depth)
        ordinates = [low + (high - low) * index / 48 for index in range(49)]
        halves = [sqrt(max(0, radius**2 - (y - cy)**2)) for y in ordinates]
        left = [coordinate for y, half in zip(ordinates, halves) for coordinate in (cx - half, HEIGHT - y)]
        right = [coordinate for y, half in zip(reversed(ordinates), reversed(halves))
                 for coordinate in (cx + half, HEIGHT - y)]
        p.add(Polygon(left + right, fillColor=self.zone, strokeColor=None))
        # Restore the section outline over the clipped compression fill.
        p.add(Ellipse(cx, HEIGHT - cy, radius, radius, fillColor=None, strokeColor=self.ink, strokeWidth=2))
        if depth < rect.height() - 0.01:
            axis = high if abs(low - rect.top()) < 0.01 else low
            half = sqrt(max(0, radius**2 - (axis - cy)**2))
            self.line(p, cx - half, axis, cx + half, axis, self.accent, dash=True)

    def dimension(self, p, start, end, label, *, field=None):
        if not self.show_dimensions:
            return
        x1, y1 = start
        x2, y2 = end
        self.line(p, x1, y1, x2, y2, self.accent)
        if y1 == y2:
            for x in (x1, x2):
                self.line(p, x, y1 - 5, x, y1 + 5, self.accent)
            self.text(p, (x1 + x2) / 2, y1 + 22, label, centered=True, color=self.accent)
            if field:
                self.dimension_labels[field] = QRectF((x1 + x2) / 2 - 60, y1 + 5, 120, 25)
        else:
            for y in (y1, y2):
                self.line(p, x1 - 5, y, x1 + 5, y, self.accent)
            self.text(p, x1 + 10, (y1 + y2) / 2 + 5, label, color=self.accent)
            if field:
                self.dimension_labels[field] = QRectF(x1 + 7, (y1 + y2) / 2 - 13, 118, 25)

    @staticmethod
    def fit(b, h, width=330, height=208, x=258, y=157):
        scale = min(width / b, height / h)
        shape = QRectF(x - b * scale / 2, y - h * scale / 2, b * scale, h * scale)
        return shape, scale

    def outline(self, p, rect, *, circle=False):
        if circle:
            p.add(Ellipse(rect.center().x(), HEIGHT - rect.center().y(), rect.width() / 2, rect.height() / 2,
                          fillColor=self.concrete, strokeColor=self.ink, strokeWidth=2))
        else:
            p.add(Rect(rect.left(), HEIGHT - rect.bottom(), rect.width(), rect.height(),
                       fillColor=self.concrete, strokeColor=self.ink, strokeWidth=2))

    def dot(self, p, x, y, radius):
        p.add(Circle(x, HEIGHT - y, radius, fillColor=self.steel, strokeColor=None))

    def section(self, p):
        v = self.values
        round_section = self.task_id in CIRCULAR
        b = v.get("D") if round_section else v.get("b", 1000 if self.task_id == "rc_slab_flexure" else None)
        h = v.get("D") if round_section else v.get("h")
        if not b or not h or min(b, h) <= 0:
            return False
        rect, scale = self.fit(b, h)
        self.section_rect = rect
        moment = v.get("M", v.get("MEd", 0))
        strip = rect.height() / 4
        top = QRectF(rect.left(), rect.top(), rect.width(), strip)
        bottom = QRectF(rect.left(), rect.bottom() - strip, rect.width(), strip)
        self.inspection_zones.update(section=rect, compression=(top if moment > 0 else bottom if moment < 0 else rect),
                                     tension=(bottom if moment > 0 else top if moment < 0 else rect))
        self.outline(p, rect, circle=round_section)
        if round_section:
            note = self.circular_bars(p, rect, scale, h)
            self.dimension(p, (rect.left(), rect.bottom() + 16), (rect.right(), rect.bottom() + 16),
                           f"D = {display_value(h, 'mm')}", field="D")
        else:
            axis = self.section_profile.get("axis")
            if axis is not None and 0 < axis < h:
                depth = axis * scale
                top_compressed = self.section_profile["concrete"][0][1] > 0
                zone_top = rect.top() if top_compressed else rect.top() + depth
                zone_height = depth if top_compressed else rect.height() - depth
                p.add(Rect(rect.left(), HEIGHT - zone_top - zone_height, rect.width(), zone_height,
                           fillColor=self.zone, strokeColor=self.ink, strokeWidth=1))
                self.line(p, rect.left(), rect.top() + depth, rect.right(), rect.top() + depth, self.accent, dash=True)
            note = self.rectangular_bars(p, rect, scale, b, h)
            self.dimension(p, (rect.left(), rect.bottom() + 16), (rect.right(), rect.bottom() + 16),
                           f"b = {display_value(b, 'mm')}", field="b")
            self.dimension(p, (rect.right() + 15, rect.top()), (rect.right() + 15, rect.bottom()),
                           f"h = {display_value(h, 'mm')}", field="h")
        if note:
            self.text(p, 310, 325, note, centered=True, color=self.steel)
        return True

    def stress_profile(self, p):
        concrete = self.section_profile.get("concrete", [])
        steel = self.section_profile.get("steel", [])
        height = self.values.get("h")
        if not height or not concrete or not steel:
            return False
        y_top, y_bottom = 80, 285
        axis = self.section_profile.get("axis")
        if axis is not None:
            y_axis = y_top + (y_bottom - y_top) * axis / height
            self.line(p, 32, y_axis, 588, y_axis, self.accent, 1, dash=True)
            self.text(p, 310, 318, self.translate("Nevtralna os od zgoraj · {depth}",
                                                 depth=display_value(axis, "mm")), centered=True)
        for label, series, cx, color in (
            ("Beton [MPa]", concrete, 155, self.accent),
            ("Armatura [MPa]", steel, 465, self.steel),
        ):
            self.text(p, cx, 53, self.translate(label), centered=True)
            self.line(p, cx, y_top - 9, cx, y_bottom + 9, self.ink)
            scale = 91 / max(1, max(abs(value) for _, value in series))
            points = [(cx + value * scale, y_top + depth / height * (y_bottom - y_top)) for depth, value in series]
            if series is concrete:
                for start, end in zip(points, points[1:]):
                    self.line(p, *start, *end, color, 2.4)
            for (x, y), (_, value) in zip(points, series):
                self.line(p, cx, y, x, y, color, 1)
                p.add(Circle(x, HEIGHT - y, 3.2, fillColor=color, strokeColor=None))
                if value or y in (y_top, y_bottom):
                    self.text(p, x - 30 if value > 0 else x + 31, y - 10,
                              display_value(value, ""), centered=True, color=color)
        return True

    def circular_bars(self, p, rect, scale, diameter):
        v = self.values
        a, n, phi = (v.get(key) for key in ("a", "n", "diameter"))
        if a is None or n is None or phi is None or not 4 <= n <= 200 or int(n) != n:
            return "Preverite odmik, premer in število palic."
        radius = diameter / 2 - a
        if radius <= 0 or a <= phi / 2 or 2 * radius * sin(pi / n) <= phi:
            return "Vnesena razporeditev palic ni geometrijsko izvedljiva."
        x = self.steps.get("Višina tlačne cone")
        curvature = self.steps.get("Ukrivljenost")
        if self.task_id == "sls_round_nonlinear" and x is not None and curvature is not None and 0 < x <= diameter:
            bottom = curvature < 0
            depth = x * scale
            edge = rect.bottom() - depth if bottom else rect.top()
            self.circular_zone(p, rect, edge, depth)
            self.text(p, rect.right() + 11, rect.center().y(), f"x = {display_value(x, 'mm')}", color=self.accent)
        for i in range(int(n)):
            angle = tau * i / n
            y_sign = 1 if self.task_id == "sls_round_nonlinear" else -1
            self.dot(p, rect.center().x() + radius * scale * sin(angle),
                     rect.center().y() + y_sign * radius * scale * cos(angle), max(1.25, phi * scale / 2))
        return f"{int(n)} × Ø{display_value(phi, 'mm')}  ·  odmik osi {display_value(a, 'mm')}"

    def rectangular_bars(self, p, rect, scale, b, h):
        v = self.values
        rows = []
        if self.task_id in {"sls_rect", "sls_deflection"}:
            margin = v.get("side_axis")
            if self.task_id == "sls_rect" and all(key in v for key in ("n", "nt", "diameter", "diameter_top", "a", "at", "side_axis")):
                try:
                    validate_rectangular_rows(v)
                except FieldInputError as exc:
                    return str(exc)
            for count, phi, offset, top in (("n", "diameter", "a", False), ("nt", "diameter_top", "at", True)):
                if (n := v.get(count, 0)):
                    rows.append((n, v.get(phi), v.get(offset), top, margin))
        elif self.task_id == "uls_reinforcement":
            phi, cover, link = (v.get(key) for key in ("phi", "cover", "link"))
            if None not in (phi, cover, link):
                a = cover + link + phi / 2
                rows.append((v.get("n1"), phi, a, False, a))
                if (n2 := v.get("n2", 0)):
                    rows.append((n2, phi, a + phi + v.get("gap2", 0), False, a))
                if 2 * cover < min(b, h):
                    inset = cover * scale
                    link_box = rect.adjusted(inset, inset, -inset, -inset)
                    p.add(Rect(link_box.left(), HEIGHT - link_box.bottom(), link_box.width(), link_box.height(),
                               rx=4, ry=4, fillColor=None, strokeColor=self.steel, strokeWidth=1.5))
        if rows:
            labels = []
            for n, phi, a, top, margin in rows:
                if n is None or phi is None or a is None or not 1 <= n <= 100 or int(n) != n:
                    return "Preverite število, premer in odmik palic."
                side = margin if margin is not None else phi / 2
                if a <= phi / 2 or a >= h or (n > 1 and (side < phi / 2 or 2 * side + (n - 1) * phi > b)):
                    return "Vnesena razporeditev palic ni geometrijsko izvedljiva."
                y = rect.top() + (a if top else h - a) * scale
                if self.task_id == "sls_rect":
                    self.bar_zones[top] = QRectF(rect.left(), y - max(7, phi * scale / 2), rect.width(),
                                                2 * max(7, phi * scale / 2))
                if margin is None and n > 1:
                    self.line(p, rect.left() + 3, y, rect.right() - 3, y, self.steel, 2, dash=True)
                else:
                    for idx in range(int(n)):
                        x = b / 2 if n == 1 else side + (b - 2 * side) * idx / (n - 1)
                        self.dot(p, rect.left() + x * scale, y, max(1.25, phi * scale / 2))
                labels.append(f"{int(n)} × Ø{display_value(phi, 'mm')}")
            return "  ·  ".join(labels)
        if self.task_id == "shear_slab" and "a" in v:
            depths = [h - v["a"]]
        elif "a_bottom" in v or "a_top" in v:
            depths = [depth for depth in (v.get("a_top"), h - v["a_bottom"] if "a_bottom" in v else None) if depth is not None]
        else:
            depths = [v[key] for key in ("d", "d_x", "d_y") if key in v]
            if v.get("MEd", 0) < 0:
                depths = [h - depth for depth in depths]
        if not depths or any(not 0 < depth < h for depth in depths):
            return "Preverite statično višino oziroma lego armature." if depths else ""
        for depth in depths:
            y = rect.top() + depth * scale
            self.line(p, rect.left() + 3, y, rect.right() - 3, y, self.steel, 2, dash=True)
        if self.task_id == "shear_slab":
            return f"Težišče armature  ·  d = {display_value(depths[0], 'mm')}"
        if len(depths) == 1 and "d" in v:
            return f"Težišče armature  ·  d = {display_value(v['d'], 'mm')}"
        return "Osi slojev armature"

    def plan(self, p):
        v = self.values
        if any(key not in v for key in ("cx", "cy", "dx", "dy", "h")):
            return False
        b, h = v["cx"], v["cy"]
        d = (v["dx"] + v["dy"]) / 2
        if max(v["dx"], v["dy"]) >= v["h"]:
            return False
        r_outer = self.steps.get("Oddaljenost zunanjega obsega od roba stebra")
        offsets = [(2 * d, "u1", self.accent)]
        count = v.get("rings", 0)
        if 2 <= count <= 50 and int(count) == count and "first" in v and "sr" in v:
            offsets.extend((v["first"] + i * v["sr"], "", self.steel) for i in range(int(count)))
        if r_outer is not None and r_outer > 0:
            offsets.append((r_outer, "uout", self.accent))
        outer = max(r for r, _, _ in offsets)
        _, scale = self.fit(b + 2 * outer, h + 2 * outer, width=320, height=230)
        rect = QRectF(258 - b * scale / 2, 157 - h * scale / 2, b * scale, h * scale)
        self.inspection_zones["support"] = rect
        for radius, label, color in offsets:
            delta = radius * scale
            outline = rect.adjusted(-delta, -delta, delta, delta)
            p.add(Rect(outline.left(), HEIGHT - outline.bottom(), outline.width(), outline.height(),
                       rx=delta, ry=delta, fillColor=None, strokeColor=color, strokeWidth=1.6 if label else 1,
                       strokeDashArray=[6, 4] if label else None))
            if label:
                self.inspection_zones[label] = outline
                self.text(p, outline.right() + 9, outline.center().y() - (8 if label == "u1" else -17), label, color=color)
        self.outline(p, rect)
        self.text(p, 258, 311, self.translate("Steber {b} × {h}  ·  d = {d}").format(
            b=display_value(b, "mm"), h=display_value(h, "mm"), d=display_value(d, "mm")), centered=True)
        edge, opening = v.get("edge_gap"), v.get("opening_gap")
        if (edge is not None and edge <= 2 * d) or (opening is not None and opening <= 6 * d):
            self.text(p, 310, 337, "Vhodne razdalje ne dopuščajo prikazanega polnega obsega.", centered=True, color=self.steel)
        elif count and "first" in v and "sr" in v:
            self.text(p, 310, 337, "Oranžno: vneseni obsegi prebojne armature.", centered=True, color=self.steel)
        return True

    def arrow(self, p, x, start, end):
        self.line(p, x, start, x, end, self.accent, 2)
        direction = 1 if end > start else -1
        self.line(p, x, end, x - 5, end - 8 * direction, self.accent, 2)
        self.line(p, x, end, x + 5, end - 8 * direction, self.accent, 2)

    def span(self, p):
        v = self.values
        if "span" not in v:
            return False
        self.outline(p, QRectF(93, 159, 434, 20))
        for x in (93, 527):
            points = [x, HEIGHT - 179, x - 15, HEIGHT - 207, x + 15, HEIGHT - 207]
            p.add(Polygon(points, fillColor=None, strokeColor=self.ink, strokeWidth=1.6))
            self.line(p, x - 24, 215, x + 24, 215, self.ink)
        if q := v.get("q"):
            self.line(p, 93, 93, 527, 93, self.accent)
            for x in range(93, 528, 62):
                self.arrow(p, x, 93 if q > 0 else 156, 156 if q > 0 else 93)
            self.text(p, 310, 75, f"q = {display_value(q, 'kN/m')}", centered=True, color=self.accent)
        self.dimension(p, (93, 249), (527, 249), f"l = {display_value(v['span'], 'm')}", field="span")
        for key, x in (("MA", 93), ("MB", 527)):
            if key in v:
                self.text(p, x, 307, f"{key} = {display_value(v[key], 'kNm')}", centered=True)
        return True

    def span_chart(self, p, mode: str):
        points = []
        for sample in self.span_profile.get("samples", ()):
            if not isinstance(sample, (tuple, list)) or len(sample) != 4:
                return False
            point = [numeric(value) for value in sample]
            if None in point:
                return False
            points.append(point)
        if len(points) < 2 or points[-1][0] <= 0:
            return False

        x_values = [point[0] for point in points]
        span = x_values[-1]
        left, right, top, bottom = 85, 560, 46, 266
        if mode == "moment":
            series = [([point[1] for point in points], self.accent, False)]
        else:
            series = [
                ([point[2] + point[3] for point in points], self.accent, False),
                ([point[2] for point in points], self.steel, True),
                ([point[3] for point in points], self.ink, True),
            ]
        values = [value for series_values, _, _ in series for value in series_values]
        y_min, y_max, y_ticks = axis_limits(values) if any(values) else (-1, 1, [-1, 0, 1])

        def x_at(x):
            return left + x / span * (right - left)

        # The physical sign convention is positive downward, as in the calculated displacement.
        def y_at(y):
            return top + (y - y_min) / (y_max - y_min) * (bottom - top)

        for value in y_ticks:
            y = y_at(value)
            self.line(p, left, y, right, y, self.ink if value == 0 else self.grid)
            p.add(String(left - 8, HEIGHT - y - 5, display_value(value, ""), textAnchor="end",
                         fontName=self.font, fontSize=16, fillColor=self.ink))
        for index in range(5):
            distance = span * index / 4
            x = x_at(distance)
            self.line(p, x, top, x, bottom, self.grid, 1)
            self.text(p, x, 286, display_value(distance, ""), centered=True)
        self.text(p, 40, 26, "M [kNm]" if mode == "moment" else "w [mm]")
        self.text(p, 556, 307, "x [m]", centered=True)
        for values, color, dashed in reversed(series):
            curve = Path(fillColor=None, strokeColor=color, strokeWidth=2 if dashed else 2.8,
                         strokeDashArray=[6, 4] if dashed else None)
            curve.moveTo(x_at(x_values[0]), HEIGHT - y_at(values[0]))
            for x, y in zip(x_values[1:], values[1:]):
                curve.lineTo(x_at(x), HEIGHT - y_at(y))
            p.add(curve)

        if mode == "moment":
            index = max(range(len(series[0][0])), key=lambda i: abs(series[0][0][i]))
            extreme = series[0][0][index]
            p.add(Circle(x_at(x_values[index]), HEIGHT - y_at(extreme), 4, fillColor=self.accent, strokeColor=None))
            self.text(p, 315, 326, f"Največji |M|: {display_value(abs(extreme), 'kNm')}  ·  x = {display_value(x_values[index], 'm')}",
                      centered=True, color=self.accent)
        else:
            governing = self.span_profile.get("governing", ())
            if isinstance(governing, (tuple, list)) and len(governing) == 2:
                at, extreme = map(numeric, governing)
                if at is not None and extreme is not None:
                    p.add(Circle(x_at(at), HEIGHT - y_at(extreme), 4.5, fillColor=self.accent, strokeColor=None))
                    self.inspection_zones["deflection"] = QRectF(x_at(at) - 13, y_at(extreme) - 13, 26, 26)
                    limit = numeric(self.span_profile.get("limit"))
                    bound = self.translate("  ·  meja {limit}", limit=display_value(limit, "mm")) if limit is not None else ""
                    label = self.translate("w = {deflection} pri x = {location}",
                                           deflection=display_value(extreme, "mm"), location=display_value(at, "m"))
                    self.text(p, 315, 337, label + bound, centered=True, color=self.accent)
            for x, label, color, dashed in ((117, "Skupaj", self.accent, False),
                                            (239, "Obtežba", self.steel, True), (385, "Krčenje", self.ink, True)):
                self.line(p, x, 311, x + 24, 311, color, width=2, dash=dashed)
                self.text(p, x + 30, 316, label, color=color)
        return True

    def wall(self, p):
        v = self.values
        if any(key not in v for key in ("length", "t", "vs", "hs")):
            return False
        panel = QRectF(106, 68, 408, 155)
        self.outline(p, panel)
        self.inspection_zones["wall"] = panel
        count = int(v["length"] / v["vs"])
        for i in range(1, min(count, 44) + 1):
            x = 106 + i * (408 * v["vs"] / v["length"] if count <= 44 else 408 / 45)
            if x < 513:
                self.line(p, x, 73, x, 218, self.steel, 2)
        for y in range(91, 214, 26):
            self.line(p, 112, y, 508, y, self.accent, 1.6, dash=True)
        self.dimension(p, (106, 240), (514, 240), f"L = {display_value(v['length'], 'mm')}")
        self.text(p, 310, 297, f"Debelina {display_value(v['t'], 'mm')}  ·  navpično / vodoravno", centered=True)
        for key, spacing, x, color in (("vphi", "vs", 175, self.steel), ("hphi", "hs", 445, self.accent)):
            if key in v:
                self.text(p, x, 325, f"Ø{display_value(v[key], 'mm')} / {display_value(v[spacing], 'mm')}", centered=True, color=color)
        return True

    def cover(self, p):
        v = self.values
        if "chosen" not in v or "phi" not in v:
            return False
        c, phi = v["chosen"], v["phi"]
        scale = min(3, 277 / (c + phi))
        self.outline(p, QRectF(102, 72, 388, 181))
        x = 102 + (c + phi / 2) * scale
        self.dot(p, x, 157, phi * scale / 2)
        self.dimension(p, (102, 217), (102 + c * scale, 217), f"cnom = {display_value(c, 'mm')}", field="chosen")
        self.text(p, 310, 299, f"Najbližja palica  ·  Ø{display_value(phi, 'mm')}", centered=True, color=self.steel)
        return True

    def anchorage(self, p):
        v = self.values
        if "available" not in v or "phi" not in v:
            return False
        self.outline(p, QRectF(98, 99, 424, 115))
        self.line(p, 127, 151, 493, 151, self.steel, 7)
        if v.get("mode") == 3:
            self.line(p, 127, 170, 493, 170, self.steel, 7)
        self.dimension(p, (127, 231), (493, 231), f"Razpoložljivo: {display_value(v['available'], 'mm')}", field="available")
        self.text(p, 310, 298, f"Jeklena palica  ·  Ø{display_value(v['phi'], 'mm')}", centered=True, color=self.steel)
        return True

    def bearing(self, p):
        v = self.values
        if any(key not in v for key in ("a", "h", "ac0", "ac1")):
            return False
        self.outline(p, QRectF(111, 130, 398, 110))
        self.inspection_zones["bearing"] = QRectF(147, 130, 326, 96)
        self.line(p, 253, 130, 147, 226, self.accent, dash=True)
        self.line(p, 367, 130, 473, 226, self.accent, dash=True)
        if v.get("force", 0):
            self.arrow(p, 310, 70, 127)
        self.dimension(p, (253, 249), (367, 249), f"a = {display_value(v['a'], 'mm')}")
        self.text(p, 310, 305, f"Ac0 = {display_value(v['ac0'], 'mm²')}  ·  Ac1 = {display_value(v['ac1'], 'mm²')}", centered=True)
        return True

    def slenderness(self, p):
        v = self.values
        if "span" not in v or "d" not in v:
            return False
        self.outline(p, QRectF(93, 117, 385, 55))
        self.dimension(p, (93, 219), (478, 219), f"l = {display_value(v['span'], 'm')}", field="span")
        self.dimension(p, (493, 117), (493, 172), f"d = {display_value(v['d'], 'mm')}", field="d")
        self.text(p, 310, 294, f"l / d = {display_value(v['span'] * 1000 / v['d'], '')}", centered=True)
        return True


def report_element_sketches(definition, element_data: dict) -> list:
    from reportlab.platypus import KeepTogether, Paragraph, Spacer

    modes = element_views(definition.meta.id)
    if not modes:
        return []
    element = Element(
        name=element_data.get("name", "Element"),
        inputs=element_data.get("inputs") or {},
        chosen_reinf=element_data.get("chosen_reinf") or {},
        results=element_data.get("results") or {},
    )
    diagram = ElementDiagram(definition, element)
    styles = report_styles()
    blocks = []
    for mode in modes:
        drawing = diagram.drawing(mode)
        if drawing is None:
            continue
        scale = 440 / WIDTH
        drawing.scale(scale, scale)
        drawing.width *= scale
        drawing.height *= scale
        note, loads = diagram.caption(mode)
        content = [
            Paragraph(escape(f"{element.name} · {report_tr('Skica')} – {report_tr(VIEW_LABELS[mode]).lower()}"),
                      styles["Heading3"]),
            drawing,
            Spacer(1, 4),
            Paragraph(escape(note), styles["BodyText"]),
        ]
        if loads:
            content.append(Paragraph(escape(loads), styles["BodyText"]))
        blocks.append(KeepTogether(content))
    return blocks
