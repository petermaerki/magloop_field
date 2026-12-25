#!/usr/bin/env python3
"""Generate charts for every antenna folder with s1p_measurements/."""

from __future__ import annotations

import concurrent.futures
import contextlib
import dataclasses
import io
import itertools
import math
import os
import shutil
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import least_squares

from antennenvergleich.bandwith_from_3_impedances import print_resonator_fits
from antennenvergleich.constants import DIRECTORY_SRC
from antennenvergleich.constants_s1p import (
    C_100P_F,
    C_560P_F,
    DELAY_SUFFIX,
    DIRECTORY_S1P_RESULTS,
    MEASUREMENTS_SUBDIR,
    S1P_EXTENSION,
    SMITH_SUFFIX,
    SVG_EXTENSION,
    SWR_SUFFIX,
    VALUES_SUFFIX,
)
from antennenvergleich.datatype_inductance import Inductance
from antennenvergleich.datatypes_s1p import (
    AntennaModelFit,
    Debug3Point,
    S1pValues,
    SwrValues,
)
from smith.smith_swr import (
    BACKGROUND_COLOR,
    FIGURE_SIZE_INCHES,
    draw_smith_chart,
    draw_swr_chart,
)

DIRECTORY_OF_THIS_FILE = Path(__file__).parent

CURVE_COLOR = "#e63946"
CURVE_LINEWIDTH = 2.0
filter_points_swr_limit_on = False
filter_points_swr_limit_swr = 6.0
"""For the circle fitting take only points where SWR is below 6"""

write_ImpedancesAroundResonance = True
N_ImpedancesAroundResonance = 30

MODEL_COLOR = "#2dc653"

# Fit boundaries in physical units.
R_res_min_ohm = 1e-6
R_res_max_ohm = 200.0
Q_min = 5.0
Q_max = 500000.0
Lp_min_H = 1e-10
Lp_max_H = 1e-5
alpha_min_db = 0.0
alpha_max_db = 6.0
tau_min_s = -50e-9
tau_max_s = 100e-9


def _calc_l_from_fshift(f_off_hz: float, f_x_hz: float, c_x_f: float) -> float:
    return (1.0 / (f_x_hz**2) - 1.0 / (f_off_hz**2)) / (((2 * math.pi) ** 2) * c_x_f)


def _calc_c_from_fshift(f_low_hz: float, f_high_hz: float, l_h: float) -> float:
    return (1.0 / (f_low_hz**2) - 1.0 / (f_high_hz**2)) / (((2 * math.pi) ** 2) * l_h)


@dataclasses.dataclass(frozen=True)
class S1pCapFile:
    filename: Path
    s1p_values: S1pValues


@dataclasses.dataclass(frozen=True)
class S1pCapFiles:
    cap_off: S1pCapFile
    cap_100p: S1pCapFile
    cap_560p: S1pCapFile
    cap_nix: S1pCapFile


class S1pFiles(list[Path]):
    @property
    def cap_files(self) -> S1pCapFiles | None:
        def get_cap_file(tag: str) -> S1pCapFile | None:
            for p in self:
                if tag in p.stem.upper():
                    return S1pCapFile(
                        filename=p,
                        s1p_values=S1pValues.read_values_file(filename=p),
                    )

            return None

        files = S1pCapFiles(
            cap_off=get_cap_file("CAP_OFF"),  # type: ignore[arg-type]
            cap_100p=get_cap_file("CAP_100P"),  # type: ignore[arg-type]
            cap_560p=get_cap_file("CAP_560P"),  # type: ignore[arg-type]
            cap_nix=get_cap_file("CAP_NIX"),  # type: ignore[arg-type]
        )
        for file in (files.cap_off, files.cap_100p, files.cap_560p, files.cap_nix):
            if file is None:
                return None

        return files


