"""Proposals for further measurements: heights and bands. Last chapter of results.html."""

from __future__ import annotations

import dataclasses

from antennen.decagon.peter_results import radiation_resistance
from antennenvergleich.constants import BANDS

ELEVATIONS_M = (1.0, 2.1, 3.0, 4.4, 5.75)
"""The same heights for every band.

2.1 m is the lowest height on the mast, 1 m needs a separate support.
Lower than 1 m: not covered by the calculation.
"""

PRIORITIES = {"40m": 1, "20m": 1, "10m": 1, "30m": 2, "15m": 2}
"""Band: priority, 1 is the most important. All heights are measured in every band."""


@dataclasses.dataclass(frozen=True)
class ProposalRow:
    band: str
    f_mhz: str
    priority: int
    ground_mohm: list[str]
    """R_R + R_E above real ground, for ELEVATIONS_M"""


def loop_bottom_m(elevation_m: float) -> float:
    """Height of the lowest point of the loop, easier to measure than the center."""
    return (
        elevation_m
        - (radiation_resistance.D_M + radiation_resistance.CONDUCTOR_D_M) / 2
    )


def build_proposals() -> list[ProposalRow]:
    return [
        ProposalRow(
            band=band,
            f_mhz=f"{BANDS[band] / 1e6:.2f}",
            priority=priority,
            ground_mohm=[
                f"{radiation_resistance.real_ground_ohm(BANDS[band], h_m).total_ohm * 1e3:.3g}"
                for h_m in ELEVATIONS_M
            ],
        )
        for band, priority in PRIORITIES.items()
    ]
