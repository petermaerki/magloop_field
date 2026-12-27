from types import SimpleNamespace

import pytest

from antennen.decagon.peter_results import proposals, radiation_resistance
from antennen.decagon.peter_results.measurements import (
    Measurement,
    fit_soil,
    mean_rant_ohm,
)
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


def test_mean_rant():
    measurements = [SimpleNamespace(rant_ohm=r) for r in (0.025, 0.027)]
    assert mean_rant_ohm(measurements) == pytest.approx(0.026)


@pytest.mark.parametrize("f_hz", FREQUENCIES_HZ)
@pytest.mark.parametrize("elevation_m", (2.0, 5.0, 30.0))
def test_real_ground_with_perfect_soil_agrees_with_mirror(f_hz, elevation_m):
    perfect = radiation_resistance.Soil(sigma_s_m=1e9, epsilon_r=1)
    ground = radiation_resistance.real_ground_ohm(f_hz, elevation_m, perfect)
    expected = radiation_resistance.rr_ohm(f_hz, elevation_m)
    assert ground.radiated_ohm == pytest.approx(expected, rel=0.005)
    assert ground.environment_ohm == pytest.approx(0, abs=0.005 * expected)


@pytest.mark.parametrize("f_hz", FREQUENCIES_HZ)
def test_real_ground_without_contrast_is_free_space(f_hz):
    # The ground is air: nothing is reflected
    air = radiation_resistance.Soil(sigma_s_m=0, epsilon_r=1)
    ground = radiation_resistance.real_ground_ohm(f_hz, 3.0, air)
    free_ohm = radiation_resistance.rr_ohm(f_hz)
    assert ground.radiated_ohm == pytest.approx(free_ohm, rel=0.005)
    assert ground.environment_ohm == pytest.approx(0, abs=0.005 * free_ohm)


@pytest.mark.parametrize("f_hz", FREQUENCIES_HZ)
def test_real_ground_far_above_is_free_space(f_hz):
    ground = radiation_resistance.real_ground_ohm(f_hz, 1000.0)
    free_ohm = radiation_resistance.rr_ohm(f_hz)
    assert ground.radiated_ohm == pytest.approx(free_ohm, rel=0.02)
    assert ground.environment_ohm == pytest.approx(0, abs=0.005 * free_ohm)


def test_real_ground_elevation_min():
    with pytest.raises(ValueError, match="must be >="):
        radiation_resistance.real_ground_ohm(14e6, 0.8)


def test_proposals():
    assert min(proposals.ELEVATIONS_M) >= radiation_resistance.GROUND_ELEVATION_MIN_M
    rows = proposals.build_proposals()
    assert [row.band for row in rows] == list(proposals.PRIORITIES)
    assert all(len(row.ground_mohm) == len(proposals.ELEVATIONS_M) for row in rows)


def test_fit_soil_finds_the_soil():
    soil = radiation_resistance.Soil(sigma_s_m=0.01, epsilon_r=15)
    f_hz, rant_ohm = 14.18e6, 0.045
    fitted = fit_soil(
        [
            Measurement(
                stem="",
                info={"elevation_m": h_m},
                band_data=None,
                calc=SimpleNamespace(
                    f_Hz=f_hz,
                    RT_Ohm=rant_ohm
                    + radiation_resistance.real_ground_ohm(f_hz, h_m, soil).total_ohm,
                ),
                rr_mirror_ohm=0.0,
            )
            for h_m in (1.0, 2.1, 3.0, 4.4, 5.75)
        ]
    )
    assert fitted.sigma_s_m == pytest.approx(soil.sigma_s_m, rel=0.02)
    assert fitted.epsilon_r == pytest.approx(soil.epsilon_r, rel=0.02)