def write_cap_inductance_values(output_subdir: Path) -> None:
    s1p_files = S1pFiles(sorted(output_subdir.glob(f"*{VALUES_SUFFIX}.py")))
    if len(s1p_files) == 0:
        return

    cap_files = s1p_files.cap_files
    if cap_files is None:
        return

    f_off_hz = cap_files.cap_off.s1p_values.swr_values.f_swr_hz_min
    f_100p_hz = cap_files.cap_100p.s1p_values.swr_values.f_swr_hz_min
    f_560p_hz = cap_files.cap_560p.s1p_values.swr_values.f_swr_hz_min
    f_nix_hz = cap_files.cap_nix.s1p_values.swr_values.f_swr_hz_min

    l_100p_h = _calc_l_from_fshift(f_off_hz, f_100p_hz, C_100P_F)
    l_560p_h = _calc_l_from_fshift(f_off_hz, f_560p_hz, C_560P_F)
    c_nix_f = _calc_c_from_fshift(f_off_hz, f_nix_hz, l_100p_h)

    inductance = Inductance(
        cap_nix_file=cap_files.cap_nix.filename.name,
        cap_off_file=cap_files.cap_off.filename.name,
        cap_100p_file=cap_files.cap_100p.filename.name,
        cap_560p_file=cap_files.cap_560p.filename.name,
        f_nix_hz=f_nix_hz,
        f_off_hz=f_off_hz,
        f_100p_hz=f_100p_hz,
        f_560p_hz=f_560p_hz,
        l_100p_h=l_100p_h,
        l_560p_h=l_560p_h,
        c_nix_f=c_nix_f,
    )
    inductance.write_py(filename=output_subdir / "inductance.py")


def model_s11(
    f: np.ndarray,
    R_res: float,
    f0_hz: float,
    Q: float,
    L_P: float,
    alpha: float,
    tau: float,
    z0: float = 50.0,
) -> np.ndarray:
    omega = 2 * np.pi * f
    omega0 = 2 * np.pi * f0_hz
    L_res = Q * R_res / omega0
    C_res = 1.0 / (omega0**2 * L_res)
    Z_s = R_res + 1j * omega * L_res
    Y_res = 1.0 / Z_s + 1j * omega * C_res
    Z_ant = 1j * omega * L_P + 1.0 / Y_res
    g = (Z_ant - z0) / (Z_ant + z0)
    alpha_f = alpha * np.sqrt(f / f0_hz)  # coax loss scales with sqrt(f), alpha at f0
    return g * 10 ** (-alpha_f / 10) * np.exp(-1j * 2 * omega * tau)


def estimate_b_tau_s(
    freqs_hz: np.ndarray, gamma: np.ndarray, f_swr_hz: float
) -> tuple[float, np.ndarray, np.ndarray, np.ndarray]:
    """Estimate one-way cable delay via a weighted linear fit of group delay.

    Thins data to one point per 100 kHz, or less for a narrow window, then
    weights by the clipped reflection magnitude, from 0.01 to 1.
    b_tau_s = fit value at centre frequency / 2.
    Returns (b_tau_s, thinned_freqs_hz, tau_group_s, tau_fit_s).
    """
    _nan = (float("nan"), np.empty(0), np.empty(0), np.empty(0))
    if len(freqs_hz) < 2:
        return _nan
    # Preserve enough points when the entire window is narrower than 100 kHz.
    spacing_hz = min(100e3, (freqs_hz[-1] - freqs_hz[0]) / 10)
    indices = [0]
    for i in range(1, len(freqs_hz)):
        if freqs_hz[i] - freqs_hz[indices[-1]] >= spacing_hz:
            indices.append(i)
    idx = np.array(indices)
    f = freqs_hz[idx]
    g = gamma[idx]
    if len(f) < 2:
        return _nan
    phase = np.unwrap(np.angle(g))
    omega = 2 * np.pi * f
    tau_group = -np.gradient(phase, omega)
    weights = 0.01 + 0.99 * np.clip(np.abs(g), 0.0, 1.0)
    # Fit only points within 90 % of the median group delay (excludes resonance spike)
    tau_ref = np.median(tau_group)
    fit_mask = np.abs(tau_group - tau_ref) <= 0.9 * np.abs(tau_ref)
    if fit_mask.sum() < 2:
        fit_mask = np.ones(len(tau_group), dtype=bool)
    poly = np.polyfit(f[fit_mask], tau_group[fit_mask], 1, w=weights[fit_mask])
    tau_fit = np.polyval(poly, f)
    b_tau_s = float(np.polyval(poly, f_swr_hz) / 2)
    return b_tau_s, f, tau_group, tau_fit


