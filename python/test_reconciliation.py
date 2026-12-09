"""Checks to run before trusting any simulation.

    python test_reconciliation.py      (or: pytest -q)

1. The Python engine reproduces the Excel base case exactly.
2. Feeding it arrays gives the same answer as feeding it single numbers.
3. The same seed gives the same simulation.
4. Inputs move results in the direction finance says they should.
"""
import numpy as np

from deal_model import load_excel_outputs, load_inputs, organon_value_per_share, run_deal

TOL = 1e-6


def test_base_case_matches_excel():
    p, xl = load_inputs(), load_excel_outputs()
    py = run_deal(p)
    for key in ["accretion", "accretion_adj", "pf_net_income", "nd_ebitda", "bridge_close"]:
        assert np.allclose(py[key], xl[key], rtol=TOL, atol=TOL), (key, py[key], xl[key])
    assert abs(float(py["nd_ebitda_close"]) - xl["nd_ebitda_close"]) < TOL
    assert abs(float(organon_value_per_share(p)) - xl["org_value_per_share"]) < TOL


def test_vectorised_equals_scalar():
    p = load_inputs()
    pv = dict(p)
    for k in ["FX", "RunRateSyn", "IntegCost", "SOFR", "BridgeRate", "WACC", "TGR"]:
        pv[k] = np.full(7, p[k])
    a, b = run_deal(p), run_deal(pv)
    assert np.allclose(b["accretion"], a["accretion"][None, :])
    assert np.allclose(organon_value_per_share(pv), organon_value_per_share(p))


def test_same_seed_same_answer():
    from run_monte_carlo import simulate
    r1, r2 = simulate(500, 7), simulate(500, 7)
    assert np.array_equal(r1[2]["accretion"], r2[2]["accretion"])
    assert np.array_equal(r1[3], r2[3])


def test_directions():
    p = load_inputs()
    acc = lambda **kw: float(run_deal({**p, **kw})["accretion"][0])  # noqa: E731
    val = lambda **kw: float(organon_value_per_share({**p, **kw}))  # noqa: E731
    assert acc(org_delivery=0.9) < acc() < acc(org_delivery=1.05)
    assert acc(BridgeRate=0.07) < acc() < acc(BridgeRate=0.05)
    assert acc(RunRateSyn=0) < acc() < acc(RunRateSyn=300)
    assert acc(IntangPct=0.5) < acc() < acc(IntangPct=0.3)
    assert val(WACC=0.109) < val() < val(WACC=0.102)
    assert val(TGR=-0.02) < val() < val(TGR=0.0)


if __name__ == "__main__":
    for t in [test_base_case_matches_excel, test_vectorised_equals_scalar, test_same_seed_same_answer, test_directions]:
        t()
        print("passed:", t.__name__)
    p, xl = load_inputs(), load_excel_outputs()
    py = run_deal(p)
    print("\nFY28-FY31 reported accretion  Excel:", np.round(xl["accretion"], 4), " Python:", np.round(py["accretion"], 4))
    print("FY28-FY31 net debt / EBITDA   Excel:", np.round(xl["nd_ebitda"], 4), " Python:", np.round(py["nd_ebitda"], 4))
    print("Organon value per share       Excel:", round(xl["org_value_per_share"], 4),
          " Python:", round(float(organon_value_per_share(p)), 4))
