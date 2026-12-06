import ast
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from antennenvergleich import run_0_s1p


class Element:
    def __init__(self):
        self.textContent = ""
        self.innerHTML = ""
        self.hidden = False

    def setAttribute(self, name, value):
        if name == "hidden":
            self.hidden = True

    def removeAttribute(self, name):
        if name == "hidden":
            self.hidden = False


def load_analyzer():
    source = Path("resources/index.py").read_text()
    tree = ast.parse(source)
    names = {"_parse_s1p_text", "_fig_to_svg_str", "_analyze_s1p"}
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    elements = {}
    document = SimpleNamespace(
        getElementById=lambda name: elements.setdefault(name, Element())
    )
    namespace = {"numpy": np, "document": document, "DEVELOPMENT_NUMPY": True}
    exec(compile(ast.Module(body=functions, type_ignores=[]), "resources/index.py", "exec"), namespace)
    return namespace["_analyze_s1p"], elements


def test_s1p_webui_uses_shared_two_stage_fit(monkeypatch):
    analyze, elements = load_analyzer()
    calls = []
    model = SimpleNamespace(
        f0_Hz=10e6, Bint_Hz=30000.0, Q=333.3, R_res_ohm=1.0,
        L_P_H=1e-8, alpha_db=0.1, tau_s=20e-9, fit_residual=0.01,
    )

    def fake_fit(freqs, gamma, filename):
        calls.append((freqs, gamma, filename))
        return SimpleNamespace(
            freqs=freqs, gamma=gamma, mask=np.ones(len(freqs), dtype=bool), model=model
        )

    monkeypatch.setattr(run_0_s1p, "fit_s1p_windows", fake_fit)
    analyze("test.s1p", "# HZ S RI R 50\n9000000 0.8 0\n10000000 0.1 0\n11000000 0.8 0\n")

    assert len(calls) == 1
    np.testing.assert_array_equal(calls[0][0], [9e6, 10e6, 11e6])
    assert calls[0][2] == "test.s1p"
    assert elements["s1p_out_bint_khz"].innerHTML == "30.00"
    assert "<svg" in elements["s1p_smith_chart"].innerHTML
    assert not elements["s1p_result_section"].hidden


def test_s1p_webui_reports_fit_failure_and_hides_old_result(monkeypatch):
    analyze, elements = load_analyzer()

    def fail_fit(*args):
        raise ValueError("prefit failed")

    monkeypatch.setattr(run_0_s1p, "fit_s1p_windows", fail_fit)
    analyze("test.s1p", "10000000 0.1 0\n")

    assert elements["s1p_status"].textContent == "Fit error: prefit failed"
    assert elements["s1p_result_section"].hidden
