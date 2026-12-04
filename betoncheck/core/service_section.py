from dataclasses import dataclass, replace
from math import asin, cos, pi, sqrt


@dataclass(frozen=True)
class Section:
    height: float
    width: float
    bars: tuple[tuple[float, float], ...]
    circular: bool = False

    def integrals(self, depth: float) -> tuple[float, float, float]:
        """Integral of 1, y and y² over concrete above depth y, in mm units."""
        depth = max(0.0, min(self.height, depth))
        if not self.circular:
            return self.width * depth, self.width * depth**2 / 2, self.width * depth**3 / 3

        radius = self.height / 2
        t = depth - radius
        chord_half = sqrt(max(0.0, radius**2 - t**2))
        angle = asin(t / radius) + pi / 2
        area = t * chord_half + radius**2 * angle
        q_center = -2 * chord_half**3 / 3
        i_center = (t * (2 * t**2 - radius**2) * chord_half + radius**4 * angle) / 4
        return area, q_center + radius * area, i_center + 2 * radius * q_center + radius**2 * area

    def reversed(self) -> "Section":
        return Section(self.height, self.width, tuple((self.height - y, a) for y, a in self.bars), self.circular)


@dataclass(frozen=True)
class StressState:
    strain_mid: float
    curvature: float
    stresses_steel: tuple[float, ...]
    stress_top: float
    stress_bottom: float
    depth: float
    normal: float
    moment: float
    reversed_axes: bool = False

    @property
    def compression(self) -> float:
        return max(0.0, self.stress_top, self.stress_bottom)

    @property
    def steel_tension(self) -> float:
        return max(0.0, -min(self.stresses_steel))


def bisect(function, low: float, high: float, tolerance: float) -> float:
    for _ in range(64):
        mid = (low + high) / 2
        residual = function(mid)
        if abs(residual) <= tolerance:
            return mid
        if residual > 0:
            high = mid
        else:
            low = mid
    return (low + high) / 2


def state(section: Section, ec: float, es: float, mid: float, curvature: float, cracked: bool) -> StressState:
    half = section.height / 2
    top = mid + curvature * half
    bottom = mid - curvature * half
    if curvature:
        depth = min(section.height, max(0.0, top / curvature))
    else:
        depth = section.height if mid >= 0 else 0.0
    area, first, second = section.integrals(depth if cracked else section.height)
    normal = ec * (top * area - curvature * first)
    moment = ec * (top * (half * area - first) + curvature * (second - half * first))
    stresses = []
    for y, area_bar in section.bars:
        strain = top - curvature * y
        steel_stress = es * strain
        concrete_strain = max(0.0, strain) if cracked else strain
        net_force = area_bar * (steel_stress - ec * concrete_strain)
        normal += net_force
        moment += net_force * (half - y)
        stresses.append(steel_stress)
    return StressState(
        mid, curvature, tuple(stresses),
        ec * (max(0.0, top) if cracked else top),
        ec * (max(0.0, bottom) if cracked else bottom),
        depth, normal, moment,
    )


def solve_stress(section: Section, ec: float, es: float, normal: float, moment: float, cracked: bool) -> StressState:
    """N in N (compression positive), M in Nmm (top compressed for positive M)."""
    reversed_axes = moment < 0
    if reversed_axes:
        section = section.reversed()

    def at_curvature(curvature: float) -> StressState:
        def residual(mid: float) -> float:
            return state(section, ec, es, mid, curvature, cracked).normal - normal

        # A symmetric strain bracket encloses pure tension/compression at either end.
        extent = curvature * section.height + abs(normal) / (es * sum(a for _, a in section.bars)) + 0.01
        mid = bisect(residual, -extent, extent, 1e-4)
        return state(section, ec, es, mid, curvature, cracked)

    zero = at_curvature(0.0)
    target = abs(moment)
    if abs(zero.moment - target) < 0.01:
        return replace(zero, reversed_axes=reversed_axes)
    # Unequal layers under axial load can require a small negative curvature.
    # Mirror the geometry and target to retain the same force convention.
    if zero.moment > target:
        section = section.reversed()
        target = -target
        reversed_axes = not reversed_axes
    upper = 0.02 / section.height
    while at_curvature(upper).moment < target:
        upper *= 2
        if upper * section.height > 64:
            raise ValueError("Ravnotežja prereza za podane sile ni mogoče določiti.")
    curvature = bisect(lambda k: at_curvature(k).moment - target, 0.0, upper, 0.01)
    return replace(at_curvature(curvature), reversed_axes=reversed_axes)


def rectangular_inertia(section: Section, alpha: float, cracked: bool) -> tuple[float, float, float]:
    """Neutral axis, transformed second moment and static moment of reinforcement."""
    h, b = section.height, section.width
    if not cracked:
        factors = [(y, (alpha - 1) * a) for y, a in section.bars]
        x = (b * h**2 / 2 + sum(y * a for y, a in factors)) / (b * h + sum(a for _, a in factors))
        concrete_i = b * h**3 / 12 + b * h * (h / 2 - x)**2
    else:
        # Force balance in pure bending. Compression bars displace concrete.
        x = bisect(
            lambda z: b * z**2 / 2 + sum((alpha - (y < z)) * a * (z - y) for y, a in section.bars),
            0, h, 0.01,
        )
        factors = [(y, (alpha - (y < x)) * a) for y, a in section.bars]
        concrete_i = b * x**3 / 3
    return x, concrete_i + sum(a * (y - x)**2 for y, a in factors), sum(a * (y - x) for y, a in section.bars)


def round_section(diameter: float, axis_radius: float, count: int, bar_area: float) -> Section:
    radius = diameter / 2
    bars = tuple((radius - axis_radius * cos(2 * pi * index / count), bar_area) for index in range(count))
    return Section(diameter, diameter, bars, True)



def stress_limited_moment(section: Section, ec: float, es: float, normal: float,
                          concrete_limit: float, steel_limit: float) -> float | None:
    """Positive moment on the cracked, elastic interaction boundary at a fixed N."""
    half = section.height / 2
    furthest_bar = max(y for y, _ in section.bars)
    c_limit, t_limit = concrete_limit / ec, steel_limit / es
    curvature_limit = (c_limit + t_limit) / furthest_bar

    def minimum_normal(kappa: float) -> float:
        mid = kappa * (furthest_bar - half) - t_limit
        return state(section, ec, es, mid, kappa, True).normal

    def maximum_normal(kappa: float) -> float:
        mid = c_limit - kappa * half
        return state(section, ec, es, mid, kappa, True).normal

    if not minimum_normal(0) <= normal <= maximum_normal(0):
        return None
    if normal <= minimum_normal(curvature_limit):
        kappa = bisect(lambda k: minimum_normal(k) - normal, 0, curvature_limit, 1e-4)
        mid = kappa * (furthest_bar - half) - t_limit
    else:
        kappa = bisect(lambda k: normal - maximum_normal(k), 0, curvature_limit, 1e-4)
        mid = c_limit - kappa * half
    return state(section, ec, es, mid, kappa, True).moment