def fit_antenna_model(
    freqs_hz: np.ndarray,
    gamma_meas: np.ndarray,
    f0_hz: float,
    b_tau_s_hint: float = 0.0,
    z0: float = 50.0,
    *,
    frequency_scale_hz: float,
    initial_model: AntennaModelFit | None = None,
) -> AntennaModelFit | None:
    """Fit the model with frequency-weighted least squares.

    At frequency_scale_hz from f0, a point has half the squared-error weight.
    """
    if not math.isfinite(frequency_scale_hz) or frequency_scale_hz <= 0:
        raise ValueError("frequency_scale_hz must be finite and positive")
    weights = 1.0 / np.hypot(1.0, (freqs_hz - f0_hz) / frequency_scale_hz)

    def residual(p):
        logR, logQ, Lp, alpha, tau_ns = p

        R = np.exp(logR)
        Q = np.exp(logQ)
        # Lp is fitted directly (not log-transformed) to allow negative values,
        # which model capacitive coupling (jω·L_P < 0 ↔ series capacitor).
        tau = tau_ns * 1e-9

        g = model_s11(
            freqs_hz,
            R,
            f0_hz,
            Q,
            Lp,
            alpha,
            tau,
            z0,
        )

        return np.concatenate(
            (
                weights * (g.real - gamma_meas.real),
                weights * (g.imag - gamma_meas.imag),
            )
        )

    best = None

    # Search both coupling polarities independently so each sub-search stays
    # within its own half-space.  Inductive coupling (L_P > 0) is tried first
    # with the original log-parameterised starting grid; capacitive coupling
    # (L_P < 0, e.g. a small series capacitor at the feed) is tried with
    # mirrored negative starting values.  The global minimum wins.
    for tau_offset_ns in (0.0, -12.0):
        if tau_offset_ns and best is not None and np.exp(best.x[1]) < 0.999 * Q_max:
            break
        if tau_offset_ns:
            print(f"  {f0_hz / 1e6:.3f} MHz: retrying fit with a different delay start")
        for Lp0_values, lp_lo, lp_hi in (
            ((10e-9, 50e-9, 200e-9), Lp_min_H, Lp_max_H),
            ((-10e-9, -50e-9, -200e-9), -Lp_max_H, -Lp_min_H),
        ):
            lower = [
                np.log(R_res_min_ohm),
                np.log(Q_min),
                lp_lo,
                alpha_min_db,
                b_tau_s_hint * 1e9 - 122.0,
            ]
            upper = [
                np.log(R_res_max_ohm),
                np.log(Q_max),
                lp_hi,
                alpha_max_db,
                b_tau_s_hint * 1e9 + 12.0,
            ]
            starts = [
                [np.log(R0), np.log(Q0), Lp0, 0.2, b_tau_s_hint * 1e9 + tau_offset_ns]
                for R0, Q0, Lp0 in itertools.product(
                    (0.05, 0.2, 1.0), (50, 150, 500, 1500), Lp0_values
                )
            ]
            if initial_model is not None and lp_lo <= initial_model.L_P_H <= lp_hi:
                starts.append(
                    np.clip(
                        [
                            np.log(initial_model.R_res_ohm),
                            np.log(initial_model.Q),
                            initial_model.L_P_H,
                            initial_model.alpha_db,
                            initial_model.tau_s * 1e9,
                        ],
                        lower,
                        upper,
                    )
                )
            for x0 in starts:
                res = least_squares(
                    residual,
                    x0=x0,
                    bounds=(lower, upper),
                    ftol=1e-13,
                    xtol=1e-13,
                    gtol=1e-13,
                    max_nfev=5000,
                )

                if res.success and (best is None or res.cost < best.cost):
                    best = res

    if best is None or not best.success:
        return None

    logR, logQ, Lp, alpha, tau_ns = best.x

    R = np.exp(logR)
    Q = np.exp(logQ)
    tau = tau_ns * 1e-9

    omega0 = 2 * np.pi * f0_hz

    L_res = Q * R / omega0
    C_res = 1.0 / (omega0**2 * L_res)

    return AntennaModelFit(
        R_res_ohm=float(R),
        L_res_H=float(L_res),
        C_res_F=float(C_res),
        L_P_H=float(Lp),
        f0_Hz=float(f0_hz),
        Q=float(Q),
        Bint_Hz=float(f0_hz / Q),
        alpha_db=float(alpha),
        tau_s=float(tau),
        fit_residual=float(best.cost),
        fit_success=bool(best.success),
        fit_message=str(best.message),
        fit_iterations=int(best.nfev),
    )


