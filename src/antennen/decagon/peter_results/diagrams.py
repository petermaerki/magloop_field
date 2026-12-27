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

from antennen.decagon.antennendaten import ANTENNENDATEN
from antennen.decagon.peter_results import radiation_resistance
from antennen.decagon.peter_results.measurements import (
    Measurement,
    SELECTION,
    group_by_band,
    mean_f_hz,
    mean_rant_ohm,
)
from antennenvergleich.constants import C_LIGHT_MS

DIRECTORY_RESULTS = Path(__file__).parent

# Same ids in the .svg for every run: no changes in git without reason.
mpl.rcParams["svg.hashsalt"] = "peter_results"

MEASURED_COLOR = "#257de0"
RR_COLOR = "#f47230"
MIRROR_COLOR = "#00b894"
GROUND_COLOR = "#8b5a2b"
RANT_COLOR = "#191919"
BAND_COLORS = ("#6a4ce2", "#f2a600", "#ec4647")
"""For the diagram with all bands"""
TEXT_COLOR = "#191919"
TEXT_COLOR_SECONDARY = "#666666"

RR_DIAGRAM_MAX_LAMBDA = 1.5
RR_DIAGRAM_POINTS = 121
"""The curves have a period of 0.5 lambda: 40 points per period"""
RT_DIAGRAM_MAX_M = 10.0
"""The model is shown from GROUND_ELEVATION_MIN_M to this height"""


@dataclasses.dataclass(frozen=True)
class Curve:
    x: Sequence[float]
    y: Sequence[float]
    color: str
    label: str
    linestyle: str = "-"
    stack_labels: bool = False
    """Points close together: values in the color of the curve, below the lowest point"""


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
    """Label the highest curve above, the lowest below the point.

    In between: on the side with more space.
    """
    stacked = [c for c in curves if c.stack_labels]
    for i, x in enumerate(curves[0].x):
        for line, c in enumerate(stacked):
            ax.annotate(
                f"{c.y[i]:.3g}",
                (x, min(s.y[i] for s in stacked)),
                xytext=(0, -17 - 11 * line),
                textcoords="offset points",
                ha="center",
                color=c.color,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.5},
            )
        ys = sorted((c.y[i] for c in curves if not c.stack_labels), reverse=True)
        for rank, y in enumerate(ys):
            above = rank == 0 or (
                rank < len(ys) - 1 and ys[rank - 1] - y > y - ys[rank + 1]
            )
            ax.annotate(
                f"{y:.3g}",
                (x, y),
                xytext=(0, 9 if above else -17),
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
        f"{f_mhz:.2f} MHz, "
        + ", ".join(SELECTION.values())
        + f"\nBoden angepasst: {measurements[0].soil.label}",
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
    ax.set_ylim(0, max(max(c.y) for c in measured + calculated) * 1.6)
    ax.legend(loc="upper left", ncols=2, frameon=False)
    return _save(fig, filename)


def draw_rt_diagram(band: str, measurements: list[Measurement]) -> str:
    """Model R_T = R_ant + R_E + R_R, compared with the measured R_T."""
    elevations_m = [m.elevation_m for m in measurements]
    f_hz = mean_f_hz(measurements)
    rr_mohm = sum(m.calc.RR_Ohm for m in measurements) / len(measurements) * 1e3
    rant_ohm = mean_rant_ohm(measurements)
    h_m = np.linspace(
        radiation_resistance.GROUND_ELEVATION_MIN_M, RT_DIAGRAM_MAX_M, 91
    ).tolist()
    soil = measurements[0].soil
    grounds = [radiation_resistance.real_ground_ohm(f_hz, h, soil) for h in h_m]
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
                linestyle="none",
            ),
            Curve(
                x=elevations_m,
                y=[m.rant_ohm * 1e3 for m in measurements],
                color=RANT_COLOR,
                label="$R_{ant}$ = $R_T$ - $R_E$ - $R_R$",
                linestyle="none",
                stack_labels=True,
            ),
        ],
        calculated=[
            Curve(
                x=h_m,
                y=[(rant_ohm + g.total_ohm) * 1e3 for g in grounds],
                color=MEASURED_COLOR,
                label="Modell $R_T$ = $R_{ant}$ + $R_E$ + $R_R$",
            ),
            Curve(
                x=[0.0, RT_DIAGRAM_MAX_M],
                y=[rant_ohm * 1e3, rant_ohm * 1e3],
                color=RANT_COLOR,
                label=f"$R_{{ant}}$ Mittelwert = {rant_ohm * 1e3:.3g} mΩ",
            ),
            Curve(
                x=h_m,
                y=[g.environment_ohm * 1e3 for g in grounds],
                color=GROUND_COLOR,
                label="$R_E$ Umgebung, Boden angepasst",
            ),
            Curve(
                x=h_m,
                y=[g.radiated_ohm * 1e3 for g in grounds],
                color=RR_COLOR,
                label="$R_R$ Strahlung, Boden angepasst",
            ),
            Curve(
                x=[0.0, RT_DIAGRAM_MAX_M],
                y=[rr_mohm, rr_mohm],
                color=RR_COLOR,
                label=f"$R_R$ Freiraum = {rr_mohm:.3g} mΩ",
                linestyle=":",
            ),
        ],
        x_max_m=RT_DIAGRAM_MAX_M,
    )


