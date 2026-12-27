"""Radiation resistance R_R of the loop: free space, 100 % reflecting and real ground.

The loop plane is vertical, the loop itself is lossless.

100 % reflecting ground: flat and perfectly conducting, it is replaced by the
mirror image of the loop.

- small loop: closed formula (magnetic dipole and its mirror image)
- real loop: method of moments (thin round wire, lumped capacitor, fed opposite
  the capacitor). R_R refers to the current maximum, opposite the capacitor.

Real ground (real_ground_ohm): flat and homogeneous, with conductivity and
permittivity (SOIL). The field of the loop is split into plane waves, including the
near field (evanescent waves). Every wave is reflected with its Fresnel coefficient.
The current distribution is the one of the loop in free space.

The geometry is taken from antennendaten.py.
elevation_m is the height of the loop center above ground.
"""

from __future__ import annotations

import dataclasses
import functools
import math

import numpy as np
from scipy.optimize import brentq

from antennen.decagon.antennendaten import ANTENNENDATEN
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

GROUND_ELEVATION_MIN_M = 1.0
"""real_ground_ohm: the numerical integration is made for this height and above"""

MU0 = 4e-7 * math.pi
EPS0 = 1 / (MU0 * C_LIGHT_MS**2)


@dataclasses.dataclass(frozen=True)
class Soil:
    sigma_s_m: float
    """Conductivity in S/m"""
    epsilon_r: float
    """Relative permittivity"""

    def epsilon_complex(self, f_hz: float) -> complex:
        """Time convention exp(-iwt): positive imaginary part."""
        return self.epsilon_r + 1j * self.sigma_s_m / (2 * math.pi * f_hz * EPS0)

    @property
    def label(self) -> str:
        return f"σ = {self.sigma_s_m * 1e3:.2g} mS/m, εr = {self.epsilon_r:.2g}"


SOIL = Soil(sigma_s_m=0.03, epsilon_r=20)
"""Moist ground, as on the day of the measurements (2026-12-24).

The values are an assumption, the soil has not been measured. Used as long as
there are not enough measurements to fit the soil of a band (measurements.fit_soil).
Usual values: dry 0.001 / 4, average 0.005 / 13, moist 0.03 / 20
"""


@dataclasses.dataclass(frozen=True)
class GroundResistance:
    """Model: R_T = R_ant + R_E (environment) + R_R (radiation).

    R_ant = R_L + R_C, R_Loss = R_ant + R_E

    High above ground R_R is the value in free space and R_E is 0.
    Above 100 % reflecting ground R_E is 0 at any height.
    """

    radiated_ohm: float
    """R_R: radiated as waves, including the effect of the reflected wave.

    A part of the wave which goes down is absorbed by the ground later on. This is
    propagation: the loop has radiated it.
    """
    environment_ohm: float
    """R_E: taken out of the near field by the ground"""

    @property
    def total_ohm(self) -> float:
        return self.radiated_ohm + self.environment_ohm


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
    return _solve(f_hz, elevation_m, capacitor_on_top, n_segments)[0]


def _solve(
    f_hz: float, elevation_m: float | None, capacitor_on_top: bool, n_segments: int
) -> tuple[float, np.ndarray]:
    """R_R in Ohm and the current in every segment, for 1 A in the feed."""
    if elevation_m is not None and elevation_m <= (D_M + CONDUCTOR_D_M) / 2:
        raise ValueError(f"elevation_m={elevation_m}: the loop touches the ground")

    # Reduce to two ports: feed and capacitor
    z_matrix = _impedance_matrix(f_hz, elevation_m, capacitor_on_top, n_segments)
    y = np.linalg.inv(z_matrix)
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

    z_matrix[ports[1], ports[1]] += 1 / (2j * np.pi * f_hz * c_res_f)
    voltage = np.zeros(n_segments)
    voltage[0] = 1
    current = np.linalg.solve(z_matrix, voltage)
    return float(z_res.real), current / current[0]


def _fresnel(
    s: np.ndarray, cz: np.ndarray, epsilon: complex
) -> tuple[np.ndarray, np.ndarray]:
    """Reflection coefficients (TE, TM) of the ground.

    s, cz: horizontal and vertical wave number, relative to free space.
    100 % reflecting ground: TE = -1, TM = 1
    """
    cz_ground = np.sqrt(epsilon - s**2 + 0j)  # imaginary part > 0: decays downwards
    return (
        (cz - cz_ground) / (cz + cz_ground),
        (epsilon * cz - cz_ground) / (epsilon * cz + cz_ground),
    )