def load_s1p(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Return (frequencies_hz, gamma) arrays parsed from an S1P file.

    Only the RI (real-imaginary) format is handled.
    """
    freqs, gammas = [], []
    with path.open() as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("!"):
                continue
            if line.startswith("#"):
                parts = line.upper().split()
                if "RI" not in parts:
                    raise ValueError(
                        f"{path.name}: only RI format is supported, got: {line}"
                    )
                continue
            cols = line.split()
            freq, re, im = float(cols[0]), float(cols[1]), float(cols[2])
            freqs.append(freq)
            gammas.append(complex(re, im))
    return np.asarray(freqs), np.asarray(gammas)


def decimation_datapoints(
    freqs_hz: np.ndarray,
    gamma: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    spacing_fraction = 0.01  # min spacing = this fraction of |f - f_res|
    if len(freqs_hz) < 2:
        return freqs_hz, gamma
    resonance_idx = int(np.argmin(np.abs(gamma)))
    f_res = freqs_hz[resonance_idx]
    # floor 100 Hz avoids zero spacing at f_res itself
    indices = [0]
    for i in range(1, len(freqs_hz)):
        min_spacing = max(100.0, spacing_fraction * abs(freqs_hz[i] - f_res))
        if i == resonance_idx or freqs_hz[i] - freqs_hz[indices[-1]] >= min_spacing:
            indices.append(i)
    idx = np.array(indices)
    return freqs_hz[idx], gamma[idx]


@dataclasses.dataclass(frozen=True)
class WindowFit:
    freqs: np.ndarray
    gamma: np.ndarray
    mask: np.ndarray
    b_tau_s: float
    b_tau_freqs_hz: np.ndarray
    b_tau_group_s: np.ndarray
    b_tau_fit_s: np.ndarray
    model: AntennaModelFit


def _fit_in_window(
    freqs: np.ndarray,
    gamma: np.ndarray,
    f_res: float,
    half_width_hz: float,
    stage: str,
    initial_model: AntennaModelFit | None = None,
) -> WindowFit:
    window = np.abs(freqs - f_res) <= half_width_hz
    f, g = decimation_datapoints(freqs[window], gamma[window])
    mag = np.clip(np.abs(g), 0.0, 1.0 - 1e-12)
    swr = (1.0 + mag) / (1.0 - mag)
    mask = (
        swr < filter_points_swr_limit_swr
        if filter_points_swr_limit_on
        else np.ones(len(swr), dtype=bool)
    )
    if mask.sum() < 3:
        raise ValueError(f"{stage}: fewer than three points available for the fit")

    b_tau_s, b_tau_freqs_hz, b_tau_group_s, b_tau_fit_s = estimate_b_tau_s(f, g, f_res)
    if not math.isfinite(b_tau_s):
        raise ValueError(f"{stage}: not enough frequency span to estimate group delay")
    model = fit_antenna_model(
        f[mask],
        g[mask],
        f_res,
        b_tau_s_hint=b_tau_s,
        frequency_scale_hz=0.1 * half_width_hz,
        initial_model=initial_model,
    )
    if model is None or not math.isfinite(model.Bint_Hz) or model.Bint_Hz <= 0:
        raise ValueError(f"{stage}: antenna model fit failed or returned invalid Bint")
    if model.Q >= 0.999 * Q_max:
        raise ValueError(
            f"{stage}: fitted Q reached the upper bound; Bint is unreliable"
        )
    return WindowFit(
        f, g, mask, b_tau_s, b_tau_freqs_hz, b_tau_group_s, b_tau_fit_s, model
    )


def _run_3point_fit(
    pt_below: tuple[float, complex, float],
    pt_res: tuple[float, complex, float],
    pt_above: tuple[float, complex, float],
) -> str:
    measurements = [(f, z) for f, z, _swr in (pt_below, pt_res, pt_above)]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        print_resonator_fits([measurements])
    return buf.getvalue()


def _estimate_bandwidth_from_model_curve(
    freqs_hz: np.ndarray,
    gamma_model: np.ndarray | None,
    swr_target: float = 2.62,
) -> float | None:
    if gamma_model is None or len(freqs_hz) < 2:
        return None

    swr_model = (1.0 + np.abs(gamma_model)) / (1.0 - np.abs(gamma_model))
    if float(np.min(swr_model)) > swr_target:
        return None

    i_min = int(np.argmin(swr_model))

    def _crossing(start_idx: int, step: int) -> float | None:
        idx = start_idx
        while 0 <= idx + step < len(swr_model) and swr_model[idx + step] <= swr_target:
            idx += step

        next_idx = idx + step
        if not (0 <= next_idx < len(swr_model)):
            return None

        y0 = float(swr_model[idx])
        y1 = float(swr_model[next_idx])
        if np.isclose(y0, y1):
            return float(freqs_hz[idx])

        x0 = float(freqs_hz[idx])
        x1 = float(freqs_hz[next_idx])
        fraction = (swr_target - y0) / (y1 - y0)
        return x0 + fraction * (x1 - x0)

    f_left = _crossing(i_min, -1)
    f_right = _crossing(i_min, 1)
    if f_left is None or f_right is None:
        return None

    return f_right - f_left


def _format_debug_swr_only_curve(
    freqs_hz: np.ndarray, gamma_model: np.ndarray | None
) -> str | None:
    bandwidth_hz = _estimate_bandwidth_from_model_curve(freqs_hz, gamma_model)
    if bandwidth_hz is None:
        return None

    return f"from swr diagramm only\nBW_2.62 = {bandwidth_hz:.0f} Hz"


def _calc_impedances_around_resonance(
    freqs: np.ndarray,
    gamma: np.ndarray,
    resonance_idx: int,
) -> Debug3Point | None:
    if not write_ImpedancesAroundResonance:
        return None
    n = N_ImpedancesAroundResonance
    below = list(range(max(0, resonance_idx - n), resonance_idx))
    above = list(range(resonance_idx + 1, min(len(freqs), resonance_idx + 1 + n)))
    selected = below + [resonance_idx] + above
    z = 50.0 * (1 + gamma[selected]) / (1 - gamma[selected])
    mag = np.clip(np.abs(gamma[selected]), 0.0, 1.0 - 1e-12)
    swr = (1.0 + mag) / (1.0 - mag)

    n_below = len(below)
    pts: list[tuple[float, complex, float]] = [
        (float(freqs[selected[k]]), complex(z[k]), float(swr[k]))
        for k in range(len(selected))
    ]

    # pick below/above point whose SWR is closest to 6.0
    _TARGET = 6.0
    k_below = int(np.argmin(np.abs(swr[:n_below] - _TARGET))) if n_below else 0
    k_above = (
        n_below + 1 + int(np.argmin(np.abs(swr[n_below + 1 :] - _TARGET)))
        if len(above)
        else n_below
    )

    return Debug3Point(
        impedances_around_resonance=tuple(pts),
        debug_impedances_3_selected=(pts[k_below], pts[n_below], pts[k_above]),
        debug_result_3_impedances=_run_3point_fit(
            pts[k_below], pts[n_below], pts[k_above]
        ),
    )


def fit_s1p_windows(
    raw_freqs: np.ndarray, raw_gamma: np.ndarray, filename: str
) -> WindowFit:
    """Fit the resonance in two windows, using the original data for each."""
    if len(raw_freqs) < 3:
        raise ValueError(f"{filename}: fewer than three measurement points")
    raw_idx = int(np.argmin(np.abs(raw_gamma)))
    f_hz_min = float(raw_freqs[raw_idx])
    # Prefit: estimate Bint from a broad window around resonance.
    prefit = _fit_in_window(
        raw_freqs, raw_gamma, f_hz_min, 0.2 * f_hz_min, f"{filename}: prefit"
    )
    # Endfit: use the estimated Bint to select a useful range from the raw data.
    half_width = 20.0 * prefit.model.Bint_Hz
    if f_hz_min - half_width < raw_freqs[0] or f_hz_min + half_width > raw_freqs[-1]:
        print(f"  {filename}: endfit window extends beyond the measurement range")
    return _fit_in_window(
        raw_freqs, raw_gamma, f_hz_min, half_width, f"{filename}: endfit", prefit.model
    )


def make_chart(s1p_path: Path, filename_svg: Path) -> S1pValues:
    raw_freqs, raw_gamma = load_s1p(s1p_path)
    result = fit_s1p_windows(raw_freqs, raw_gamma, s1p_path.name)
    freqs, gamma, mask = result.freqs, result.gamma, result.mask
    b_tau_s = result.b_tau_s
    b_tau_freqs_hz, b_tau_group_s, b_tau_fit_s = (
        result.b_tau_freqs_hz,
        result.b_tau_group_s,
        result.b_tau_fit_s,
    )
    model = result.model
    f_hz_min = model.f0_Hz

    fig, ax = plt.subplots(figsize=FIGURE_SIZE_INCHES)
    fig.patch.set_facecolor(BACKGROUND_COLOR)
    _mag = np.clip(np.abs(gamma), 0.0, 1.0 - 1e-12)  # guard against |S11|>=1 noise
    swr = (1.0 + _mag) / (1.0 - _mag)
    idx = int(np.argmin(swr))
    swr_min = float(swr[idx])
    z_min = 50.0 * (1 + gamma[idx]) / (1 - gamma[idx])

    g_model = model_s11(
        freqs,
        model.R_res_ohm,
        model.f0_Hz,
        model.Q,
        model.L_P_H,
        model.alpha_db,
        model.tau_s,
    )

    draw_smith_chart(ax)

    # Modell zuerst (im Hintergrund)
    ax.plot(
        g_model.real,
        g_model.imag,
        color=MODEL_COLOR,
        linewidth=8,
        zorder=1,
    )

    # Messpunkte ausserhalb des SWR-Limits
    ax.scatter(
        gamma.real[~mask],
        gamma.imag[~mask],
        s=8,
        color="grey",
        linewidths=0,
        zorder=2,
    )

    # Messpunkte innerhalb des SWR-Limits
    ax.scatter(
        gamma.real[mask],
        gamma.imag[mask],
        s=30,
        color=CURVE_COLOR,
        linewidths=0,
        zorder=3,
    )

    filename_svg.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(filename_svg, format="svg", bbox_inches="tight")

    plt.close(fig)

    swr_path = filename_svg.with_name(
        filename_svg.stem.replace(SMITH_SUFFIX, SWR_SUFFIX) + SVG_EXTENSION
    )
    fig, ax = plt.subplots(figsize=FIGURE_SIZE_INCHES)
    fig.patch.set_facecolor(BACKGROUND_COLOR)
    draw_swr_chart(ax, freqs, gamma, g_model)

    ax.legend(loc="best")
    fig.savefig(swr_path, format="svg", bbox_inches="tight")
    plt.close(fig)

    print(f"  {s1p_path.name}  →  {filename_svg.name}, {swr_path.name}")

    swr_min_vna = swr_min
    r_vna = (swr_min_vna - 1.0) / (swr_min_vna + 1.0)
    r_ant = r_vna * 10 ** (model.alpha_db / 10.0)
    eta_swr_ant = 1.0 - r_ant**2
    swr_min_ant = (1.0 + r_ant) / (1.0 - r_ant)

    # --- group delay diagram ---
    delay_path = filename_svg.with_name(
        filename_svg.stem.replace(SMITH_SUFFIX, DELAY_SUFFIX) + SVG_EXTENSION
    )
    fig_d, ax_d = plt.subplots(figsize=FIGURE_SIZE_INCHES)
    fig_d.patch.set_facecolor(BACKGROUND_COLOR)
    ax_d.set_facecolor(BACKGROUND_COLOR)
    # Remove 5 % outliers from scatter (top 5 % and bottom 5 %)
    lo, hi = np.percentile(b_tau_group_s, [5, 95])
    plot_mask = (b_tau_group_s >= lo) & (b_tau_group_s <= hi)
    ax_d.scatter(
        b_tau_freqs_hz[plot_mask] / 1e6,
        b_tau_group_s[plot_mask] * 1e9,
        s=20,
        color=CURVE_COLOR,
        linewidths=0,
        zorder=2,
        label="Gruppenl. (gemessen)",
    )
    ax_d.plot(
        b_tau_freqs_hz / 1e6,
        b_tau_fit_s * 1e9,
        color="#2dc653",
        linewidth=2,
        zorder=3,
        label=f"Linearfit  b_tau_s={b_tau_s * 1e9:.1f} ns",
    )
    # Resonance marker: exactly at f_hz_min on the fit line (y = b_tau_s * 2)
    ax_d.scatter(
        [f_hz_min / 1e6],
        [b_tau_s * 2 * 1e9],
        s=120,
        color="#00ff44",
        edgecolors="white",
        linewidths=1,
        zorder=5,
        label=f"Resonanz {f_hz_min / 1e6:.3f} MHz",
    )
    ax_d.set_xlabel("Frequenz (MHz)")
    ax_d.set_ylabel("Gruppenlaufzeit (ns)")
    ax_d.set_title(s1p_path.stem)
    ax_d.legend(loc="best")
    fig_d.savefig(delay_path, format="svg", bbox_inches="tight")
    plt.close(fig_d)

    swr_values = SwrValues(
        swr_min_vna=swr_min_vna,
        swr_min_ant=swr_min_ant,
        eta_swr_ant=eta_swr_ant,
        f_swr_hz_min=f_hz_min,
        z_swr_min=z_min,
    )

    filename_values_py = filename_svg.with_name(
        filename_svg.stem.replace(SMITH_SUFFIX, VALUES_SUFFIX) + ".py"
    )
    # Ensure generated values files are importable as a package.
    (filename_values_py.parent / "__init__.py").touch(exist_ok=True)

    s1p_values = S1pValues(
        filename=s1p_path.name,
        swr_values=swr_values,
        model=model,
        b_tau_s=b_tau_s,
        debug_swr_only=_format_debug_swr_only_curve(freqs, g_model),
        debug_from_3_point_measurement=_calc_impedances_around_resonance(
            freqs, gamma, idx
        ),
    )
    s1p_values.write_py(filename=filename_values_py)

    return s1p_values


def _make_charts(jobs: list[tuple[Path, Path]]) -> None:
    """Call make_chart(s1p_path, output_path) for every job, on all CPU cores."""
    if len(jobs) <= 1:
        for s1p_path, output_path in jobs:
            make_chart(s1p_path, output_path)
        return

    with concurrent.futures.ProcessPoolExecutor(
        max_workers=min(len(jobs), os.cpu_count() or 1)
    ) as executor:
        futures = [executor.submit(make_chart, *job) for job in jobs]
        try:
            for future in concurrent.futures.as_completed(futures):
                future.result()  # raises if make_chart failed
        except BaseException:
            executor.shutdown(cancel_futures=True)
            raise


def process_directories(directories: list[Path]) -> None:
    """Process all s1p_measurements/ found below the given directories."""
    measurement_dirs = sorted(
        {p for d in directories for p in d.rglob(MEASUREMENTS_SUBDIR) if p.is_dir()}
    )

    jobs: list[tuple[Path, Path]] = []
    results_dirs: list[Path] = []
    for s1p_dir in measurement_dirs:
        s1p_files = sorted(s1p_dir.rglob(f"*{S1P_EXTENSION}"))
        if not s1p_files:
            continue

        results_dir = s1p_dir.parent / DIRECTORY_S1P_RESULTS
        if results_dir.exists():
            shutil.rmtree(results_dir)
        results_dir.mkdir(parents=True, exist_ok=True)
        results_dirs.append(results_dir)
        print(
            f"Verarbeite {s1p_dir.relative_to(DIRECTORY_SRC)}: {len(s1p_files)} Datei(en)",
            flush=True,
        )

        for s1p_path in s1p_files:
            rel_parent = s1p_path.relative_to(s1p_dir).parent
            output_path = (
                results_dir
                / rel_parent
                / (s1p_path.stem + SMITH_SUFFIX + SVG_EXTENSION)
            )
            jobs.append((s1p_path, output_path))

    if not jobs:
        print(f"Keine {S1P_EXTENSION}-Dateien in '{MEASUREMENTS_SUBDIR}' gefunden.")
        return

    _make_charts(jobs)

    for results_dir in results_dirs:
        write_cap_inductance_values(results_dir)


def main() -> None:
    process_directories([DIRECTORY_SRC])
    print("Fertig.")


if __name__ == "__main__":
    main()
