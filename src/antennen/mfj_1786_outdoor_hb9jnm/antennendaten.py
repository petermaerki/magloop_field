"""Structured data for the commercial loop MFJ-1786 of HB9JNM, outdoor."""

from antennenvergleich.constants import HB9JNM, MFJ_1786_HB9JNM
from antennenvergleich.datatypes import Antenna

ANTENNENDATEN = Antenna(
    # ctl_draft=True,
    dashed=False,
    selection_brand="MFJ",
    selection_location="HB9JNM",
    selection_name="1786_out",
    vna_calibration=MFJ_1786_HB9JNM.vna_calibration,
    vna_device_str=MFJ_1786_HB9JNM.vna_device_str,
    vna_cable="Used cable: about 16 m RG58, no common-mode choke.",
    D_m=MFJ_1786_HB9JNM.D_m,
    d_m=MFJ_1786_HB9JNM.d_m,
    n=MFJ_1786_HB9JNM.n,
    p_m=MFJ_1786_HB9JNM.p_m,
    powerPfwd_W=MFJ_1786_HB9JNM.powerPfwd_W,
    info_str="Commercial loop MFJ-1786 Super Hi-Q, 10 MHz to 30 MHz, remote tuning. Probably purchased around 2009.",
    overview_pictures=("images/20261228_overview.jpg",),
    antenna_build_html="antenna_build.html",
    environment_html="environment.html",
    final_remarks_html="final_remarks.html",
    info_environment_str="Outdoor, on a short mast at a metal railing next to the house.",
    info_conductor_str=MFJ_1786_HB9JNM.info_conductor_str,
    info_capacitor_str="Variable capacitor, welded construction.",
    info_thanks_str=HB9JNM.info_thanks_str,
    bands=[],
    bandwidth_source_str="S-Parameters",
)
