from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from antennenvergleich import run_0_s1p
from antennenvergleich.datatypes_s1p import AntennaModelFit


def test_make_chart_fits_two_windows_from_raw_data(tmp_path, monkeypatch):
    freqs = np.arange(1e6, 20.1e6, 1e5)
    gamma = np.full(len(freqs), 0.8 + 0j)
    gamma[freqs == 10e6] = 0.1 + 0j
    calls = []

    def fake_fit(f, g, f0, b_tau_s_hint, *, frequency_scale_hz):
        calls.append((f.copy(), f0, b_tau_s_hint, frequency_scale_hz))
        return AntennaModelFit(
            R_res_ohm=1.0,
            L_res_H=1e-6,
            C_res_F=1e-10,
            L_P_H=1e-8,
            f0_Hz=f0,
            Q=f0 / 30000,
            Bint_Hz=30000,
            alpha_db=0.1,
            tau_s=b_tau_s_hint,
            fit_residual=0.0,
            fit_success=True,
            fit_message="test",
            fit_iterations=1,
        )

    delay_ranges = []

    def fake_delay(f, g, f0):
        delay_ranges.append(f.copy())
        return 20e-9, f, np.zeros(len(f)), np.zeros(len(f))

    monkeypatch.setattr(run_0_s1p, "load_s1p", lambda path: (freqs, gamma))
    monkeypatch.setattr(run_0_s1p, "fit_antenna_model", fake_fit)
    monkeypatch.setattr(run_0_s1p, "estimate_b_tau_s", fake_delay)
    monkeypatch.setattr(run_0_s1p, "_calc_impedances_around_resonance", lambda *args: None)

    run_0_s1p.make_chart(Path("measurement.s1p"), tmp_path / "measurement_SMITH.svg")

    assert len(calls) == 2
    assert (calls[0][0][0], calls[0][0][-1]) == (8e6, 12e6)
    assert (calls[1][0][0], calls[1][0][-1]) == (4e6, 16e6)
    np.testing.assert_array_equal(delay_ranges[0], calls[0][0])
    np.testing.assert_array_equal(delay_ranges[1], calls[1][0])
    assert calls[0][1:] == (10e6, 20e-9, 200000.0)
    assert calls[1][1:] == (10e6, 20e-9, 600000.0)
    assert (tmp_path / "measurement_SMITH.svg").exists()
    assert (tmp_path / "measurement_SWR.svg").exists()
    assert (tmp_path / "measurement_DELAY.svg").exists()


def test_decimation_keeps_resonance_even_when_points_are_close():
    freqs = np.array([1e6, 1e6 + 50, 1e6 + 100, 1e6 + 150])
    gamma = np.array([0.8, 0.1, 0.7, 0.8], dtype=complex)
    selected, _ = run_0_s1p.decimation_datapoints(freqs, gamma)
    assert 1e6 + 50 in selected


def test_delay_estimation_works_in_window_narrower_than_100khz():
    freqs = np.linspace(10e6, 10.02e6, 21)
    gamma = 0.8 * np.exp(-2j * 2 * np.pi * freqs * 40e-9)
    delay, used_freqs, _, _ = run_0_s1p.estimate_b_tau_s(freqs, gamma, 10.01e6)
    assert len(used_freqs) >= 3
    assert delay == pytest.approx(40e-9)


def test_fesz_15m_prefit_finds_a_usable_bandwidth():
    path = Path("src/antennen/fesz_0_65_YO2FZT/s1p_measurements/15m_small_12_H_pcb.s1p")
    freqs, gamma = run_0_s1p.load_s1p(path)
    result = run_0_s1p.fit_s1p_windows(freqs, gamma, path.name)
    assert 30e3 < result.model.Bint_Hz < 100e3
    assert len(result.b_tau_freqs_hz) >= 3


def test_model_fit_weights_by_frequency_not_swr(monkeypatch):
    freqs = np.array([9e6, 10e6, 11e6])
    gamma = np.array([0.1 + 0.05j, 0.3 + 0j, 0.8 - 0.05j])
    residuals = []

    def fake_least_squares(residual, x0, **kwargs):
        x = np.array(x0)
        residuals.append(residual(x))
        return SimpleNamespace(
            x=x, cost=0.0, success=True, message="test", nfev=1
        )

    monkeypatch.setattr(run_0_s1p, "least_squares", fake_least_squares)
    run_0_s1p.fit_antenna_model(freqs, gamma, 10e6, frequency_scale_hz=1e6)
    expected_model = run_0_s1p.model_s11(freqs, 0.05, 10e6, 50, 10e-9, 0.2, 0.0)
    difference = expected_model - gamma
    weights = np.array([1 / np.sqrt(2), 1.0, 1 / np.sqrt(2)])
    np.testing.assert_allclose(
        residuals[0], np.r_[weights * difference.real, weights * difference.imag]
    )


def test_model_fit_rejects_invalid_frequency_scale():
    with pytest.raises(ValueError, match="frequency_scale_hz"):
        run_0_s1p.fit_antenna_model(
            np.array([10e6]), np.array([0.1 + 0j]), 10e6, frequency_scale_hz=0
        )
