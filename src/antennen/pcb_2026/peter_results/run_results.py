"""Generate results.html and its diagrams. Start it directly (VSCode: ▶).

Per band: R_T and eta versus elevation_m, and the efficiency table.
R_R is given in free space and above 100 % reflecting ground (radiation_resistance.py).

Uses the fitted values in s1p_results: run run_build_this.py first if the
.s1p files have changed.
"""

from __future__ import annotations

import dataclasses
import os
from pathlib import Path

import jinja2

from antennen.pcb_2026.antennendaten import ANTENNENDATEN
from antennen.pcb_2026.peter_results import diagrams
from antennen.pcb_2026.peter_results.measurements import (
    Measurement,
    SELECTION,
    group_by_band,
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


def _mirror_rows(measurements: list[Measurement]) -> list[EfficiencyRow]:
    """Additional table rows: R_R above 100 % reflecting ground."""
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
            "Total efficiency: (R_R Spiegel / R_T) * eta_SWR_ant.",
            [fmt_percent(m.eta_mirror * 100) for m in measurements],
            [m.eta_mirror > 1 for m in measurements],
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
    table.rows[index + 1 : index + 1] = _mirror_rows(measurements)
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


def build_orientation_section() -> Section:
    measurements = read_compare_orientation()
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


def main() -> None:
    measurements = read_selection()
    assert measurements, f"keine Messungen mit {SELECTION}"

    orientation_section = build_orientation_section()
    sections = []
    for band, band_measurements in group_by_band(measurements).items():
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
        sections=sections,
    )
    filename = DIRECTORY_RESULTS / "results.html"
    filename.write_text(html, encoding="utf-8")
    print(f"Written: {filename}")


if __name__ == "__main__":
    main()
