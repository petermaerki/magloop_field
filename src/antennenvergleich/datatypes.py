"""Shared antenna data structures and discovery logic."""

import enum
import json
from dataclasses import dataclass, field
from pathlib import Path

from antennenvergleich.constants_s1p import (
    CAP_VALUES_TAGS,
    DIRECTORY_S1P_RESULTS,
    MEASUREMENTS_SUBDIR,
    MEASUREMENT_INFO_EXTENSION,
    SKIP_VALUES_FILENAME_SUFFIX,
    VALUES_SUFFIX,
)

VNA_STANDARD_CABLES = (
    "Common-mode choke at the antenna: "
    '<a href="http://www.positron.ch/rf/choke_simple">'
    "positron.ch/rf/choke_simple</a><br>"
    "Used cables: 80 cm RG400 (including the choke) and 10 m LMR195."
)
INDUCTIVITY_ACCEPTED = "This is considered a small deviation and is accepted."


def _is_cap_values_file(path: Path) -> bool:
    stem_u = path.stem.upper()
    return any(tag in stem_u for tag in CAP_VALUES_TAGS)


def skip_on_overview(antenna_dir: Path, values_path: Path) -> bool:
    """
    Return "skip_on_overview" from the .json file next to the .s1p file.

    Without .json file, or if the key is missing: False.
    """
    rel_parent = values_path.relative_to(antenna_dir / DIRECTORY_S1P_RESULTS).parent
    stem = values_path.stem.removesuffix(VALUES_SUFFIX)
    info_path = (
        antenna_dir
        / MEASUREMENTS_SUBDIR
        / rel_parent
        / f"{stem}{MEASUREMENT_INFO_EXTENSION}"
    )
    if not info_path.is_file():
        return False

    try:
        info = json.loads(info_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{info_path}: invalid json: {exc}") from exc
    if not isinstance(info, dict):
        raise ValueError(f"{info_path}: must contain a json object")

    skip = info.get("skip_on_overview", False)
    if not isinstance(skip, bool):
        raise ValueError(f"{info_path}: skip_on_overview must be true or false")
    return skip


class VnaCalibration(enum.StrEnum):
    ANTENNA_FEED_POINT = "antenna_feed_point"
    AT_VNA = "at_vna"


class FloatText:
    """Ein Messwert oder Spezifikationswert mit Quellenangabe."""

    def __init__(self, value: float | int, source: str) -> None:
        assert isinstance(value, float | int)
        assert isinstance(source, str)
        self.value = float(value)
        self.source = source


class IntText:
    """Ein ganzzahliger Wert oder Spezifikationswert mit Quellenangabe."""

    def __init__(self, value: int, source: str) -> None:
        assert isinstance(value, int)
        assert isinstance(source, str)
        self.value = value
        self.source = source


@dataclass(frozen=True)
class BandData:
    """Messdaten für ein Frequenzband."""

    f_Hz: FloatText
    bw262_Hz: FloatText
    swr_min: FloatText


@dataclass(frozen=True)
class AntennaPlusDirectory:
    antenna: "Antenna"
    directory: Path

    def enrich_s1p(self) -> None:
        """
        Append fitted S1P band data from this antenna's s1p_results files.

        Measurements with "skip_on_overview": true are left out.
        """
        from antennenvergleich.datatypes_s1p import S1pValues

        for values_path in self._iter_values_files(self.directory):
            if skip_on_overview(self.directory, values_path):
                continue
            values = S1pValues.read_values_file(values_path)
            if values.model is None:
                continue
            self.antenna.bands.append(values.band_data)

    @staticmethod
    def _iter_values_files(antenna_dir: Path):
        results_dir = antenna_dir / DIRECTORY_S1P_RESULTS
        if not results_dir.is_dir():
            return

        for values_path in sorted(results_dir.rglob(f"*{VALUES_SUFFIX}.py")):
            if values_path.name.endswith(SKIP_VALUES_FILENAME_SUFFIX):
                continue
            if _is_cap_values_file(values_path):
                continue
            yield values_path


@dataclass(frozen=True)
class Antenna:
    """Antennendaten: Geometrie und gemessene/herstellerangegebene Bandbreiten pro Band."""

    D_m: FloatText
    d_m: FloatText
    n: IntText
    p_m: FloatText
    info_str: str
    info_environment_str: str
    info_conductor_str: str
    info_capacitor_str: str
    powerPfwd_W: FloatText
    color: str | None = None
    dashed: bool = False
    name: str = ""
    call: str = ""
    selection_brand: str = "-"
    selection_location: str = "-"
    selection_name: str = "-"
    info_thanks_str: str = ""
    vna_calibration: VnaCalibration = VnaCalibration.AT_VNA
    vna_device_str: str = ""
    vna_cable: str = VNA_STANDARD_CABLES
    measurement_html: str | None = None
    environment_html: str | None = None
    antenna_build_html: str | None = None
    vna_remarks_html: str | None = None
    final_remarks_html: str | None = None
    template_vars_dict: dict[str, str] = field(default_factory=dict)
    overview_pictures: tuple[str, ...] = field(default_factory=tuple)
    inductivity_pictures: tuple[str, ...] = field(default_factory=tuple)
    inductivity_accepted: str = INDUCTIVITY_ACCEPTED
    inductivity_pictures_caption_str: str = ""
    bands: list[BandData] = field(default_factory=list)
    bandwidth_source_str: str | None = None
    bandwidth_source_tooltip_str: str | None = None
    ctl_draft: bool = False

    def __post_init__(self) -> None:
        value = self.vna_calibration

        def assert_selection(v: str) -> None:
            assert v == v.strip(), self.antenna_label
            assert len(v) > 0, self.antenna_label

        assert_selection(self.selection_brand)
        assert_selection(self.selection_name)
        assert_selection(self.selection_location)

        assert isinstance(self.vna_device_str, str)
        assert isinstance(self.measurement_html, str | None)
        assert isinstance(self.environment_html, str | None)
        assert isinstance(self.antenna_build_html, str | None)
        assert isinstance(self.vna_remarks_html, str | None)
        assert isinstance(self.final_remarks_html, str | None)

        if isinstance(value, str):
            try:
                object.__setattr__(self, "vna_calibration", VnaCalibration(value))
            except ValueError as exc:
                raise ValueError(
                    "vna_calibration must be 'antenna_feed_point' or 'at_vna'"
                ) from exc
        elif not isinstance(value, VnaCalibration):
            raise TypeError("vna_calibration must be VnaCalibration or str")

    @property
    def antenna_label(self) -> str:
        return " ".join(
            (
                self.selection_brand,
                self.selection_name,
                self.selection_location,
            )
        )
