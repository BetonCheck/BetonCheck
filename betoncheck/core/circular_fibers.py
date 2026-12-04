from dataclasses import dataclass
from math import cos, exp, pi, sqrt

from .service_section import bisect


FIBER_COUNT = 100
STEEL_STRAIN_MAX = 0.045


@dataclass(frozen=True)
class FiberResult:
    middle: float
    curvature: float
    concrete_force: float
    concrete_moment: float
    steel_force: float
    steel_moment: float
    bar_stresses: tuple[float, ...]

    @property
    def normal(self) -> float:
        return self.concrete_force + self.steel_force

    @property
    def moment(self) -> float:
        return self.concrete_moment + self.steel_moment


@dataclass(frozen=True)
class CircularFibers:
    diameter: float
    bar_offset: float
    count: int
    bar_diameter: float
    fck: float
    ec: float
    es: float
    fyk: float
    peak_strain: float

    @property
    def fcm(self) -> float:
        return self.fck + 8

    @property
    def k(self) -> float:
        return 1.05 * self.ec * self.peak_strain / self.fcm

    @property
    def bar_area(self) -> float:
        return pi * self.bar_diameter**2 / 4

    def model(self) -> "FiberModel":
        radius = self.diameter / 2
        spacing = self.diameter / FIBER_COUNT
        centers = (radius - (i + 0.5) * spacing for i in range(FIBER_COUNT))
        concrete = tuple((z, spacing * 2 * sqrt(radius**2 - z**2)) for z in centers)
        bars = tuple(-(radius - self.bar_offset) * cos(2 * pi * i / self.count) for i in range(self.count))
        return FiberModel(self, concrete, bars)


@dataclass(frozen=True)
class FiberModel:
    section: CircularFibers
    concrete: tuple[tuple[float, float], ...]
    bars: tuple[float, ...]

    def concrete_stress(self, strain: float) -> float:
        # The ascending branch is extended by a plateau only for numerical bracketing.
        eta = min(1.0, max(0.0, strain / self.section.peak_strain))
        k = self.section.k
        return self.section.fcm * eta * (k - eta) / (1 + (k - 2) * eta)

    def forces(self, middle: float, curvature: float) -> FiberResult:
        nc = mc = ns = ms = 0.0
        section = self.section
        stresses = []
        for z, area in self.concrete:
            force = self.concrete_stress(middle + curvature * z) * area
            nc += force
            mc += force * z
        for z in self.bars:
            stress = max(-section.fyk, min(section.fyk, section.es * (middle + curvature * z)))
            stresses.append(stress)
            force = stress * section.bar_area
            ns += force
            ms += force * z
        return FiberResult(middle, curvature, nc, mc, ns, ms, tuple(stresses))

    def solve(self, normal: float, moment: float) -> FiberResult:
        radius = self.section.diameter / 2
        max_kappa = (self.section.peak_strain + STEEL_STRAIN_MAX) / radius

        def at_curvature(kappa: float) -> FiberResult:
            strain_bound = STEEL_STRAIN_MAX + abs(kappa) * radius
            mid = bisect(lambda e: self.forces(e, kappa).normal - normal,
                         -strain_bound, strain_bound, 0.00001)
            return self.forces(mid, kappa)

        minimum_force = -self.section.count * self.section.bar_area * self.section.fyk
        maximum_force = -minimum_force + sum(area for _, area in self.concrete) * self.section.fcm
        if not minimum_force < normal < maximum_force:
            raise ValueError("Osna sila je zunaj območja lamelnega modela.")

        zero = at_curvature(0)
        if abs(zero.moment - moment) <= 0.1:
            result = zero
        else:
            sign = 1 if zero.moment < moment else -1
            bracket = min(max_kappa, self.section.peak_strain / self.section.diameter)
            while sign * (at_curvature(sign * bracket).moment - moment) < 0:
                if bracket >= max_kappa:
                    raise ValueError("Podana kombinacija N–M je zunaj območja lamelnega modela.")
                bracket = min(max_kappa, 2 * bracket)
            kappa = bisect(lambda k: at_curvature(k).moment - moment,
                            min(0, sign * bracket), max(0, sign * bracket), 0.1)
            result = at_curvature(kappa)

        peak_compression = result.middle + abs(result.curvature) * radius
        peak_steel = max(abs(result.middle + result.curvature * z) for z in self.bars)
        if peak_compression > self.section.peak_strain or peak_steel > STEEL_STRAIN_MAX:
            raise ValueError("Ravnotežje je zunaj naraščajoče veje betona ali mejne deformacije jekla 45 ‰.")
        return result

    def interaction(self, concrete_limit: float, steel_limit: float) -> tuple[float, list[list[float]]]:
        if not 0 < concrete_limit < self.section.fcm or not 0 < steel_limit <= self.section.fyk:
            raise ValueError("Mejne napetosti morajo ležati na veljavni veji materialnega modela.")
        ec_limit = bisect(lambda e: self.concrete_stress(e) - concrete_limit,
                          0, self.section.peak_strain, 1e-9)
        et = steel_limit / self.section.es
        radius = self.section.diameter / 2

        def branch(sign: int) -> list[list[float]]:
            far_bar = min(sign * z for z in self.bars)
            strain_pairs = [(-et, -et)]
            strain_pairs.extend((ec_limit * i / 4, -et) for i in range(5))
            strain_pairs.extend((ec_limit, -et * i / 7) for i in range(6, -1, -1))
            strain_pairs.extend([(ec_limit, ec_limit / 2), (ec_limit, ec_limit)])
            points = []
            for edge, far_strain in strain_pairs:
                gradient = (edge - far_strain) / (radius - far_bar)
                totals = self.forces(edge - gradient * radius, sign * gradient)
                points.append([totals.moment / 1e6, totals.normal / 1e3])
            return points

        positive, negative = branch(1), branch(-1)
        return ec_limit, positive + list(reversed(negative))[1:]


def strength_at_age(fck: float, fct: float, age: float, cement: float) -> tuple[float, float]:
    beta_cc = exp(cement * (1 - sqrt(28 / age)))
    return (fck if age >= 28 else (fck + 8) * beta_cc - 8,
            fct * beta_cc ** (1 if age < 28 else 2 / 3))

