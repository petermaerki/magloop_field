"""Measurements on the slackline: fitted values combined with the .json files.

Uses the fitted values in s1p_results: run run_build_this.py first if the
.s1p files have changed.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import numpy as np

from antennen.pcb_2026.antennendaten import ANTENNENDATEN
from antennen.pcb_2026.peter_results import radiation_resistance
from antennenvergleich.antenna_calculations import make_calc
from antennenvergleich.constants import BANDS
from antennenvergleich.constants_s1p import (
    DIRECTORY_S1P_RESULTS,
    MEASUREMENTS_SUBDIR,
    MEASUREMENT_INFO_EXTENSION,
    VALUES_SUFFIX,
)
from antennenvergleich.datatypes import BandData
from antennenvergleich.datatypes_s1p import S1pValues
from magloop_field.calculations import AntennaCalculator

DIRECTORY_ANTENNA = Path(__file__).parent.parent

SELECTION = {"location": "slackline", "orientation": "par_haus"}
"""Measurements for the sections per band"""

COMPARE_ORIENTATION = (
    "20261224_1035_decagon_slackline_par_haus_ub_5m746_H51_14MHz",
    "20261224_1102_decagon_slackline_senkr_haus_ub_5m746_H51_14MHz",
)
"""Measurements for the separate table, placed after the section of their band"""


@dataclasses.dataclass(frozen=True)
class Measurement:
    stem: str
    info: dict[str, object]
    band_data: BandData
    calc: AntennaCalculator
    rr_mirror_ohm: float
    """R_R above 100 % reflecting ground, see radiation_resistance.py"""

    @property
    def rloss_mirror_ohm(self) -> float:
        return self.calc.RT_Ohm - self.rr_mirror_ohm

    @property
    def eta_mirror(self) -> float:
        """Like calc.eta, but with rr_mirror_ohm."""
        return self.rr_mirror_ohm / self.calc.RT_Ohm * self.calc.eta_SWR_ant

    @property
    def elevation_m(self) -> float:
        return float(self.info["elevation_m"])  # type: ignore[arg-type]

    @property
    def band(self) -> str:
        return min(BANDS, key=lambda name: abs(BANDS[name] - self.calc.f_Hz))


def read_measurement(info_path: Path) -> Measurement:
    values_path = (
        DIRECTORY_ANTENNA
        / DIRECTORY_S1P_RESULTS
        / f"{info_path.stem}{VALUES_SUFFIX}.py"
    )
    assert values_path.is_file(), (
        f"{values_path} fehlt: zuerst run_build_this.py starten"
    )
    band_data = S1pValues.read_values_file(values_path).band_data
    info = json.loads(info_path.read_text(encoding="utf-8"))
    calc = make_calc(ANTENNENDATEN, band_data)
    return Measurement(
        stem=info_path.stem,
        info=info,
        band_data=band_data,
        calc=calc,
        rr_mirror_ohm=radiation_resistance.rr_ohm(
            calc.f_Hz, float(info["elevation_m"])
        ),
    )


def read_selection() -> list[Measurement]:
    """Return the measurements matching SELECTION, sorted by elevation."""
    measurements = []
    for info_path in sorted(
        (DIRECTORY_ANTENNA / MEASUREMENTS_SUBDIR).glob(f"*{MEASUREMENT_INFO_EXTENSION}")
    ):
        info = json.loads(info_path.read_text(encoding="utf-8"))
        if all(info.get(key) == value for key, value in SELECTION.items()):
            measurements.append(read_measurement(info_path))
    return sorted(measurements, key=lambda m: m.elevation_m)


def read_compare_orientation() -> list[Measurement]:
    """Return the measurements of COMPARE_ORIENTATION."""
    directory = DIRECTORY_ANTENNA / MEASUREMENTS_SUBDIR
    return [
        read_measurement(directory / f"{stem}{MEASUREMENT_INFO_EXTENSION}")
        for stem in COMPARE_ORIENTATION
    ]


def group_by_band(measurements: list[Measurement]) -> dict[str, list[Measurement]]:
    """Return {band: measurements}, lowest frequency first."""
    bands = sorted({m.band for m in measurements}, key=lambda name: BANDS[name])
    return {band: [m for m in measurements if m.band == band] for band in bands}


def mean_f_hz(measurements: list[Measurement]) -> float:
    """The resonance differs only slightly between the measurements of a band."""
    return sum(m.calc.f_Hz for m in measurements) / len(measurements)


def fit_rloss(measurements: list[Measurement]) -> tuple[float, float]:
    """Fit R_Loss(h) = R_antenna + k / h^3 and return (R_antenna, k).

    R_antenna is the extrapolation to infinite height: the loss of the antenna
    alone, without ground. The exponent 3 is empirical: it fits best for 40m and 20m.
    """
    h_m = np.array([m.elevation_m for m in measurements])
    rloss_ohm = np.array([m.rloss_mirror_ohm for m in measurements])
    k, r_antenna_ohm = np.polyfit(h_m**-3, rloss_ohm, 1)
    return float(r_antenna_ohm), float(k)
