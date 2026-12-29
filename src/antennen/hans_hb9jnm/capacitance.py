"""Berechnet die Zahlen in antenna_build.html: Kapazitäten pro Band und Spannungsfestigkeit.

Masse hier ändern und die Seite neu bauen, die Tabellen passen sich an.
"""

from dataclasses import dataclass
from math import pi, sqrt, tan

_C_LIGHT_MS = 299792458.0
_EPS0 = 8.854e-12
_EPS_R_PE = 2.3
"""Massives Polyethylen"""

_EPS_R_FR4 = 4.8
_PCB_AREA_m2 = 0.0414
"""414 cm2, Beschriftung auf der Leiterplatte"""
_PCB_DICKE_m = 0.002

_PLATTE_DICKE_mm = 0.6
_STATOR_LICHTE_WEITE_mm = 3.2
_DURCHSCHLAG_kVp_pro_mm = 3.0


@dataclass(frozen=True)
class Band:
    name: str
    f_Hz: float
    """Resonanzfrequenz model_f0 aus der VNA-Messung"""
    coax_m: float
    coax_Z_ohm: float
    """Vermutet: schwarz RG58 50 Ohm, weiss RG59 75 Ohm"""
    pcb: bool = False


_BANDS = (
    Band("40m", 7.178e6, 0.64, 50.0),
    Band("60m", 5.350e6, 1.65, 50.0),
    Band("80m", 3.582e6, 4.5, 75.0),
    Band("160m", 1.827e6, 4.2, 50.0, pcb=True),
)


def _c_total_pF(f_Hz: float, L_H: float) -> float:
    """Resonanz: C = 1 / ((2 * pi * f)^2 * L)"""
    return 1e12 / ((2 * pi * f_Hz) ** 2 * L_H)


def _c_coax_pF(band: Band) -> float:
    """Am Ende offenes Koaxkabel: C = tan(omega * l / v) / (Z * omega)"""
    omega = 2 * pi * band.f_Hz
    v = _C_LIGHT_MS / sqrt(_EPS_R_PE)
    return 1e12 * tan(omega * band.coax_m / v) / (band.coax_Z_ohm * omega)


def template_vars(L_H: float) -> dict[str, str]:
    """Alle Werte als Text für antenna_build.html."""
    result = {"L_uH": f"{L_H * 1e6:.2f}"}

    c_air_40m = 0
    for band in _BANDS:
        c_total = round(_c_total_pF(band.f_Hz, L_H))
        c_coax = round(_c_coax_pF(band))
        if band.name == "40m":
            c_air_40m = c_total - c_coax
        # Mit Leiterplatte: Drehkondensator wie bei 40 m angenommen, Rest = Leiterplatte
        c_air = c_air_40m if band.pcb else c_total - c_coax
        result[f"f_{band.name}"] = f"{band.f_Hz / 1e6:.2f}"
        result[f"coax_m_{band.name}"] = f"{band.coax_m:g}"
        result[f"c_total_{band.name}"] = str(c_total)
        result[f"c_coax_{band.name}"] = str(c_coax)
        # Negativ heisst: Koax rechnerisch etwas zu gross, innerhalb der Genauigkeit 0
        result[f"c_air_{band.name}"] = str(c_air) if c_air > 0 else "≈ 0"
        if band.pcb:
            result[f"c_pcb_{band.name}"] = str(c_total - c_coax - c_air)

    c_pcb_pF = 1e12 * _EPS0 * _EPS_R_FR4 * _PCB_AREA_m2 / _PCB_DICKE_m
    result["eps_r_fr4"] = f"{_EPS_R_FR4:g}"
    result["c_pcb_estimated"] = f"{round(c_pcb_pF, -1):.0f}"

    luftspalt_mm = (_STATOR_LICHTE_WEITE_mm - _PLATTE_DICKE_mm) / 2
    luftspalt_total_mm = 2 * luftspalt_mm
    u_kVp = luftspalt_total_mm * _DURCHSCHLAG_kVp_pro_mm
    result["d_p"] = f"{_PLATTE_DICKE_mm:g}"
    result["d_c"] = f"{luftspalt_mm:.1f}"
    result["d_s"] = f"{_STATOR_LICHTE_WEITE_mm:g}"
    result["gap_total"] = f"{luftspalt_total_mm:.1f}"
    result["u_p"] = f"{u_kVp:.1f}"
    result["u_rms"] = f"{u_kVp / sqrt(2):.1f}"
    return result
