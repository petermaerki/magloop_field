"""Generate results.html and its diagrams. Start it directly (VSCode: ▶).

Per band: R_T and eta versus elevation_m, and the efficiency table.
R_R is given in free space and above 100 % reflecting
and above real ground (radiation_resistance.py).

Uses the fitted values in s1p_results: run run_build_this.py first if the
.s1p files have changed.
"""

from __future__ import annotations

import dataclasses
import os
from pathlib import Path

import jinja2

from antennen.decagon.antennendaten import ANTENNENDATEN
from antennen.decagon.peter_results import diagrams, proposals, radiation_resistance
from antennen.decagon.peter_results.measurements import (
    Measurement,
    SELECTION,
    SOIL_FIT_MAX,
    group_by_band,
    mean_rant_ohm,
    rant_deviation_rms,
    read_compare_orientation,
    read_selection,
)
from antennenvergleich.constants import BANDS, DIRECTORY_REPO
from antennenvergleich.constants_s1p import VALUES_SUFFIX
from antennenvergleich.renderer_antenna_efficiency_table_html import (
    EfficiencyCell,
    EfficiencyRow,
    EfficiencyTable,
    build_efficiency_table,
    fmt_percent,
    fmt_r,
)
from antennenvergleich.renderer_antenna_html import (
    build_calculator_url_for_antenna_page,
)

DIRECTORY_RESULTS = Path(__file__).parent


@dataclasses.dataclass(frozen=True)
class Section:
    band: str
    title: str
    svgs: list[str]
    header_rows: list[tuple[str, str, list[str]]]
    table: EfficiencyTable


def _ground_rows(measurements: list[Measurement]) -> list[EfficiencyRow]:
    """Additional table rows: R_R above 100 % reflecting ground and above real ground."""
    soil = measurements[0].soil.label
    rows = [
        (
            "<i>R</i><sub>R</sub> Spiegel",
            "Ohm",
            "Radiation resistance above 100 % reflecting ground (radiation_resistance.py).",
            [fmt_r(m.rr_mirror_ohm) for m in measurements],
            [False for _ in measurements],
            "",
        ),
        (
            "<i>R</i><sub>Loss</sub> Spiegel",
            "Ohm",
            "Loss resistance: R_T - R_R Spiegel.",
            [fmt_r(m.rloss_mirror_ohm) for m in measurements],
            [m.rloss_mirror_ohm < 0 for m in measurements],
            "",
        ),
        (
            "<b>Antenna efficiency <i>η</i> Spiegel</b>",
            "<b>%</b>",
            "Efficiency in free space: R_R / (R_R + R_Loss Spiegel) * eta_SWR_ant, R_R in free space.",
            [fmt_percent(m.eta_mirror * 100) for m in measurements],
            [m.eta_mirror > 1 for m in measurements],
            "eff-row",
        ),
        (
            "<i>R</i><sub>R</sub> Boden angepasst",
            "Ohm",
            f"Radiation resistance above real ground, {soil} (radiation_resistance.py).",
            [fmt_r(m.ground.radiated_ohm) for m in measurements],
            [False for _ in measurements],
            "",
        ),
        (
            "<i>R</i><sub>E</sub> Boden angepasst",
            "Ohm",
            f"Environment: loss in the ground, taken out of the near field, {soil} (radiation_resistance.py).",
            [fmt_r(m.ground.environment_ohm) for m in measurements],
            [False for _ in measurements],
            "",
        ),
        (
            "<i>R</i><sub>ant</sub> Boden angepasst",
            "Ohm",
            "Loss of the antenna alone: R_ant = R_L + R_C = R_T - R_R - R_E.",
            [fmt_r(m.rant_ohm) for m in measurements],
            [m.rant_ohm < 0 for m in measurements],
            "",
        ),
        (
            "<i>R</i><sub>Loss</sub> Boden angepasst",
            "Ohm",
            "Loss resistance: R_Loss = R_L + R_C + R_E = R_T - R_R.",
            [fmt_r(m.rloss_ground_ohm) for m in measurements],
            [m.rloss_ground_ohm < 0 for m in measurements],
            "",
        ),
        (
            "<b>Antenna efficiency <i>η</i> Boden angepasst</b>",
            "<b>%</b>",
            "Efficiency in free space: R_R / (R_R + R_ant) * eta_SWR_ant, R_R in free space.",
            [fmt_percent(m.eta_ground * 100) for m in measurements],
            [m.eta_ground > 1 for m in measurements],
            "eff-row",
        ),
    ]
    return [
        EfficiencyRow(
            label_html=label_html,
            unit_html=unit_html,
            tooltip=tooltip,
            cells=[
                EfficiencyCell(
                    value=value, tooltip=tooltip, css_class="val neg" if neg else "val"
                )
                for value, neg in zip(values, negatives, strict=True)
            ],
            css_class=css_class,
        )
        for label_html, unit_html, tooltip, values, negatives, css_class in rows
    ]


