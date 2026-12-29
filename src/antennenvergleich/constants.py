import pathlib
import sys
from math import pi, sqrt
from types import SimpleNamespace

from antennenvergleich.datatypes import Antenna, FloatText, IntText, VnaCalibration

IS_PYODIDE = sys.platform == "emscripten"

DIRECTORY_OF_THIS_FILE = pathlib.Path(__file__).parent
DIRECTORY_REPO = DIRECTORY_OF_THIS_FILE.parent.parent
if not IS_PYODIDE:
    assert (DIRECTORY_REPO / "README.md").is_file(), str(DIRECTORY_REPO)
DIRECTORY_SRC = DIRECTORY_OF_THIS_FILE.parent
if not IS_PYODIDE:
    assert DIRECTORY_SRC.name == "src"

RUFF_BIN = DIRECTORY_SRC.parent / ".venv" / "bin" / "ruff"

ANTENNENDATEN_FILENAME = "antennendaten.py"

VNA_PETER_INFO_V4 = "NanoVNA V2 Plus4"
VNA_PETER_INFO_SAA2 = "NanoVNA SAA2"

AUTOR_STR = "2026 Peter Märki (HB9ISP). This project is created in my free time and has no commercial background. Provided without warranty of any kind. Feedback is welcome."

C_LIGHT_MS = 299792458.0
"""
m/s
"""

C_LAMBDA_LIMIT_0p1 = 0.1
"""C/λ < this → (electrically very small loop)."""
C_LAMBDA_LIMIT_0p2 = 0.2
C_LAMBDA_LIMIT_0p3 = 0.3

BANDS = f_hz_by_band_name = {
    "70cm": 435_000_000,
    "2m": 145_000_000,
    "6m": 51_000_000,
    "10m": 28_500_000,
    "12m": 24_940_000,
    "15m": 21_200_000,
    "17m": 18_120_000,
    "20m": 14_150_000,
    "30m": 10_100_000,
    "40m": 7_100_000,
    "60m": 5_350_000,
    "80m": 3_650_000,
    "160m": 1_840_000,
}

_power_standard_Pfwd_W = 100.0

PETER_TUBBY = Antenna(
    name="Tubby Peter Outdoor",
    call="HB9ISP",
    D_m=FloatText(
        1.0063,
        "[Maerki2026] paper sec. 'Key Parameters': equivalent diameter 1.014 m (rechteckige Schleife 0.95 m × 0.85 m)",
    ),
    d_m=FloatText(
        0.100, "[Maerki2026] paper sec. 'Key Parameters': tubing diameter 100 mm"
    ),
    n=IntText(1, ""),
    p_m=FloatText(0.0, ""),
    powerPfwd_W=FloatText(_power_standard_Pfwd_W, "typical power"),
    info_str="Homebrew rectangular loop made of thick copper tubing with vacuum capacitors, 10 m to 160 m.",
    info_environment_str="",
    info_conductor_str="Copper tube 100mm",
    info_capacitor_str="Vacuum Capacitor",
)

FESZ = Antenna(
    call="YO2FZT",
    selection_location="YO2FZT",
    D_m=FloatText(0.0, ""),
    d_m=FloatText(0.0, ""),
    n=IntText(1, ""),
    p_m=FloatText(0.0, ""),
    powerPfwd_W=FloatText(
        5.0,
        "EMail 2026-11-21  I use 5W since that is all I have. Limit is definitely higher.",
    ),
    info_str="Homebrew 10mm coax loop with butterfly capacitor made from PCB boards.",
    info_environment_str="Indoors, about 1.5 m from the walls made from reinforced concrete.",
    info_capacitor_str="Butterfly air capacitor made from PCB boards.",
    vna_device_str="LiteVNA64",
    info_thanks_str="Many thanks to Fesz for providing the measurement data and for the countless constructive emails.",
    info_conductor_str="",
    vna_cable="",
)

