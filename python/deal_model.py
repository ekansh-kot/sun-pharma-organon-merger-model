"""
Sun Pharma x Organon - deal engine in Python.

The Excel workbook is the master model. This module:
  1. reads every input straight from the workbook (named cells + the yearly rows), and
  2. re-implements the workbook's maths with numpy, so any input can be a single number
     or an array of 10,000 simulated values.

`run_deal(base)` with no changes reproduces the Excel base case exactly
(see test_reconciliation.py).

Units: US$ mn unless a name says otherwise. Sun Pharma's own figures are in ₹ crore and are
converted with FX (₹ crore x 10 / FX = US$ mn). Fiscal years run April-March; FY28 is the
first full year after the deal closes.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
WORKBOOK = HERE.parent / "Sun_Pharma_Organon_Merger_Model.xlsx"

YEARS = ["FY28", "FY29", "FY30", "FY31"]


# --------------------------------------------------------------------------------------------
# 1. Read inputs from the workbook
# --------------------------------------------------------------------------------------------
def _named_values(wb) -> dict:
    """Every defined name in the workbook -> its value (single cells only)."""
    out = {}
    for name, dn in wb.defined_names.items():
        for sheet, ref in dn.destinations:
            out[name] = wb[sheet][ref.replace("$", "")].value
    return out


def _row(ws, cells: str) -> np.ndarray:
    return np.array([c.value for c in ws[cells][0]], dtype=float)


def load_inputs(path: Path = WORKBOOK) -> dict:
    """Read the base case from the Excel model (cached values, so recalculate in Excel after edits)."""
    wb = load_workbook(path, data_only=True)
    p = _named_values(wb)

    sun = wb["Sun_Standalone"]
    p["sun_growth"] = _row(sun, "C5:G5")          # FY27..FY31
    p["sun_margin"] = _row(sun, "C7:G7")
    p["sun_other_income"] = _row(sun, "C9:G9")
    p["sun_da_pct"] = _row(sun, "C10:G10")
    p["sun_finance"] = _row(sun, "C12:G12")
    p["sun_tax"] = _row(sun, "C14:G14")

    org = wb["Organon"]
    p["org_rev_cy"] = _row(org, "C5:G5")          # CY2026E..CY2030E (management plan)
    p["org_ebitda_cy"] = _row(org, "C7:G7")
    p["org_ufcf_cy"] = _row(org, "C9:G9")
    p["org_q_ufcf"] = float(org["E18"].value)      # Q2-Q4 2026 UFCF (DCF stub)
    p["org_q_ebitda"] = float(org["E17"].value)    # Q2-Q4 2026 adjusted EBITDA
    p["fy_weight"] = float(org["B22"].value)       # share of the earlier calendar year in a Sun FY

    pf = wb["Pro_Forma"]
    p["syn_phase"] = _row(pf, "C5:F5")            # FY28..FY31
    p["integ_phase"] = _row(pf, "C6:F6")

    val = wb["Valuation"]
    p["dcf_timing"] = _row(val, "B6:F6")
    p["tv_timing"] = float(val["B15"].value)

    p["org_tl_amort_from_year"] = 2               # Debt_Schedule: repayments start in year 2
    p["sun_company_ebitda_fy26"] = p["SunCoEBITDAFY26"]
    return p


def load_excel_outputs(path: Path = WORKBOOK) -> dict:
    """Key results as the workbook calculated them - used to reconcile the Python engine."""
    wb = load_workbook(path, data_only=True)
    pf, ds, val = wb["Pro_Forma"], wb["Debt_Schedule"], wb["Valuation"]
    return {
        "accretion": _row(pf, "C30:F30"),
        "accretion_adj": _row(pf, "C35:F35"),
        "pf_net_income": _row(pf, "C19:F19"),
        "nd_ebitda": _row(ds, "C37:F37"),
        "nd_ebitda_close": float(ds["B37"].value),
        "bridge_close": _row(ds, "C14:F14"),
        "org_value_per_share": float(val["B24"].value),
    }


# --------------------------------------------------------------------------------------------
# 2. The deal maths (vectorised)
# --------------------------------------------------------------------------------------------
def _calendar_to_fiscal(cy: np.ndarray, w: float) -> np.ndarray:
    """CY array [2026..2031] (last axis) -> Sun FY28..FY31: FY(t) = w*CY(t-1) + (1-w)*CY(t)."""
    return np.stack([w * cy[..., i] + (1 - w) * cy[..., i + 1] for i in (1, 2, 3, 4)], axis=-1)


def run_deal(p: dict, n: int | None = None) -> dict:
    """
    Run the merger model.  Any scalar in `p` may be replaced by a length-n array.
    Extra simulation levers (all default to 'no change'):
      org_delivery     Organon adjusted EBITDA as a multiple of the management plan (1.0 = plan)
      sun_growth_shift add to every Sun revenue-growth year (e.g. -0.02)
      sun_margin_shift add to every Sun EBITDA-margin year
    """
    g = lambda k, d=None: np.asarray(p.get(k, d), dtype=float)  # noqa: E731
    fx = g("FX")
    w = float(p["fy_weight"])
    delivery = g("org_delivery", 1.0)
    tax = g("OrgTaxRate")

    # ---- Sun standalone (₹ crore -> US$ mn) ----------------------------------------------
    growth = p["sun_growth"] + g("sun_growth_shift", 0.0)[..., None]
    margin = p["sun_margin"] + g("sun_margin_shift", 0.0)[..., None]
    rev = p["SunRevFY26"] * np.cumprod(1 + growth, axis=-1)            # FY27..FY31
    op_ebitda = rev * margin
    da = rev * p["sun_da_pct"]
    pbt = op_ebitda + p["sun_other_income"] - da - p["sun_finance"]
    ni_inr = pbt * (1 - p["sun_tax"])
    to_usd = 10 / fx[..., None]
    sun_ni = (ni_inr * to_usd)[..., 1:]                                 # FY28..FY31
    sun_ebitda = (op_ebitda * to_usd)[..., 1:]
    sun_fcf = sun_ebitda * (p["SunFCFFY26"] / p["SunOpEBITDAFY26"])
    sun_fin = (np.asarray(p["sun_finance"]) * to_usd)[..., 1:]

    # ---- Organon plan, extended to CY2031 and mapped to Sun's fiscal year -----------------
    rev_cy = np.append(p["org_rev_cy"], p["org_rev_cy"][-1] * (1 + p["OrgGrowth31"]))
    marg30 = p["org_ebitda_cy"][-1] / p["org_rev_cy"][-1]
    ebitda_cy = np.append(p["org_ebitda_cy"], rev_cy[-1] * marg30)
    ufcf_cy = np.append(p["org_ufcf_cy"], p["org_ufcf_cy"][-1] / p["org_ebitda_cy"][-1] * ebitda_cy[-1])
    org_rev = _calendar_to_fiscal(rev_cy, w)
    org_ebitda_plan = _calendar_to_fiscal(ebitda_cy, w)
    org_ufcf_plan = _calendar_to_fiscal(ufcf_cy, w)
    org_ebitda = org_ebitda_plan * delivery[..., None]
    # a shortfall in EBITDA flows through to cash after tax
    org_ufcf = org_ufcf_plan + (delivery[..., None] - 1) * org_ebitda_plan * (1 - tax[..., None])
    org_dep = org_rev * (p["OrgDep2025"] / p["OrgRev2025"])

    # ---- Sources & uses (closed form, no circularity) ------------------------------------
    equity = p["OfferPrice"] * p["OrgFDShares"]
    uses_ex_fees = equity + p["OrgGrossDebt"] + p["AdvisoryCosts"]
    org_cash_used = p["OrgCash"] - p["OrgCashMin"]
    f = g("FinFeePct")
    tl = g("TermLoan")
    cash_used = g("SunCashUsed")
    bridge0 = (uses_ex_fees + f * tl - cash_used - org_cash_used - tl) / (1 - f)
    fees = f * (tl + bridge0)
    new_debt = tl + bridge0
    sun_debt_usd = p["SunDebt"] * 10 / fx
    cash0 = (p["SunCash"] + p["SunInvest"]) * 10 / fx - cash_used + p["OrgCashMin"]
    close_ebitda = p["sun_company_ebitda_fy26"] * 10 / fx + p["OrgLTMEBITDA"]
    nd_close = (new_debt + sun_debt_usd - cash0) / close_ebitda

    # ---- PPA -------------------------------------------------------------------------------
    ppa_amort = g("IntangPct") * p["AnnouncedEV"] / g("IntangLife")

    # ---- Year-by-year: debt schedule + earnings --------------------------------------------
    levers = [fx, delivery, tl, bridge0, g("RunRateSyn"), g("IntegCost"), g("SOFR"), g("TLMargin"),
              g("BridgeRate"), g("CashYield"), g("IntangPct"), g("IntangLife"),
              g("sun_growth_shift", 0.0), g("sun_margin_shift", 0.0)]
    shape = np.broadcast(*levers).shape
    tl_bal = np.broadcast_to(tl, shape).astype(float).copy()
    br_bal = np.broadcast_to(bridge0, shape).astype(float).copy()
    cash = np.broadcast_to(cash0, shape).astype(float).copy()
    keys = ["accretion", "accretion_adj", "pf_net_income", "nd_ebitda", "interest_cover",
            "bridge_close", "tl_interest", "bridge_interest", "synergies", "pre_tax_impact"]
    out = {k: [] for k in keys}
    syn_rr = g("RunRateSyn")
    integ_total = g("IntegCost")
    tl_rate = g("SOFR") + g("TLMargin")
    br_rate = g("BridgeRate")
    lost_yield = cash_used * g("CashYield")
    for i in range(4):
        year = i + 1
        tl_int = tl_bal * tl_rate
        br_int = br_bal * br_rate
        fee_amort = np.where(year <= p["FeeAmortYrs"], fees / p["FeeAmortYrs"], 0.0)
        syn = syn_rr * p["syn_phase"][i]
        integ = integ_total * p["integ_phase"][i]
        ebit = org_ebitda[..., i] + syn - integ - org_dep[..., i] - ppa_amort
        impact = ebit - tl_int - br_int - fee_amort - lost_yield
        pf_ni = sun_ni[..., i] + impact * (1 - tax)
        accretion = pf_ni / sun_ni[..., i] - 1
        adj_ni = pf_ni + (ppa_amort + integ) * (1 - tax)
        accretion_adj = adj_ni / sun_ni[..., i] - 1

        # cash and debt
        tl_repay = np.minimum(tl_bal, np.where(year >= p["org_tl_amort_from_year"], tl * p["TLAmort"], 0.0))
        avail = (sun_fcf[..., i] + org_ufcf[..., i] + syn * (1 - tax) - integ * (1 - tax)
                 - (tl_int + br_int) * (1 - tax) - pf_ni * p["SunPayout"] - tl_repay)
        sweep = np.minimum(br_bal, np.maximum(0.0, avail * p["SweepPct"]))
        tl_bal = tl_bal - tl_repay
        br_bal = br_bal - sweep
        cash = cash + avail - sweep
        total_debt = tl_bal + br_bal + sun_debt_usd
        pf_ebitda = sun_ebitda[..., i] + org_ebitda[..., i] + syn
        out["nd_ebitda"].append((total_debt - cash) / pf_ebitda)
        out["interest_cover"].append(pf_ebitda / (tl_int + br_int + sun_fin[..., i]))
        out["accretion"].append(accretion)
        out["accretion_adj"].append(accretion_adj)
        out["pf_net_income"].append(pf_ni)
        out["bridge_close"].append(br_bal)
        out["tl_interest"].append(tl_int)
        out["bridge_interest"].append(br_int)
        out["synergies"].append(np.broadcast_to(syn, shape))
        out["pre_tax_impact"].append(impact)

    res = {k: np.stack(v, axis=-1) for k, v in out.items()}
    res.update(nd_ebitda_close=nd_close, new_debt=new_debt, bridge_at_close=bridge0, fees=fees,
               ppa_amort=ppa_amort, sun_ni=sun_ni, org_ebitda=org_ebitda)
    return res


# --------------------------------------------------------------------------------------------
# 3. Organon DCF (same method as the Valuation sheet)
# --------------------------------------------------------------------------------------------
def organon_value_per_share(p: dict) -> np.ndarray:
    g = lambda k, d=None: np.asarray(p.get(k, d), dtype=float)  # noqa: E731
    wacc, tgr, tax = g("WACC"), g("TGR"), g("OrgTaxRate")
    delivery = g("org_delivery", 1.0)
    capex_pct = g("CapexPct")
    ebitda_plan = np.asarray(p["org_ebitda_cy"], dtype=float)        # 2026..2030
    ufcf = np.array([p["org_q_ufcf"], *p["org_ufcf_cy"][1:]], dtype=float)
    ebitda_for_shortfall = np.array([p["org_q_ebitda"], *ebitda_plan[1:]], dtype=float)
    ufcf = ufcf + (delivery[..., None] - 1) * ebitda_for_shortfall * (1 - tax[..., None])
    t = np.asarray(p["dcf_timing"], dtype=float)
    pv = (ufcf / (1 + wacc[..., None]) ** t).sum(axis=-1)
    rev30 = p["org_rev_cy"][-1]
    ebitda30 = ebitda_plan[-1] * delivery
    dep30 = rev30 * (p["OrgDep2025"] / p["OrgRev2025"])
    norm = (ebitda30 - dep30) * (1 - tax) + dep30 - capex_pct * rev30 - (p["OrgSBC2025"] / p["OrgRev2025"]) * rev30
    term = np.where(np.asarray(p["TermBasis"]) == 1, ufcf[..., -1], norm)
    tv = term * (1 + tgr) / (wacc - tgr) / (1 + wacc) ** p["tv_timing"]
    return (pv + tv - p["OrgNetDebtMar26"]) / p["OrgFDShares"]
