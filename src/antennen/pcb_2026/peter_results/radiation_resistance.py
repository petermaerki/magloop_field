"""Radiation resistance R_R of the loop: free space and 100 % reflecting ground.

The ground is flat and perfectly conducting: it is replaced by the mirror image
of the loop. The loop plane is vertical, the loop itself is lossless.

- small loop: closed formula (magnetic dipole and its mirror image)
- real loop: method of moments (thin round wire, lumped capacitor, fed opposite
  the capacitor). R_R refers to the current maximum, opposite the capacitor.

The geometry is taken from antennendaten.py.
elevation_m is the height of the loop center above ground.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.optimize import brentq

from antennen.pcb_2026.antennendaten import ANTENNENDATEN
from antennenvergleich.constants import C_LIGHT_MS

CAPACITOR_ON_TOP = True
"""Position of the capacitor, the feed is on the opposite side"""

N_SEGMENTS = 40
"""Segments of the loop, even number.

R_R hardly depends on it (20 to 50: < 0.5 %). With too many segments the loop can
not be tuned anymore: the gaps at feed and capacitor add too much capacitance.
"""

D_M = ANTENNENDATEN.D_m.value
CONDUCTOR_D_M = ANTENNENDATEN.d_m.value
ELEVATION_MIN_M = (D_M + CONDUCTOR_D_M) / 2 + 0.02
"""Lowest point of the curves in the diagrams: loop 2 cm above ground"""

MU0 = 4e-7 * math.pi
EPS0 = 1 / (MU0 * C_LIGHT_MS**2)


def rr_factor_small_loop(elevation_m: float, f_hz: float) -> float:
    """R_R / R_R in free space, for a very small vertical loop."""
    x = 4 * math.pi * elevation_m * f_hz / C_LIGHT_MS
    return 1 + 1.5 * (math.sin(x) / x + math.cos(x) / x**2 - math.sin(x) / x**3)


def _impedance_matrix(
    f_hz: float, elevation_m: float | None, capacitor_on_top: bool, n_segments: int
) -> np.ndarray:
    """Impedance matrix of the loop. elevation_m None: free space.

    Segment 0 is the feed, segment n_segments / 2 the capacitor.
    """
    a, r = D_M / 2, CONDUCTOR_D_M / 2
    w = 2 * np.pi * f_hz
    k = w / C_LIGHT_MS
    dphi = 2 * np.pi / n_segments
    phi = np.arange(n_segments) * dphi + (-np.pi / 2 if capacitor_on_top else np.pi / 2)
    gx, gw = np.polynomial.legendre.leggauss(12)

    def psi(pm: np.ndarray, pn: np.ndarray, image: bool) -> np.ndarray:
        """Green's function, averaged over one segment."""
        q = pn[None, :, None] + gx * dphi / 2
        dy = a * np.cos(pm)[:, None, None] - a * np.cos(q)
        z_source = a * np.sin(q)
        if image:
            assert elevation_m is not None
            z_source = -z_source - 2 * elevation_m
        dz = a * np.sin(pm)[:, None, None] - z_source
        distance = np.sqrt(dy**2 + dz**2 + r**2)
        return (np.exp(-1j * k * distance) / (4 * np.pi * distance) * gw / 2).sum(-1)

    def block(image: bool) -> np.ndarray:
        t = np.array([-np.sin(phi), np.cos(phi)])
        # Mirror image: horizontal current and charge change sign,
        # vertical current does not.
        t_source = t * np.array([[-1], [1]]) if image else t
        sign = -1 if image else 1
        p, m = phi + dphi / 2, phi - dphi / 2
        inductive = (
            1j * w * MU0 * (a * dphi) ** 2 * (t.T @ t_source) * psi(phi, phi, image)
        )
        capacitive = (
            sign
            / (1j * w * EPS0)
            * (
                psi(p, p, image)
                - psi(m, p, image)
                - psi(p, m, image)
                + psi(m, m, image)
            )
        )
        return inductive + capacitive

    z = block(image=False)
    return z if elevation_m is None else z + block(image=True)


def rr_ohm(
    f_hz: float,
    elevation_m: float | None = None,
    capacitor_on_top: bool = CAPACITOR_ON_TOP,
    n_segments: int = N_SEGMENTS,
) -> float:
    """R_R in Ohm of the real loop, tuned to resonance at f_hz.

    elevation_m: height of the loop center above ground, None: free space.
    """
    if elevation_m is not None and elevation_m <= (D_M + CONDUCTOR_D_M) / 2:
        raise ValueError(f"elevation_m={elevation_m}: the loop touches the ground")

    # Reduce to two ports: feed and capacitor
    y = np.linalg.inv(
        _impedance_matrix(f_hz, elevation_m, capacitor_on_top, n_segments)
    )
    ports = [0, n_segments // 2]
    z = np.linalg.inv(y[np.ix_(ports, ports)])

    def z_in(c_f: float) -> complex:
        z_capacitor = 1 / (2j * np.pi * f_hz * c_f)
        return z[0, 0] - z[0, 1] * z[1, 0] / (z[1, 1] + z_capacitor)

    l_h = MU0 * D_M / 2 * (math.log(8 * D_M / CONDUCTOR_D_M) - 2)
    c_start_f = 1 / ((2 * np.pi * f_hz) ** 2 * l_h)
    c_min_f, c_max_f = 0.02 * c_start_f, 3 * c_start_f
    if z_in(c_min_f).imag * z_in(c_max_f).imag > 0:
        raise ValueError(f"{f_hz / 1e6:.3f} MHz: no resonance, reduce n_segments")
    c_res_f = brentq(lambda c_f: z_in(c_f).imag, c_min_f, c_max_f, xtol=1e-18)
    z_res = z_in(c_res_f)
    if abs(z_res.imag) > 1e-3 * z_res.real:
        raise ValueError(f"{f_hz / 1e6:.3f} MHz: sign change is not a resonance")
    return float(z_res.real)