_PCB_HOEHE_M = 0.1
_LEITERPAKET_BREITE_M = 0.052
PETER_DECAGON = Antenna(
    name="decagon",
    call="HB9ISP",
    D_m=FloatText(
        0.7,
        "temporaerer Wert grob geschaetzt aus Berechnung",
    ),
    d_m=FloatText(
        2 * (_PCB_HOEHE_M + _LEITERPAKET_BREITE_M) / pi,
        "äquiv. Rohrdurchmesser = Umfang/pi",
    ),
    n=IntText(1, ""),
    p_m=FloatText(0.0, ""),
    powerPfwd_W=FloatText(_power_standard_Pfwd_W, "typical power"),
    info_str="Homebrew loop from pcb boards. Air capacitor.",
    info_environment_str="",
    info_conductor_str="PCB boards 100mm wide, 35 um copper.",
    info_capacitor_str="Air capacitor made from PCB boards.",
)


_STEALTH_AREA_CAP_ZUSAMMEN_M2 = 0.328
"""AREA gemessen mit freecad ab Geometrie Prospekt C voll zusammen"""
_STEALTH_AREA_CAP_M2 = 0.016
"""AREA gemessen mit freecad ab Geometrie Prospekt nur C etwas geoeffnet"""
_STEALTH_AREA_M2 = _STEALTH_AREA_CAP_ZUSAMMEN_M2 + _STEALTH_AREA_CAP_M2
_STEALTH_PROFILE_W_MM = 60
_STEALTH_PROFILE_H_MM = 20

_MAZZONI_CONDUCTOR_BABY_MIDI = (
    "Aluminium tube, 2 mm wall thickness, bare untreated surface."
)
_MAZZONI_CAPACITOR_BABY_MIDI = "Variable air capacitor; the plate stack at the top of the antenna is telescoped in and out."
_MAZZONI_environment = "Unknown, values from datasheet."
_MAZZONI_INFO = "Widely used antenna from the manufacturer Mazzoni, Italy."
_MAZZONI_BANDWIDTH_SOURCE_STR = "Datasheet"
_MAZZONI_BANDWIDTH_TOOLTIP_STR = "Bandwidth from the datasheet; the exact measurement method, instrument, and environment are unknown."

MAZZONI_STEALTH = SimpleNamespace(
    D_m=FloatText(
        2 * sqrt(_STEALTH_AREA_M2 / pi),
        "[MaerkiMD] Stealth: äquiv. Durchmesser = 2*sqrt(A/pi) mit A = 0.328 m^2 aus [MaerkiFCAD]",
    ),
    d_m=FloatText(
        2 * (_STEALTH_PROFILE_W_MM + _STEALTH_PROFILE_H_MM) / pi / 1000,
        "[MaerkiMD] Stealth: äquiv. Rohrdurchmesser = Umfang/pi, rechteckiges Profil 60 × 20 mm, 2 mm Wandstärke",
    ),
    n=IntText(1, ""),
    p_m=FloatText(0.0, ""),
    powerP_W=FloatText(_power_standard_Pfwd_W, "typical power"),
    info_str=_MAZZONI_INFO,
    info_environment_str=_MAZZONI_environment,
    info_conductor_str="Aluminium rectangular tube, outside 60mm x 20mm, wall 2 mm, painted gray.",
    info_capacitor_str="Air capacitor, aluminum, painted gray",
    bandwidth_source=_MAZZONI_BANDWIDTH_SOURCE_STR,
    bandwidth_source_tooltip_str=_MAZZONI_BANDWIDTH_TOOLTIP_STR,
)

_MIDI_CONDUCTOR_WIDTH_m = 0.076
_MIDI_CONDUCTOR_HEIGT_m = 0.07
_MIDI_CONDUCTOR_AVERAGE_d_m = (_MIDI_CONDUCTOR_WIDTH_m + _MIDI_CONDUCTOR_HEIGT_m) / 2.0


