"""Diagrams for results.html. Each function writes a .svg and returns its name."""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from antennen.pcb_2026.antennendaten import ANTENNENDATEN
from antennen.pcb_2026.peter_results import radiation_resistance
from antennen.pcb_2026.peter_results.measurements import (
    Measurement,
    SELECTION,
    fit_rloss,
    group_by_band,
    mean_f_hz,
)
from antennenvergleich.constants import C_LIGHT_MS

DIRECTORY_RESULTS = Path(__file__).parent

# Same ids in the .svg for every run: no changes in git without reason.
mpl.rcParams["svg.hashsalt"] = "peter_results"

MEASURED_COLOR = "#257de0"
RR_COLOR = "#f47230"
MIRROR_COLOR = "#00b894"
RLOSS_COLOR = "#191919"
BAND_COLORS = ("#6a4ce2", "#f2a600", "#ec4647")
"""For the diagram with all bands"""
TEXT_COLOR = "#191919"
TEXT_COLOR_SECONDARY = "#666666"

RR_DIAGRAM_MAX_LAMBDA = 2.0
RT_DIAGRAM_MAX_M = 10.0
"""Higher than the measurements, to show the extrapolation of R_Loss"""


@dataclasses.dataclass(frozen=True)
class Curve:
    x: Sequence[float]
    y: Sequence[float]
    color: str
    label: str
    linestyle: str = "-"


def _create_figure(title: str, xlabel: str, ylabel: str) -> tuple[Figure, Axes]:
    fig, ax = plt.subplots(figsize=(8.0, 5.0), layout="constrained")
    ax.set_title(title, color=TEXT_COLOR)
    ax.set_xlabel(xlabel, color=TEXT_COLOR)
    ax.set_ylabel(ylabel, color=TEXT_COLOR)
    ax.grid(color="#e5e5e5", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=TEXT_COLOR_SECONDARY)
    return fig, ax


def _save(fig: Figure, filename: str) -> str:
    fig.savefig(DIRECTORY_RESULTS / filename, format="svg", metadata={"Date": None})
    plt.close(fig)
    return filename


def _label_values(ax: Axes, curves: list[Curve]) -> None:
    """Label the highest curve above, the others below the point."""
    for i, x in enumerate(curves[0].x):
        for rank, y in enumerate(sorted((c.y[i] for c in curves), reverse=True)):
            ax.annotate(
                f"{y:.3g}",
                (x, y),
                xytext=(0, 9 if rank == 0 else -17),
                textcoords="offset points",
                ha="center",
                color=TEXT_COLOR,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.5},
            )


def _draw_elevation_diagram(
    measurements: list[Measurement],
    ylabel: str,
    filename: str,
    measured: list[Curve],
    calculated: list[Curve],
    x_max_m: float,
) -> str:
    """Draw values versus elevation_m.

    measured: one value per measurement, with marker and value
    calculated: lines only
    """
    f_mhz = mean_f_hz(measurements) / 1e6
    fig, ax = _create_figure(
        title=f"{ANTENNENDATEN.selection_name}, {measurements[0].band}, "
        f"{f_mhz:.2f} MHz, " + ", ".join(SELECTION.values()),
        xlabel="Höhe elevation_m: Zentrum Loop über Boden (m)",
        ylabel=ylabel,
    )
    for curves, marker in ((calculated, ""), (measured, "o")):
        for c in curves:
            ax.plot(
                c.x,
                c.y,
                color=c.color,
                linewidth=2,
                linestyle=c.linestyle,
                marker=marker,
                markersize=8,
                label=c.label,
            )
    _label_values(ax, measured)
    ax.set_xlim(0, x_max_m)
    ax.set_ylim(0, max(max(c.y) for c in measured + calculated) * 1.4)
    ax.legend(loc="upper left", ncols=2, frameon=False)
    return _save(fig, filename)


