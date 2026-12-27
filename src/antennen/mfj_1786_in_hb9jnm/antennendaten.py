"""Structured data for the commercial loop MFJ-1786 of HB9JNM, indoor. Draft, no measurements yet."""

from antennenvergleich.datatypes import Antenna, FloatText, IntText, VnaCalibration

ANTENNENDATEN = Antenna(
    ctl_draft=True,
    dashed=False,
    selection_brand="MFJ",
    selection_location="HB9JNM",
    selection_name="1786 indoor draft",
    vna_calibration=VnaCalibration.ANTENNA_FEED_POINT,
    vna_device_str="todo",
    D_m=FloatText(0.914, "MFJ manual: 36 inches in diameter"),
    d_m=FloatText(0.027, "todo: placeholder, measure"),
    n=IntText(1, ""),
    p_m=FloatText(0.0, ""),
    powerPfwd_W=FloatText(150.0, "MFJ manual: maximum 150 W"),
    info_str="Commercial loop MFJ-1786 Super Hi-Q, 10 MHz to 30 MHz, remote tuning.",
    overview_pictures=(),  # e.g. ("images/overview.jpg",)
    environment_html="environment.html",
    info_environment_str="Indoor. todo: room, height, distance to walls and ceiling",
    info_conductor_str="Round aluminum pipe, welded joints.",
    info_capacitor_str="Variable capacitor, welded construction.",
    bands=[],
    bandwidth_source_str="S-Parameters",
)
