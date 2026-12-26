"""Structured data for the selfmade loop hans1 of HB9JNM. Draft, no measurements yet."""

from antennenvergleich.datatypes import Antenna, FloatText, IntText, VnaCalibration

ANTENNENDATEN = Antenna(
    ctl_draft=True,
    dashed=False,
    selection_brand="Selfmade",
    selection_location="HB9JNM",
    selection_name="hans1 draft",
    vna_calibration=VnaCalibration.ANTENNA_FEED_POINT,
    vna_device_str="todo",
    D_m=FloatText(1.0, "todo: placeholder, measure"),
    d_m=FloatText(0.02, "todo: placeholder, measure"),
    n=IntText(1, "todo: check"),
    p_m=FloatText(0.0, ""),
    powerPfwd_W=FloatText(100.0, "typical power"),
    info_str="Homebrew loop. todo",
    overview_pictures=(),  # e.g. ("images/overview.jpg",)
    environment_html="environment.html",
    info_environment_str="todo",
    info_conductor_str="todo",
    info_capacitor_str="todo",
    bands=[],
    bandwidth_source_str="S-Parameters",
)
