import dataclasses
import re
from collections.abc import Callable
from decimal import Decimal, ROUND_HALF_UP

from magloop_field.calculations import AntennaCalculator as FieldAntennaCalculator

from .constants import (
    C_LAMBDA_LIMIT_0p1,
    C_LAMBDA_LIMIT_0p2,
    C_LAMBDA_LIMIT_0p3,
)
from .constants_s1p import DIRECTORY_S1P_RESULTS
from .datatypes import Antenna


def _fmt_pico(v: float) -> str:
    """Format capacitance values in picofarad notation with 3 significant digits."""
    value = Decimal(str(v)) * Decimal("1e12")
    if value == 0:
        return "0"

    places = max(0, 3 - value.adjusted() - 1)
    q = Decimal("1").scaleb(-places)
    rounded = value.quantize(q, rounding=ROUND_HALF_UP)
    text = format(rounded, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in {"-0", ""}:
        text = "0"
    return text


ROW_SPECS: list[tuple[str, str, str, str]] = [
    ("Frequency <i>f</i>", "MHz", "f", "Center frequency of the considered band."),
    (
        "C/λ",
        "1",
        "C_lambda",
        "C/λ = π·D·f/c — Loop circumference relative to wavelength. < 0.1: electrically small, calculations reliable. 0.1–0.3: increasing deviation. > 0.3: small-loop approximation questionable.",
    ),
    (
        "Calculation accuracy",
        "",
        "C_lambda_accuracy",
        "Qualitative accuracy of the small-loop approximation based on C/λ.",
    ),
    (
        "Intrinsic bandwidth <i>B</i><sub>int</sub>",
        "kHz",
        "bw",
        "Intrinsic bandwidth of the resonant circuit, often similar to the bandwidth at SWR 2.62.",
    ),
    (
        "Source of B<sub>int</sub>",
        "",
        "source_bw",
        "Source of the intrinsic bandwidth value.",
    ),
    ("Loop diameter <i>D</i>", "m", "D", "Equivalent diameter of the loop."),
    (
        "Conductor diameter <i>d</i>",
        "m",
        "d",
        "Equivalent conductor diameter of the loop.",
    ),
    ("Loop count <i>n</i>", "1", "n", "Number of loop turns."),
    ("Inductance <i>L</i>", "H", "L", "Calculated inductance of the loop."),
    (
        "Capacitance <i>C</i>",
        "pF",
        "C",
        "Required resonance capacitance at the band frequency.",
    ),
    (
        "Unloaded Q<sub>0</sub>",
        "1",
        "Q0",
        "Unloaded Q factor, estimated from f / bandwidth.",
    ),
    (
        "Damping resistance <i>R</i><sub>T</sub>",
        "Ohm",
        "RT",
        "Total damping resistance of the resonant circuit.",
    ),
    (
        "Radiation resistance <i>R</i><sub>R</sub>",
        "Ohm",
        "RR",
        "Equivalent radiation resistance of the antenna.",
    ),
    (
        "Loss resistance <i>R</i><sub>Loss</sub>",
        "Ohm",
        "RLoss",
        "Loss resistance: R_T - R_R.",
    ),
    (
        "Power to antenna <i>P</i><sub>fwd</sub>",
        "W",
        "P",
        "Power towards the antenna feed point<br>(forward power after cable losses; a portion may be reflected due to SWR mismatch).",
    ),
    ("swr_min_ant", "1", "swr_min", "Minimales SWR am Antennenfusspunkt."),
    (
        "eta<sub>SWR_ant</sub>",
        "%",
        "eta_swr",
        "Mismatch efficiency from swr_min_ant: eta = 4*SWR/(1+SWR)^2.",
    ),
    (
        "Power antenna load <i>P</i><sub>load</sub>",
        "W",
        "Pload",
        "Power in antenna load: P_load = P_fwd * eta_SWR_ant.",
    ),
    (
        "<b>Antenna efficiency <i>η</i></b>",
        "<b>%</b>",
        "eta",
        "Total efficiency: (R_R / R_T) * eta_SWR_ant.",
    ),
    (
        "Loop current <i>I</i> rms",
        "A",
        "I",
        "Loop current at the reference power.",
    ),
    (
        "Loop voltage <i>U</i><sub>loop</sub> rms",
        "V",
        "U",
        "Voltage across the loop at resonance.",
    ),
    (
        "Magnetic dipole moment <i>m</i>",
        "A m²",
        "m",
        "Magnetic dipole moment of the loop.",
    ),
]

MERGED_SINGLE_VALUE_KEYS = {"D", "d", "n", "L"}


def _c_lambda_css(calc: FieldAntennaCalculator) -> str:
    """CSS class for the C/λ cell based on the four colour zones."""
    val = calc.C_lambda
    if val < C_LAMBDA_LIMIT_0p1:
        return "val"
    if val < C_LAMBDA_LIMIT_0p2:
        return "val clambda-0p1"
    if val < C_LAMBDA_LIMIT_0p3:
        return "val clambda-0p2"
    return "val clambda-0p3"


def _c_lambda_accuracy_text(calc: FieldAntennaCalculator) -> str:
    val = calc.C_lambda
    if val < C_LAMBDA_LIMIT_0p1:
        return "accurate"
    if val < C_LAMBDA_LIMIT_0p2:
        return "moderate"
    if val < C_LAMBDA_LIMIT_0p3:
        return "reduced"
    return "questionable"


def _c_lambda_accuracy_tooltip(calc: FieldAntennaCalculator) -> str:
    val = calc.C_lambda
    if val < C_LAMBDA_LIMIT_0p1:
        return f"C/λ = {val:.4f} < {C_LAMBDA_LIMIT_0p1}: electrically small loop, small-loop approximation reliable."
    if val < C_LAMBDA_LIMIT_0p2:
        return f"C/λ = {val:.4f} ({C_LAMBDA_LIMIT_0p1}–{C_LAMBDA_LIMIT_0p2}): minor deviations from small-loop model expected."
    if val < C_LAMBDA_LIMIT_0p3:
        return f"C/λ = {val:.4f} ({C_LAMBDA_LIMIT_0p2}–{C_LAMBDA_LIMIT_0p3}): noticeable deviations from small-loop model."
    return f"C/λ = {val:.4f} ≥ {C_LAMBDA_LIMIT_0p3}: approaching resonant size, small-loop approximation unreliable."


def _filename_timestamp_key(file_name: str) -> tuple[int, int, str]:
    match = re.match(r"^(\d{8})_(\d{4})_", file_name)
    if match:
        return (int(match.group(1)), int(match.group(2)), file_name)
    return (99999999, 9999, file_name)


@dataclasses.dataclass(frozen=True)
class EfficiencyCell:
    value: str
    tooltip: str
    css_class: str = "val"
    colspan: int = 1
    href: str | None = None


@dataclasses.dataclass(frozen=True)
class EfficiencyRow:
    label_html: str
    unit_html: str
    tooltip: str
    cells: list[EfficiencyCell]
    css_class: str = ""


@dataclasses.dataclass(frozen=True)
class EfficiencyTable:
    """columns: one band label per column."""

    columns: list[str]
    rows: list[EfficiencyRow]
    empty_message: str


def fmt_r(v: float) -> str:
    av = abs(v)
    if av < 1e-5:
        return f"{v:.2e}"
    if av < 1e-3:
        return f"{v:.6f}"
    if av < 1e-2:
        return f"{v:.5f}"
    if av < 0.1:
        return f"{v:.4f}"
    return f"{v:.3f}"


def fmt_percent(v: float) -> str:
    av = abs(v)
    if av >= 100:
        return f"{v:.0f}"
    if av >= 10:
        return f"{v:.1f}"
    if av >= 1:
        return f"{v:.2f}"
    return f"{v:.3f}"


def _calc_for_item(
    item: dict[str, object], antenna_data: Antenna | None
) -> FieldAntennaCalculator | None:
    if antenna_data is None:
        return None
    f0_mhz = item.get("f0_mhz")
    bw_hz = item.get("bint")
    swr_min = item.get("swr_min_ant")
    if not (
        isinstance(f0_mhz, (int, float))
        and isinstance(bw_hz, (int, float))
        and isinstance(swr_min, (int, float))
    ):
        return None
    try:
        return FieldAntennaCalculator(
            D_m=antenna_data.D_m.value,
            d_m=antenna_data.d_m.value,
            n=antenna_data.n.value,
            p_m=antenna_data.p_m.value,
            swr_min=float(swr_min),
            f_Hz=float(f0_mhz) * 1e6,
            bw262_Hz=float(bw_hz),
            powerPfwd_W=antenna_data.powerPfwd_W.value,
        )
    except Exception:
        return None


def _value_source(
    item: dict[str, object],
    key: str,
    calc: FieldAntennaCalculator | None,
    antenna_data: Antenna | None,
) -> str:
    file_name = str(item.get("file") or "")
    if key == "D":
        if antenna_data is None:
            return file_name
        return antenna_data.D_m.source
    if key == "d":
        if antenna_data is None:
            return file_name
        return antenna_data.d_m.source
    if key == "n":
        if antenna_data is None:
            return file_name
        return antenna_data.n.source
    if key == "f":
        return str(item["source_f"])
    if key == "C_lambda":
        return "Computed: C/λ = π·D·f/c"
    if key == "C_lambda_accuracy":
        if calc is None:
            return "Computed: C/λ = π·D·f/c"
        return _c_lambda_accuracy_tooltip(calc)
    if key == "bw":
        return str(item["source_bw"])
    if key == "swr_min":
        return str(item["source_swr"])
    if key == "eta_swr":
        return f"[{file_name}] Computed from swr_min_ant: eta = 4*SWR/(1+SWR)^2."
    if key == "Pload":
        return f"[{file_name}] Computed from P_fwd and swr_min."
    if key == "P":
        if antenna_data is None:
            return file_name
        return antenna_data.powerPfwd_W.source
    if key in {"L", "C", "Q0", "RT", "RR", "RLoss", "eta", "I", "U", "m"}:
        return (
            "Computed from geometry and measurement data."
            if calc is not None
            else file_name
        )
    return file_name


def _format_value(calc: FieldAntennaCalculator | None, key: str) -> str:
    if calc is None:
        return "-"
    if key == "D":
        return f"{calc.D_m:.3f}"
    if key == "d":
        return f"{calc.d_m:.3f}"
    if key == "n":
        return f"{calc.n:.0f}"
    if key == "f":
        return f"{calc.f_Hz / 1e6:.3f}"
    if key == "C_lambda":
        return f"{calc.C_lambda:.2f}"
    if key == "C_lambda_accuracy":
        return _c_lambda_accuracy_text(calc)
    if key == "bw":
        return f"{calc.bw262_Hz / 1e3:.1f}"
    if key == "P":
        return f"{calc.powerPfwd_W:.0f}"
    if key == "L":
        return f"{calc.L_H:.2e}"
    if key == "C":
        return _fmt_pico(calc.C_F)
    if key == "Q0":
        return f"{calc.Q0:.0f}"
    if key == "RT":
        return fmt_r(calc.RT_Ohm)
    if key == "RR":
        return fmt_r(calc.RR_Ohm)
    if key == "RLoss":
        return fmt_r(calc.RLoss_Ohm)
    if key == "swr_min":
        return f"{calc.swr_min:.2f}"
    if key == "eta_swr":
        return fmt_percent(calc.eta_SWR_ant * 100)
    if key == "Pload":
        return f"{calc.powerPload_W:.0f}"
    if key == "eta":
        return fmt_percent(calc.eta * 100)
    if key == "I":
        return f"{calc.I_main_loop_A:.2f}"
    if key == "U":
        return f"{calc.U_loop_V:.0f}"
    if key == "m":
        return f"{calc.m_Am2:.3f}"
    return "-"


def build_efficiency_table(
    band_data_rows: list[dict[str, object]],
    band_order: list[str],
    antenna_data: Antenna | None,
    link_by_item: Callable[[dict[str, object]], str] | None = None,
    keep_order: bool = False,
) -> EfficiencyTable:
    """keep_order: columns in the order of band_data_rows, instead of band and time."""
    if keep_order:
        sorted_band_items = list(band_data_rows)
    else:
        sorted_band_items = sorted(
            band_data_rows,
            key=lambda x: (
                band_order.index(str(x["band"]))
                if str(x["band"]) in band_order
                else 999,
                _filename_timestamp_key(str(x.get("file") or "")),
                float(x["f0_mhz"]) if isinstance(x["f0_mhz"], (int, float)) else 0.0,
            ),
        )

    seen: dict[str, int] = {}
    band_columns: list[str] = []
    for item in sorted_band_items:
        base = str(item["band"])
        count = seen.get(base, 0) + 1
        seen[base] = count
        band_columns.append(base if count == 1 else f"{base} #{count}")

    rows: list[EfficiencyRow] = []
    for label_html, unit_html, key, tooltip in ROW_SPECS:
        cells: list[EfficiencyCell] = []
        if key == "source_bw":
            if antenna_data is None:
                source_value = "-"
                source_tooltip = "-"
            else:
                source_value = str(antenna_data.bandwidth_source_str or "-")
                source_tooltip = str(
                    antenna_data.bandwidth_source_tooltip_str or source_value
                )
            cells.append(
                EfficiencyCell(
                    value=source_value,
                    tooltip=source_tooltip,
                    css_class="val merged",
                    colspan=len(sorted_band_items) if sorted_band_items else 1,
                )
            )
        elif key in MERGED_SINGLE_VALUE_KEYS and sorted_band_items:
            first_item = sorted_band_items[0]
            first_calc = _calc_for_item(first_item, antenna_data)
            cells.append(
                EfficiencyCell(
                    value=_format_value(first_calc, key),
                    tooltip=_value_source(first_item, key, first_calc, antenna_data),
                    css_class="val merged",
                    colspan=len(sorted_band_items),
                )
            )
        else:
            for item in sorted_band_items:
                calc = _calc_for_item(item, antenna_data)
                css = "val"
                if key == "RLoss" and calc is not None and calc.RLoss_Ohm < 0:
                    css += " neg"
                if key == "eta" and calc is not None and (calc.eta * 100) > 100:
                    css += " neg"
                if key == "C_lambda_accuracy" and calc is not None:
                    css = _c_lambda_css(calc)
                cells.append(
                    EfficiencyCell(
                        value=_format_value(calc, key),
                        tooltip=_value_source(item, key, calc, antenna_data),
                        css_class=css,
                    )
                )
        rows.append(
            EfficiencyRow(
                label_html=label_html,
                unit_html=unit_html,
                tooltip=tooltip,
                cells=cells,
                css_class="eff-row" if key == "eta" else "",
            )
        )

    if link_by_item is not None and sorted_band_items:
        rows.append(
            EfficiencyRow(
                label_html="Link to calculator",
                unit_html="",
                tooltip="Direct link to calculator using the same parameters as this column.",
                cells=[
                    EfficiencyCell(
                        value="calculator",
                        tooltip="Open calculator with this band parameters.",
                        href=link_by_item(item),
                    )
                    for item in sorted_band_items
                ],
            )
        )

    return EfficiencyTable(
        columns=band_columns,
        rows=rows,
        empty_message=f"Keine Banddaten vorhanden ({DIRECTORY_S1P_RESULTS} fehlt oder ist leer).",
    )
