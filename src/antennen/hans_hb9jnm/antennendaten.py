"""Structured data for the selfmade loop hans1 of HB9JNM."""

from math import asinh, exp, hypot, log, pi, sqrt

from antennen.hans_hb9jnm import capacitance
from antennenvergleich.constants import HB9JNM
from antennenvergleich.datatypes import Antenna, FloatText, IntText, VnaCalibration

_HANS_KUPFERBAND_DICKE_m = 0.001
_HANS_KUPFERBAND_BREITE_m = 0.03
_HANS_LOOP_HOEHE_m = 1.9
_HANS_LOOP_BREITE_m = 1.1
_HANS_LOOP_AREA_m2 = _HANS_LOOP_HOEHE_m * _HANS_LOOP_BREITE_m
_HANS_D_AEQUIV_m = 2 * sqrt(_HANS_LOOP_AREA_m2 / pi)
"""Kreis mit gleicher Fläche: ergibt den richtigen Strahlungswiderstand."""

_MU0 = 4e-7 * pi


def _l_rechteck_H(a_m: float, b_m: float, r_m: float) -> float:
    """Induktivität eines rechteckigen Loops a x b, Leiterradius r (Grover, HF: ohne innere Induktivität)."""
    return (
        _MU0
        / pi
        * (
            a_m * log(2 * a_m / r_m)
            + b_m * log(2 * b_m / r_m)
            + 2 * hypot(a_m, b_m)
            - a_m * asinh(a_m / b_m)
            - b_m * asinh(b_m / a_m)
            - 2 * (a_m + b_m)
        )
    )


def _d_aequiv_m(D_m: float, L_H: float) -> float:
    """Leiterdurchmesser, mit dem ein runder Loop D die Induktivität L hat.

    Umkehrung von AntennaCalculator.L_H: L = mu0 * R * (ln(8 * R / r) - 2)
    """
    R_m = D_m / 2
    return 2 * 8 * R_m * exp(-L_H / (_MU0 * R_m) - 2)


_HANS_KUPFERBAND_RADIUS_AEQUIV_m = (
    _HANS_KUPFERBAND_BREITE_m + _HANS_KUPFERBAND_DICKE_m
) / 4
"""Flaches Band: für die Induktivität gilt r = (Breite + Dicke) / 4, nicht Umfang / (2 * pi)."""

_HANS_L_H = _l_rechteck_H(
    _HANS_LOOP_HOEHE_m, _HANS_LOOP_BREITE_m, _HANS_KUPFERBAND_RADIUS_AEQUIV_m
)
"""5.31 uH. Gemessen 2026-12-28 mit 100 pF / 560 pF: 5.55 uH / 5.56 uH."""


ANTENNENDATEN = Antenna(
    # ctl_draft=True,
    dashed=False,
    selection_brand="Selfmade",
    selection_location="HB9JNM",
    selection_name="HW1",
    vna_calibration=VnaCalibration.ANTENNA_FEED_POINT,
    vna_device_str="NanoVNA-H4 Lee",
    vna_cable="Used cable: about 8 m RG58, no common-mode choke.",
    D_m=FloatText(
        _HANS_D_AEQUIV_m,
        "äquiv. Durchmesser = 2*sqrt(A/pi), rechteckiger Loop 1.9 m × 1.1 m",
    ),
    d_m=FloatText(
        _d_aequiv_m(D_m=_HANS_D_AEQUIV_m, L_H=_HANS_L_H),
        "Not a physical dimension: d is chosen so that the equivalent circular loop D has the same inductance as the real rectangular loop (1.9 m × 1.1 m, copper strip 30 mm × 1 mm).",
    ),
    n=IntText(1, ""),
    p_m=FloatText(0.0, ""),
    powerPfwd_W=FloatText(50.0, "Hans transmits with up to 50 W"),
    info_str="Homebrew rectangular loop made of copper strip with a variable air capacitor and coaxial cable as additional capacitor, 40 m to 160 m.",
    overview_pictures=("images/20261228_125752320_40m.jpg",),
    environment_html="environment.html",
    antenna_build_html="antenna_build.html",
    final_remarks_html="final_remarks.html",
    inductivity_pictures=("images/20261228_133230439.jpg",),
    info_environment_str="Indoors, mounted on the wall.",
    info_conductor_str="Bent copper strip, 30 mm x 1 mm.",
    info_capacitor_str="Variable air capacitor with a piece of coaxial cable connected in parallel, on 160 m also a copper-clad printed circuit board.",
    info_thanks_str=HB9JNM.info_thanks_str,
    template_vars_dict=capacitance.template_vars(L_H=_HANS_L_H),
    bands=[],
    bandwidth_source_str="S-Parameters",
)
