from math import ceil, floor, log10

from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from betoncheck.design import COLORS
from betoncheck.localization import report_tr
from betoncheck.reporting.report_theme import ACCENT, INK, LIGHT_RULE, MUTED
from betoncheck.tasks.concrete_checks import report_font_name


def axis_limits(values: list[float]) -> tuple[float, float, list[float]]:
    low = min(0, min(values))
    high = max(0, max(values))
    span = high - low or 1
    rough = span / 5
    scale = 10 ** floor(log10(rough))
    interval = next(candidate * scale for candidate in (1, 2, 2.5, 5, 10) if candidate * scale >= rough)
    start = floor((low - 0.02 * span) / interval)
    end = ceil((high + 0.02 * span) / interval)
    return start * interval, end * interval, [i * interval for i in range(start, end + 1)]


def interaction_drawing(interaction: dict, *, compact: bool = False, translate=report_tr, print_style=False) -> Drawing:
    points = interaction["curve"]
    demand_m, demand_n = interaction["load"]
    m_min, m_max, m_ticks = axis_limits([point[0] for point in points] + [demand_m])
    n_min, n_max, n_ticks = axis_limits([point[1] for point in points] + [demand_n])
    left, right, bottom, top = 72, 420, 42, 210 if compact else 242
    legend_y = top + 21
    grid, axes, ink, curve, demand = (colors.HexColor(COLORS[key])
                                      for key in ("edge", "muted", "text", "accent", "error"))
    font = "Helvetica"
    curve_fill = colors.HexColor(COLORS["hover"])
    if print_style:
        grid, axes, ink, curve, demand = LIGHT_RULE, MUTED, INK, ACCENT, INK
        font = report_font_name()
        curve_fill = None
    tick_size = 9 if print_style else 8

    def x(moment):
        return left + (moment - m_min) / (m_max - m_min) * (right - left)

    def y(normal):
        return bottom + (normal - n_min) / (n_max - n_min) * (top - bottom)

    height = top + 38
    drawing = Drawing(440, height)
    drawing.add(Rect(0, 0, 440, height, fillColor=colors.white, strokeColor=None))
    for tick in m_ticks:
        xpos = x(tick)
        drawing.add(Line(xpos, bottom, xpos, top, strokeColor=axes if tick == 0 else grid))
        drawing.add(String(xpos, bottom - 14, f"{tick:g}", textAnchor="middle", fontName=font, fontSize=tick_size, fillColor=ink))
    for tick in n_ticks:
        ypos = y(tick)
        drawing.add(Line(left, ypos, right, ypos, strokeColor=axes if tick == 0 else grid))
        drawing.add(String(left - 7, ypos - 3, f"{tick:g}", textAnchor="end", fontName=font, fontSize=tick_size, fillColor=ink))
    drawing.add(Rect(left, bottom, right - left, top - bottom, fillColor=None, strokeColor=grid))
    drawing.add(Polygon([coordinate for moment, normal in points for coordinate in (x(moment), y(normal))],
                        fillColor=curve_fill, strokeColor=curve, strokeWidth=1.5 if print_style else 2))
    drawing.add(Line(x(0), bottom, x(0), top, strokeColor=axes, strokeWidth=0.55))
    drawing.add(Line(left, y(0), right, y(0), strokeColor=axes, strokeWidth=0.55))
    drawing.add(Circle(x(demand_m), y(demand_n), 4, fillColor=demand, strokeColor=colors.white, strokeWidth=1))
    drawing.add(String((left + right) / 2, 11, "M [kNm]", textAnchor="middle", fontName=font, fontSize=10, fillColor=ink))
    drawing.add(String(left - 41, top + 8, "N [kN]", fontName=font, fontSize=10, fillColor=ink))
    drawing.add(Line(left + 15, legend_y, left + 36, legend_y, strokeColor=curve, strokeWidth=2))
    drawing.add(String(left + 40, legend_y - 3, translate(interaction.get("legend", "Meji napetosti v MSU")),
                       fontName=font, fontSize=9, fillColor=ink))
    drawing.add(Circle(left + 192, legend_y, 3.5, fillColor=demand, strokeColor=None))
    drawing.add(String(left + 201, legend_y - 3, translate("Vnesena kombinacija"), fontName=font, fontSize=9, fillColor=ink))
    return drawing