def draw_eta_diagram(band: str, measurements: list[Measurement]) -> str:
    elevations_m = [m.elevation_m for m in measurements]
    return _draw_elevation_diagram(
        measurements,
        ylabel=r"Efficiency $\eta$ im Freiraum (%)",
        filename=f"eta_elevation_{band}.svg",
        measured=[
            Curve(
                x=elevations_m,
                y=[m.calc.eta * 100 for m in measurements],
                color=MEASURED_COLOR,
                label=r"$\eta$ ohne Korrektur des Bodens",
                stack_labels=True,
            ),
            Curve(
                x=elevations_m,
                y=[m.eta_mirror * 100 for m in measurements],
                color=MIRROR_COLOR,
                label=r"$\eta$ Boden korrigiert: Spiegel",
                stack_labels=True,
            ),
            Curve(
                x=elevations_m,
                y=[m.eta_ground * 100 for m in measurements],
                color=GROUND_COLOR,
                label=r"$\eta$ Boden korrigiert: Boden angepasst",
                stack_labels=True,
            ),
        ],
        calculated=[],
        x_max_m=max(elevations_m) * 1.08,
    )


def draw_rr_diagram(measurements: list[Measurement]) -> str:
    """R_R relative to free space, versus h / lambda.

    R_E, the loss in the near field, is not included.

    Color: band. Line style: 100 % reflecting ground or real ground.
    """
    fig, ax = _create_figure(
        title="Strahlungswiderstand $R_R$ über Boden, relativ zu Freiraum",
        xlabel="Höhe: Zentrum Loop über Boden (λ)",
        ylabel="$R_R$ / $R_R$ Freiraum (%)",
    )
    for (band, band_measurements), color in zip(
        group_by_band(measurements).items(), BAND_COLORS, strict=True
    ):
        f_hz = mean_f_hz(band_measurements)
        soil = band_measurements[0].soil
        lambda_m = C_LIGHT_MS / f_hz
        free_ohm = radiation_resistance.rr_ohm(f_hz)
        h_max_m = RR_DIAGRAM_MAX_LAMBDA * lambda_m

        h_m = np.linspace(
            radiation_resistance.ELEVATION_MIN_M, h_max_m, RR_DIAGRAM_POINTS
        )
        mirror_ohm = [radiation_resistance.rr_ohm(f_hz, h) for h in h_m]
        ax.plot(
            h_m / lambda_m,
            100 * np.array(mirror_ohm) / free_ohm,
            color=color,
            linewidth=2,
            label=f"{band}, Boden {soil.label}",
        )

        h_m = np.linspace(
            radiation_resistance.GROUND_ELEVATION_MIN_M, h_max_m, RR_DIAGRAM_POINTS
        )
        ground_ohm = [
            radiation_resistance.real_ground_ohm(f_hz, h, soil).radiated_ohm
            for h in h_m
        ]
        ax.plot(
            h_m / lambda_m,
            100 * np.array(ground_ohm) / free_ohm,
            color=color,
            linewidth=2,
            linestyle="--",
        )

    # Legend entries for the line styles
    for linestyle, label in (
        ("-", "Spiegel 100 %"),
        ("--", "Boden angepasst"),
    ):
        ax.plot(
            [],
            [],
            color=TEXT_COLOR_SECONDARY,
            linewidth=2,
            linestyle=linestyle,
            label=label,
        )
    ax.axhline(
        100,
        color="#b0b0b0",
        linewidth=4,
        zorder=1,  # behind the curves
        label="Freiraum",
    )

    ax.set_xlim(0, RR_DIAGRAM_MAX_LAMBDA)
    ax.set_ylim(0, 250)
    ax.set_xticks(np.arange(0, RR_DIAGRAM_MAX_LAMBDA + 0.01, 0.25))
    ax.set_yticks(range(0, 251, 50))
    ax.legend(loc="upper right", ncols=2, frameon=False)
    return _save(fig, "RR_mirror_lambda.svg")