MAZZONI_MIDI = SimpleNamespace(
    # D_m=FloatText(1.925, "[MaerkiMD] MIDI Loop: Durchmesser 1.925 m"),
    # d_m=FloatText(
    #    0.075,
    #    "[MaerkiMD] MIDI Loop: Rohrdurchmesser Ø 75 mm; Quelle unsicher, nicht im offiziellen Datenblatt angegeben, Fussnote [1]",
    # ),
    D_m=FloatText(1.92, "20260820 measured at midi loop HB0SM@ lowest frequency"),
    d_m=FloatText(
        _MIDI_CONDUCTOR_AVERAGE_d_m,
        "20260820 measured at midi loop HB0SM, average width and height",
    ),
    n=IntText(1, ""),
    p_m=FloatText(0.0, ""),
    powerPfwd_W=FloatText(_power_standard_Pfwd_W, "typical power"),
    info_str=_MAZZONI_INFO,
    info_environment_str=_MAZZONI_environment,
    info_conductor_str=_MAZZONI_CONDUCTOR_BABY_MIDI,
    info_capacitor_str=_MAZZONI_CAPACITOR_BABY_MIDI,
    bandwidth_source=_MAZZONI_BANDWIDTH_SOURCE_STR,
    bandwidth_source_tooltip_str=_MAZZONI_BANDWIDTH_TOOLTIP_STR,
)

MAZZONI_BABY = SimpleNamespace(
    # D_m=FloatText(0.95, "[MaerkiMD] Baby Loop: Durchmesser 0.95 m"),
    # d_m=FloatText(0.05, "[MaerkiMD] Baby Loop: Rohrdurchmesser Ø 50 mm"),
    D_m=FloatText(0.94, "20260820 measured at baby loop HB0SM@ lowest frequency"),
    d_m=FloatText(0.0494, "20260820 measured at baby loop HB0SM"),
    n=IntText(1, ""),
    p_m=FloatText(0.0, ""),
    powerPfwd_W=FloatText(_power_standard_Pfwd_W, "typical power"),
    info_str=_MAZZONI_INFO,
    info_environment_str=_MAZZONI_environment,
    info_conductor_str=_MAZZONI_CONDUCTOR_BABY_MIDI,
    info_capacitor_str=_MAZZONI_CAPACITOR_BABY_MIDI,
    bandwidth_source=_MAZZONI_BANDWIDTH_SOURCE_STR,
    bandwidth_source_tooltip_str=_MAZZONI_BANDWIDTH_TOOLTIP_STR,
)

HB9JNM = SimpleNamespace(
    info_thanks_str="Many thanks to Hans for the pleasant conversations and the cauliflower soup.",
)

MFJ_1786_HB9JNM = SimpleNamespace(
    D_m=FloatText(
        0.885,
        "measured by Peter at the outdoor MFJ-1786, tube centre to tube centre (MFJ manual: 36 inches in diameter, probably outer diameter)",
    ),
    d_m=FloatText(0.0267, "MFJ product page: 1.050 inch diameter round radiator"),
    n=IntText(1, ""),
    p_m=FloatText(0.0, ""),
    powerPfwd_W=FloatText(
        50.0, "Hans transmits with up to 50 W (MFJ manual: maximum 150 W)"
    ),
    info_conductor_str="Round aluminum pipe, welded joints.",
    vna_calibration=VnaCalibration.ANTENNA_FEED_POINT,
    vna_device_str="NanoVNA-H4 Lee",
)

DK3SS = SimpleNamespace(
    d_m=FloatText(0.01, "qrz_com_db_DK3SS.pdf"),
    n=IntText(2, "Fotos und Text, 20260808b_email_*.md "),
    p_m=FloatText(0.05, "EMail 20260809"),
    powerPfwd_W=FloatText(10.0, "typical power"),
    info_str="Homebrew copper loop by DK3SS. Two turns; frequency is adjusted by varying the spacing between the turns.",
    info_environment_str="On a table in the middle of an attic apartment room, non-conductive building materials.",
    info_conductor_str="Copper tube 10mm.",
    info_capacitor_str="Ceramic Disc Capacitors.",
    info_thanks_str="Many thanks to Arno for answering my many questions by email.",
)


HB9SM = SimpleNamespace(
    info_environment_str="Indoor, 3rd floor below the roof.",
    info_thanks_str="Many thanks to Stefan for the support and for allowing me to publish these measurement values and supporting documents.",
    vna_calibration=VnaCalibration.ANTENNA_FEED_POINT,
    inductivity_pictures_caption_str=(
        "The switched capacitor is visible in the lower part of the picture.<br>"
        "The connections were temporarily taped to the capacitor plates with yellow tape.<br>"
        "With two switches the two capacitors can be switched in."
    ),
)