def build_table(measurements: list[Measurement]) -> EfficiencyTable:
    """The table of generated_antenna.html, one column per measurement."""
    table = build_efficiency_table(
        band_data_rows=[
            {
                "band": m.band,
                "band_data": m.band_data,
                "file": f"{m.stem}{VALUES_SUFFIX}.py",
                "f0_mhz": m.band_data.f_Hz.value / 1e6,
                "bint": m.band_data.bw262_Hz.value,
                "swr_min_ant": m.band_data.swr_min.value,
                "source_f": m.band_data.f_Hz.source,
                "source_bw": m.band_data.bw262_Hz.source,
                "source_swr": m.band_data.swr_min.source,
            }
            for m in measurements
        ],
        band_order=list(BANDS),
        antenna_data=ANTENNENDATEN,
        link_by_item=lambda item: build_calculator_url_for_antenna_page(
            antenna=ANTENNENDATEN,
            band_data=item["band_data"],  # type: ignore[arg-type]
            output_directory=DIRECTORY_RESULTS,
        ),
        keep_order=True,
    )
    # Insert below the efficiency
    index = next(i for i, row in enumerate(table.rows) if row.css_class == "eff-row")
    table.rows[index + 1 : index + 1] = _ground_rows(measurements)
    return table


def build_band_section(band: str, measurements: list[Measurement]) -> Section:
    return Section(
        band=band,
        title=f"{band}, " + ", ".join(SELECTION.values()),
        svgs=[
            diagrams.draw_rt_diagram(band, measurements),
            diagrams.draw_eta_diagram(band, measurements),
        ],
        header_rows=[
            ("Band", "", [m.band for m in measurements]),
            ("elevation_m", "m", [f"{m.elevation_m:.3f}" for m in measurements]),
        ],
        table=build_table(measurements),
    )


def build_orientation_section(soil: radiation_resistance.Soil) -> Section:
    measurements = read_compare_orientation(soil)
    orientations = [str(m.info["orientation"]) for m in measurements]
    band = measurements[0].band
    return Section(
        band=band,
        title=f"{band}, Vergleich " + " / ".join(orientations),
        svgs=[],
        header_rows=[
            ("Band", "", [m.band for m in measurements]),
            ("elevation_m", "m", [f"{m.elevation_m:.3f}" for m in measurements]),
            ("orientation", "", orientations),
        ],
        table=build_table(measurements),
    )


@dataclasses.dataclass(frozen=True)
class SoilRow:
    """Result of fit_soil for one band"""

    band: str
    sigma_ms_m: str
    epsilon_r: str
    rant_mohm: str
    rant_mean_mohm: str
    deviation_percent: str
    eta_percent: str


def build_soil_row(band: str, measurements: list[Measurement]) -> SoilRow:
    soil = measurements[0].soil
    rant_ohm = mean_rant_ohm(measurements)
    rr_ohm = sum(m.calc.RR_Ohm for m in measurements) / len(measurements)
    at_limit = soil.epsilon_r > 0.99 * SOIL_FIT_MAX.epsilon_r
    return SoilRow(
        band=band,
        sigma_ms_m=f"{soil.sigma_s_m * 1e3:.2g}",
        epsilon_r=f"{soil.epsilon_r:.2g}" + (" (Grenze)" if at_limit else ""),
        rant_mohm=" / ".join(f"{m.rant_ohm * 1e3:.3g}" for m in measurements),
        rant_mean_mohm=f"{rant_ohm * 1e3:.3g}",
        deviation_percent=f"{rant_deviation_rms(measurements) * 100:.1f}",
        eta_percent=f"{100 * rr_ohm / (rr_ohm + rant_ohm):.3g}",
    )


def main() -> None:
    measurements = read_selection()
    assert measurements, f"keine Messungen mit {SELECTION}"

    by_band = group_by_band(measurements)
    orientation_band = read_compare_orientation(radiation_resistance.SOIL)[0].band
    orientation_section = build_orientation_section(by_band[orientation_band][0].soil)
    sections = []
    for band, band_measurements in by_band.items():
        sections.append(build_band_section(band, band_measurements))
        if band == orientation_section.band:
            sections.append(orientation_section)

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(DIRECTORY_RESULTS),
        undefined=jinja2.StrictUndefined,
    )
    css_path = DIRECTORY_REPO / "static/css/style_antenna.css"
    html = env.get_template("results.jinja2").render(
        title=f"{ANTENNENDATEN.antenna_label}: Einfluss der Höhe",
        css_rel=Path(os.path.relpath(css_path, DIRECTORY_RESULTS)).as_posix(),
        rr_svg=diagrams.draw_rr_diagram(measurements),
        soil_label=radiation_resistance.SOIL.label,
        soil_rows=[build_soil_row(band, ms) for band, ms in by_band.items()],
        sections=sections,
        proposal_heights=[
            (f"{h_m:.2f}", f"{proposals.loop_bottom_m(h_m):.2f}")
            for h_m in proposals.ELEVATIONS_M
        ],
        proposals=proposals.build_proposals(),
    )
    filename = DIRECTORY_RESULTS / "results.html"
    filename.write_text(html, encoding="utf-8")
    print(f"Written: {filename}")


if __name__ == "__main__":
    main()