def draw_rt_diagram(band: str, measurements: list[Measurement]) -> str:
    """R_T, R_R and R_Loss, with the extrapolation to the loss of the antenna alone."""
    elevations_m = [m.elevation_m for m in measurements]
    x_max_m = RT_DIAGRAM_MAX_M
    f_hz = mean_f_hz(measurements)
    rr_mohm = sum(m.calc.RR_Ohm for m in measurements) / len(measurements) * 1e3
    r_antenna_ohm, k = fit_rloss(measurements)
    fit_m = np.linspace(elevations_m[0], x_max_m, 100).tolist()
    mirror_m = np.linspace(radiation_resistance.ELEVATION_MIN_M, x_max_m, 60).tolist()
    return _draw_elevation_diagram(
        measurements,
        ylabel="$R$ (mΩ)",
        filename=f"RT_elevation_{band}.svg",
        measured=[
            Curve(
                x=elevations_m,
                y=[m.calc.RT_Ohm * 1e3 for m in measurements],
                color=MEASURED_COLOR,
                label="$R_T$ (aus gemessener Bandbreite)",
            ),
            Curve(
                x=elevations_m,
                y=[m.rloss_mirror_ohm * 1e3 for m in measurements],
                color=RLOSS_COLOR,
                label="$R_{Loss}$ Spiegel = $R_T$ - $R_R$ Spiegel",
                linestyle="none",
            ),
        ],
        calculated=[
            Curve(
                x=[0.0, x_max_m],
                y=[rr_mohm, rr_mohm],
                color=RR_COLOR,
                label=f"$R_R$ Freiraum = {rr_mohm:.3g} mΩ (gerechnet)",
            ),
            Curve(
                x=mirror_m,
                y=[radiation_resistance.rr_ohm(f_hz, h_m) * 1e3 for h_m in mirror_m],
                color=MIRROR_COLOR,
                label="$R_R$ Spiegel (gerechnet)",
            ),
            Curve(
                x=fit_m,
                y=[(r_antenna_ohm + k / h_m**3) * 1e3 for h_m in fit_m],
                color=RLOSS_COLOR,
                label="Fit $R_{Loss}$ = $R_{Antenne}$ + k / h³",
                linestyle="--",
            ),
            Curve(
                x=[0.0, x_max_m],
                y=[r_antenna_ohm * 1e3, r_antenna_ohm * 1e3],
                color=RLOSS_COLOR,
                label=f"$R_{{Antenne}}$ = {r_antenna_ohm * 1e3:.3g} mΩ (h → ∞)",
                linestyle=":",
            ),
        ],
        x_max_m=x_max_m,
    )


def draw_eta_diagram(band: str, measurements: list[Measurement]) -> str:
    elevations_m = [m.elevation_m for m in measurements]
    return _draw_elevation_diagram(
        measurements,
        ylabel=r"Efficiency $\eta$ (%)",
        filename=f"eta_elevation_{band}.svg",
        measured=[
            Curve(
                x=elevations_m,
                y=[m.calc.eta * 100 for m in measurements],
                color=MEASURED_COLOR,
                label=r"$\eta$ mit $R_R$ Freiraum",
            ),
            Curve(
                x=elevations_m,
                y=[m.eta_mirror * 100 for m in measurements],
                color=MIRROR_COLOR,
                label=r"$\eta$ mit $R_R$ Spiegel",
            ),
        ],
        calculated=[],
        x_max_m=max(elevations_m) * 1.08,
    )


def draw_rr_diagram(measurements: list[Measurement]) -> str:
    """R_R above 100 % reflecting ground relative to free space, versus h / lambda."""
    fig, ax = _create_figure(
        title="$R_R$ über 100 % reflektierendem Boden, relativ zu Freiraum",
        xlabel="Höhe: Zentrum Loop über Boden (λ)",
        ylabel="$R_R$ / $R_R$ Freiraum (%)",
    )
    ax.axhline(
        100,
        color=TEXT_COLOR_SECONDARY,
        linewidth=1.1,
        linestyle="--",
        label="Freiraum = 100 %",
    )
    # The curve of the small loop is the same for every frequency.
    f_any_hz = 1e6
    h_lambda = np.linspace(0.005, RR_DIAGRAM_MAX_LAMBDA, 400)
    ax.plot(
        h_lambda,
        [
            100
            * radiation_resistance.rr_factor_small_loop(
                h * C_LIGHT_MS / f_any_hz, f_any_hz
            )
            for h in h_lambda
        ],
        color=TEXT_COLOR,
        linewidth=2,
        linestyle=":",
        label="sehr kleine Loop (jede Frequenz)",
    )

    for (band, band_measurements), color in zip(
        group_by_band(measurements).items(), BAND_COLORS, strict=True
    ):
        f_hz = mean_f_hz(band_measurements)
        lambda_m = C_LIGHT_MS / f_hz
        free_ohm = radiation_resistance.rr_ohm(f_hz)
        h_m = np.linspace(
            radiation_resistance.ELEVATION_MIN_M, RR_DIAGRAM_MAX_LAMBDA * lambda_m, 150
        )
        ax.plot(
            h_m / lambda_m,
            [100 * radiation_resistance.rr_ohm(f_hz, h) / free_ohm for h in h_m],
            color=color,
            linewidth=2,
            label=f"diese Loop, {band}, {f_hz / 1e6:.2f} MHz",
        )
        elevations_m = [m.elevation_m for m in band_measurements]
        ax.plot(
            [h / lambda_m for h in elevations_m],
            [
                100 * radiation_resistance.rr_ohm(f_hz, h) / free_ohm
                for h in elevations_m
            ],
            "o",
            markersize=8,
            markeredgecolor="white",
            color=color,
        )
    # Legend entry for the points of all bands
    ax.plot(
        [],
        [],
        "o",
        markersize=8,
        color=TEXT_COLOR_SECONDARY,
        label="Höhen der Messungen",
    )

    ax.set_xlim(0, RR_DIAGRAM_MAX_LAMBDA)
    ax.set_ylim(0, 210)
    ax.set_xticks(np.arange(0, RR_DIAGRAM_MAX_LAMBDA + 0.01, 0.25))
    ax.set_yticks(range(0, 201, 25))
    ax.legend(loc="upper right", frameon=False)
    return _save(fig, "RR_mirror_lambda.svg")