def _panels(edges: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Gauss-Legendre points and weights, n points between two edges."""
    x, w = np.polynomial.legendre.leggauss(n)
    half = np.diff(edges)[:, None] / 2
    return (edges[:-1, None] + half * (1 + x)).ravel(), (half * w).ravel()


@dataclasses.dataclass(frozen=True)
class _GroundWaves:
    """The plane waves of the loop at one height, does not depend on the soil.

    Resistance caused by the ground: real part of sum(te * weight_te + tm * weight_tm)
    """

    rr_free_ohm: float
    s: np.ndarray
    cz: np.ndarray
    weight_te: np.ndarray
    weight_tm: np.ndarray
    n_waves: int
    """The first n_waves propagate, the others are evanescent (near field)"""


@functools.lru_cache(maxsize=4096)
def _ground_waves(
    f_hz: float,
    elevation_m: float,
    capacitor_on_top: bool,
    n_segments: int,
    d_loop_m: float,
) -> _GroundWaves:
    rr_free_ohm, current = _solve(f_hz, None, capacitor_on_top, n_segments)
    current = current.conj()  # from exp(jwt) to exp(-iwt)
    a = d_loop_m / 2
    k = 2 * np.pi * f_hz / C_LIGHT_MS
    dphi = 2 * np.pi / n_segments
    phi = np.arange(n_segments) * dphi + (-np.pi / 2 if capacitor_on_top else np.pi / 2)
    y, z = a * np.cos(phi), elevation_m + a * np.sin(phi)
    jy, jz = -np.sin(phi) * current * a * dphi, np.cos(phi) * current * a * dphi

    n_azimuth = 48
    azimuth = np.arange(n_azimuth) * 2 * np.pi / n_azimuth
    sin_a, cos_a = np.sin(azimuth)[None, :], np.cos(azimuth)[None, :]

    # Waves which propagate: angle theta to the vertical
    n_theta_panels = 4 + math.ceil(k * elevation_m / np.pi)
    theta, w_theta = _panels(np.linspace(0, np.pi / 2, n_theta_panels + 1), 12)
    # Near field: evanescent waves, cz = i u
    u_max = 20 / (2 * k * (elevation_m - a))
    u, w_u = _panels(np.concatenate([[0], np.geomspace(1e-3, 1, 16) * u_max]), 12)

    s = np.concatenate([np.sin(theta), np.sqrt(1 + u**2)])
    cz = np.concatenate([np.cos(theta) + 0j, 1j * u])
    weight = np.concatenate([w_theta * np.sin(theta) + 0j, -1j * w_u])
    weight *= k * 2 * np.pi * f_hz * MU0 / (8 * np.pi**2) * 2 * np.pi / n_azimuth

    def spectrum(sign_y: int) -> tuple[np.ndarray, np.ndarray]:
        """Sum of J * exp(i k (sign_y s sin(azimuth) y + cz z)), for y and z."""
        phase = np.exp(
            1j
            * k
            * (sign_y * (s[:, None] * sin_a)[:, :, None] * y + cz[:, None, None] * z)
        )
        return phase @ jy, phase @ jz

    down_y, down_z = spectrum(-1)
    back_y, back_z = spectrum(1)
    s_, cz_ = s[:, None], cz[:, None]
    te = cos_a**2 * down_y * back_y
    tm = (s_ * down_z + cz_ * sin_a * down_y) * (s_ * back_z - cz_ * sin_a * back_y)
    return _GroundWaves(
        rr_free_ohm=rr_free_ohm,
        s=s,
        cz=cz,
        weight_te=weight * te.sum(axis=1),
        weight_tm=weight * tm.sum(axis=1),
        n_waves=len(theta),
    )


def real_ground_ohm(
    f_hz: float,
    elevation_m: float,
    soil: Soil = SOIL,
    capacitor_on_top: bool = CAPACITOR_ON_TOP,
    n_segments: int = N_SEGMENTS,
) -> GroundResistance:
    """R_R (waves) and R_E (near field) above real ground.

    elevation_m: height of the loop center above ground.
    """
    if elevation_m < GROUND_ELEVATION_MIN_M:
        raise ValueError(f"{elevation_m=}: must be >= {GROUND_ELEVATION_MIN_M}")

    waves = _ground_waves(f_hz, elevation_m, capacitor_on_top, n_segments, D_M)
    te, tm = _fresnel(waves.s, waves.cz, soil.epsilon_complex(f_hz))
    reflected_ohm = (te * waves.weight_te + tm * waves.weight_tm).real
    return GroundResistance(
        radiated_ohm=float(waves.rr_free_ohm + reflected_ohm[: waves.n_waves].sum()),
        environment_ohm=float(reflected_ohm[waves.n_waves :].sum()),
    )
