from types import SimpleNamespace

import pytest

from antennen.pcb_2026.peter_results import radiation_resistance
from antennen.pcb_2026.peter_results.measurements import fit_rloss
from magloop_field.calculations import AntennaCalculator

FREQUENCIES_HZ = (7.08e6, 14.18e6, 28.85e6)


def test_small_loop_limits():
    # Vertical loop on the ground: twice the free space value
    assert radiation_resistance.rr_factor_small_loop(0.01, 7e6) == pytest.approx(
        2, abs=1e-3
    )
    assert radiation_resistance.rr_factor_small_loop(1e5, 7e6) == pytest.approx(
        1, abs=1e-3
    )


@pytest.mark.parametrize("f_hz", FREQUENCIES_HZ)
def test_free_space_agrees_with_calculator(f_hz):
    calc = AntennaCalculator(
        D_m=radiation_resistance.D_M,
        d_m=radiation_resistance.CONDUCTOR_D_M,
        n=1,
        swr_min=1.0,
        f_Hz=f_hz,
        bw262_Hz=1e4,
        powerPfwd_W=100.0,
    )
    assert radiation_resistance.rr_ohm(f_hz) == pytest.approx(calc.RR_Ohm, rel=0.02)


@pytest.mark.parametrize("f_hz", FREQUENCIES_HZ)
def test_far_above_ground_is_free_space(f_hz):
    assert radiation_resistance.rr_ohm(f_hz, 2000.0) == pytest.approx(
        radiation_resistance.rr_ohm(f_hz), rel=0.01
    )


@pytest.mark.parametrize("elevation_m", (1.0, 2.0, 3.0, 5.0))
def test_tiny_loop_agrees_with_formula(monkeypatch, elevation_m):
    monkeypatch.setattr(radiation_resistance, "D_M", 0.0125)
    monkeypatch.setattr(radiation_resistance, "CONDUCTOR_D_M", 0.0005)
    f_hz = 28.85e6
    factor = radiation_resistance.rr_ohm(
        f_hz, elevation_m
    ) / radiation_resistance.rr_ohm(f_hz)
    expected = radiation_resistance.rr_factor_small_loop(elevation_m, f_hz)
    assert factor == pytest.approx(expected, rel=0.01)


def test_loop_must_not_touch_ground():
    with pytest.raises(ValueError, match="touches the ground"):
        radiation_resistance.rr_ohm(14e6, 0.3)


def test_fit_rloss():
    measurements = [
        SimpleNamespace(elevation_m=h, rloss_mirror_ohm=0.025 + 0.04 / h**3)
        for h in (2.0, 3.0, 4.0, 6.0)
    ]
    r_antenna_ohm, k = fit_rloss(measurements)
    assert r_antenna_ohm == pytest.approx(0.025)
    assert k == pytest.approx(0.04)
