from __future__ import annotations

import argparse
from collections.abc import Sequence

from betoncheck.core.simple_beam import SimpleBeam


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Simple beam analysis for a uniformly loaded span.")
    parser.add_argument("--L", type=float, required=True, help="Beam span in meters.")
    parser.add_argument("--q", type=float, required=True, help="Uniform load in kN/m.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    beam = SimpleBeam(L=args.L, q=args.q)
    results = beam.calculate()

    print("=== SIMPLE BEAM RESULTS ===")
    print(f"RA [kN]: {results['RA']:.3f}")
    print(f"RB [kN]: {results['RB']:.3f}")
    print(f"Vmax [kN]: {results['Vmax']:.3f}")
    print(f"Mmax [kNm]: {results['Mmax']:.3f}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
