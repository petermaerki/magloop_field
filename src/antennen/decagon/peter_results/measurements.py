"""Measurements on the slackline: fitted values combined with the .json files.

Uses the fitted values in s1p_results: run run_build_this.py first if the
.s1p files have changed.
"""

from __future__ import annotations

import dataclasses
import functools
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from antennen.decagon.antennendaten import ANTENNENDATEN
from antennen.decagon.peter_results import radiation_resistance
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

    soil: radiation_resistance.Soil = radiation_resistance.SOIL

    @functools.cached_property
    def ground(self) -> radiation_resistance.GroundResistance:
        """Above real ground, see radiation_resistance.py"""
        return radiation_resistance.real_ground_ohm(
            self.calc.f_Hz, self.elevation_m, self.soil
        )

    @property
    def rloss_mirror_ohm(self) -> float:
        """Above 100 % reflecting ground R_E is 0: R_Loss = R_ant"""
        return self.calc.RT_Ohm - self.rr_mirror_ohm

    @property
    def rant_ohm(self) -> float:
        """R_ant = R_L + R_C: loss of the antenna alone, R_T - R_R - R_E."""
        return self.calc.RT_Ohm - self.ground.total_ohm

    @property
    def rloss_ground_ohm(self) -> float:
        """R_Loss = R_L + R_C + R_E = R_ant + R_E"""
        return self.calc.RT_Ohm - self.ground.radiated_ohm

    def _eta_free_space(self, rant_ohm: float) -> float:
        """Standard definition, as calc.eta: efficiency of the antenna in free space.

        The ground is only used to determine R_ant from the measured R_T.
        """
        rr_ohm = self.calc.RR_Ohm
        return rr_ohm / (rr_ohm + rant_ohm) * self.calc.eta_SWR_ant

    @property
    def eta_mirror(self) -> float:
        return self._eta_free_space(self.rloss_mirror_ohm)

    @property
    def eta_ground(self) -> float:
        return self._eta_free_space(self.rant_ohm)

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
    measurements.sort(key=lambda m: m.elevation_m)
    soils = {band: fit_soil(ms) for band, ms in group_by_band(measurements).items()}
    return [dataclasses.replace(m, soil=soils[m.band]) for m in measurements]


def read_compare_orientation(soil: radiation_resistance.Soil) -> list[Measurement]:
    """Return the measurements of COMPARE_ORIENTATION."""
    directory = DIRECTORY_ANTENNA / MEASUREMENTS_SUBDIR
    return [
        dataclasses.replace(
            read_measurement(directory / f"{stem}{MEASUREMENT_INFO_EXTENSION}"),
            soil=soil,
        )
        for stem in COMPARE_ORIENTATION
    ]


SOIL_FIT_MIN = radiation_resistance.Soil(sigma_s_m=1e-4, epsilon_r=2)
SOIL_FIT_MAX = radiation_resistance.Soil(sigma_s_m=1.0, epsilon_r=81)
"""Limits of the fit. epsilon_r 81: water"""


def _rant_deviation(
    measurements: list[Measurement], soil: radiation_resistance.Soil
) -> np.ndarray:
    """Deviation of R_ant from its mean value, relative to R_T."""
    rt_ohm = np.array([m.calc.RT_Ohm for m in measurements])
    rant_ohm = np.array(
        [dataclasses.replace(m, soil=soil).rant_ohm for m in measurements]
    )
    return (rant_ohm - rant_ohm.mean()) / rt_ohm


def rant_deviation_rms(measurements: list[Measurement]) -> float:
    """How much R_ant depends on the height, relative to R_T."""
    deviation = _rant_deviation(measurements, measurements[0].soil)
    return float(np.sqrt(np.mean(deviation**2)))


def fit_soil(measurements: list[Measurement]) -> radiation_resistance.Soil:
    """Fit the soil of one band: R_ant should be the same for every height.

    Three unknowns (sigma, epsilon_r, R_ant): SOIL with less than four measurements.
    """
    if len(measurements) < 4:
        return radiation_resistance.SOIL

    def to_soil(x: np.ndarray) -> radiation_resistance.Soil:
        return radiation_resistance.Soil(
            sigma_s_m=float(np.exp(x[0])), epsilon_r=float(np.exp(x[1]))
        )

    bounds = [
        np.log([soil.sigma_s_m, soil.epsilon_r])
        for soil in (SOIL_FIT_MIN, SOIL_FIT_MAX)
    ]
    # Several starting points: there are local minima
    fits = [
        least_squares(
            lambda x: 100 * _rant_deviation(measurements, to_soil(x)),
            np.log([sigma_s_m, epsilon_r]),
            bounds=bounds,
            diff_step=1e-4,
        )
        for sigma_s_m in (0.002, 0.03, 0.3)
        for epsilon_r in (6, 30)
    ]
    return to_soil(min(fits, key=lambda fit: fit.cost).x)


def group_by_band(measurements: list[Measurement]) -> dict[str, list[Measurement]]:
    """Return {band: measurements}, lowest frequency first."""
    bands = sorted({m.band for m in measurements}, key=lambda name: BANDS[name])
    return {band: [m for m in measurements if m.band == band] for band in bands}


def mean_f_hz(measurements: list[Measurement]) -> float:
    """The resonance differs only slightly between the measurements of a band."""
    return sum(m.calc.f_Hz for m in measurements) / len(measurements)


def mean_rant_ohm(measurements: list[Measurement]) -> float:
    """R_ant: the same for every height of a band.

    This is the least squares fit of R_T(h) = R_ant + R_R(h) + R_E(h).
    """
    return sum(m.rant_ohm for m in measurements) / len(measurements)
