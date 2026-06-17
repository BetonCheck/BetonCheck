from __future__ import annotations


class SimpleBeam:
    """Simply supported beam with a uniform distributed load."""

    def __init__(self, L: float, q: float):
        self.L = float(L)
        self.q = float(q)
        self._validate()

    def _validate(self) -> None:
        if self.L <= 0:
            raise ValueError("Span L must be greater than zero.")

    def calculate(self) -> dict[str, float]:
        ra = self.q * self.L / 2.0
        rb = self.q * self.L / 2.0
        vmax = ra
        mmax = self.q * self.L**2 / 8.0

        return {
            "RA": ra,
            "RB": rb,
            "Vmax": vmax,
            "Mmax": mmax,
        }

    def shear_at(self, x: float) -> float:
        """Return shear force V(x) in kN at position x in meters."""
        x = self._validate_position(x)
        return self.q * self.L / 2.0 - self.q * x

    def moment_at(self, x: float) -> float:
        """Return bending moment M(x) in kNm at position x in meters."""
        x = self._validate_position(x)
        return (self.q * self.L / 2.0) * x - self.q * x**2 / 2.0

    def values_at(self, x: float) -> dict[str, float]:
        return {
            "x": float(x),
            "V": self.shear_at(x),
            "M": self.moment_at(x),
        }

    def _validate_position(self, x: float) -> float:
        position = float(x)
        if position < 0 or position > self.L:
            raise ValueError("Position x must be within the beam span: 0 <= x <= L.")
        return position
