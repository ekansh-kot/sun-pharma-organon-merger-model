"""
Sun Pharma x Organon - Monte Carlo on the merger model.

    python run_monte_carlo.py            # 10,000 scenarios, seed 2026
    python run_monte_carlo.py --n 50000  # more scenarios

Writes CSVs and charts to ./outputs. Every run with the same seed gives the same numbers.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq

import charts
from deal_model import YEARS, load_inputs, organon_value_per_share, run_deal
from distributions import DEAL_LEVERS, VALUATION_LEVERS, percentile_value, sample, table

OUT = Path(__file__).resolve().parent / "outputs"
N, SEED = 10_000, 2026
OFFER = 14.0
MS_DCF = (6.8, 13.9)          # F: Morgan Stanley DCF range, DEFM14A pp.59-61
SUN_STATED_LEVERAGE = 2.3     # F: Sun/Organon deal release, 27 Apr 2026


def simulate(n: int = N, seed: int = SEED):
    base = load_inputs()
    rng = np.random.default_rng(seed)
    draws, _ = sample(DEAL_LEVERS + VALUATION_LEVERS, n, rng)
    p = dict(base)
    p.update({k: draws[k].to_numpy() for k in draws.columns})
    return base, draws, run_deal(p), organon_value_per_share(p)


def metrics(res: dict, value: np.ndarray) -> dict:
    m = {}
    for i, y in enumerate(YEARS):
        m[f"{y} EPS accretion, reported"] = res["accretion"][..., i]
    for i, y in enumerate(YEARS):
        m[f"{y} EPS accretion, adjusted"] = res["accretion_adj"][..., i]
    m["Net debt / EBITDA at close"] = res["nd_ebitda_close"]
    for i, y in enumerate(YEARS):
        m[f"Net debt / EBITDA {y}"] = res["nd_ebitda"][..., i]
    m["Interest cover FY28 (EBITDA / interest)"] = res["interest_cover"][..., 0]
    m["Bridge still owed end-FY31 ($ mn)"] = res["bridge_close"][..., -1]
    m["Organon DCF value per share ($)"] = value
    return m


def summary_table(sim: dict, base: dict) -> pd.DataFrame:
    rows = []
    for k, v in sim.items():
        v = np.asarray(v)
        q = np.percentile(v, [5, 10, 50, 90, 95])
        rows.append({"Metric": k, "Excel base case": float(np.asarray(base[k])), "Mean": v.mean(),
                     "P5": q[0], "P10": q[1], "P50 (median)": q[2], "P90": q[3], "P95": q[4]})
    return pd.DataFrame(rows)


def probability_table(m: dict) -> pd.DataFrame:
    acc28 = m["FY28 EPS accretion, reported"]
    rows = [
        ("FY28 EPS is diluted (accretion below 0%)", acc28 < 0),
        ("FY28 accretion below 15%", acc28 < 0.15),
        ("FY28 accretion below the 35% Excel base case", acc28 < 0.3514),
        ("FY28 adjusted accretion above 50%", m["FY28 EPS accretion, adjusted"] > 0.50),
        ("Leverage at close above Sun's stated 2.3x", m["Net debt / EBITDA at close"] > SUN_STATED_LEVERAGE),
        ("Net debt / EBITDA above 2.0x in FY28", m["Net debt / EBITDA FY28"] > 2.0),
        ("Net debt / EBITDA still above 1.0x in FY30", m["Net debt / EBITDA FY30"] > 1.0),
        ("Organon DCF value at or above the $14 offer", m["Organon DCF value per share ($)"] >= OFFER),
        ("Organon DCF value inside Morgan Stanley's $6.8-13.9 DCF range",
         (m["Organon DCF value per share ($)"] >= MS_DCF[0]) & (m["Organon DCF value per share ($)"] <= MS_DCF[1])),
    ]
    return pd.DataFrame([{"Question": q, "Probability": float(np.mean(x))} for q, x in rows])


def tornado_table(base: dict, levers, metric) -> tuple[pd.DataFrame, float]:
    """One lever at a time at its own P10 and P90, everything else at the Excel base case."""
    base_value = float(metric(base))
    rows = []
    for lv in levers:
        out = []
        for q in (0.10, 0.90):
            p = dict(base)
            p[lv.name] = percentile_value(lv, q)
            out.append(float(metric(p)))
        rows.append({"lever": lv.name, "label": lv.label, "p10_input": percentile_value(lv, 0.10),
                     "p90_input": percentile_value(lv, 0.90), "at_p10": out[0], "at_p90": out[1],
                     "range": abs(out[1] - out[0])})
    return pd.DataFrame(rows).sort_values("range", ascending=False), base_value


def breakeven_delivery(base: dict) -> float:
    """Organon EBITDA (as a share of plan) at which FY28 reported EPS is unchanged, all else at base."""
    f = lambda d: float(run_deal({**base, "org_delivery": d})["accretion"][0])  # noqa: E731
    return brentq(f, 0.0, 1.5)


def main(n: int = N, seed: int = SEED):
    OUT.mkdir(exist_ok=True)
    charts.set_style()
    base, draws, res, value = simulate(n, seed)
    base_res = run_deal(base)
    m = metrics(res, value)
    mb = metrics(base_res, organon_value_per_share(base))

    summary = summary_table(m, mb)
    probs = probability_table(m)
    acc = lambda p: run_deal(p)["accretion"][0]  # noqa: E731
    tor_acc, base_acc = tornado_table(base, DEAL_LEVERS, acc)
    val_levers = [lv for lv in DEAL_LEVERS if lv.name == "org_delivery"] + VALUATION_LEVERS
    tor_val, base_val = tornado_table(base, val_levers, organon_value_per_share)
    be = breakeven_delivery(base)

    summary.to_csv(OUT / "summary.csv", index=False, float_format="%.4f")
    probs.to_csv(OUT / "probabilities.csv", index=False, float_format="%.4f")
    tor_acc.to_csv(OUT / "tornado_fy28_accretion.csv", index=False, float_format="%.4f")
    tor_val.to_csv(OUT / "tornado_organon_value.csv", index=False, float_format="%.4f")
    table(DEAL_LEVERS + VALUATION_LEVERS).to_csv(OUT / "assumptions.csv", index=False, float_format="%.4f")
    scen = draws.copy()
    for k in ["FY28 EPS accretion, reported", "FY28 EPS accretion, adjusted", "Net debt / EBITDA at close",
              "Net debt / EBITDA FY28", "Net debt / EBITDA FY31", "Organon DCF value per share ($)"]:
        scen[k] = m[k]
    scen.index.name = "scenario"
    scen.to_csv(OUT / "scenarios.csv", float_format="%.5f")

    # charts
    charts.accretion_histogram(m["FY28 EPS accretion, reported"], OUT / "1_fy28_accretion_distribution.png")
    worst = res["accretion"].min()
    fan_title = ("Reported EPS accretion, FY28–FY31: positive in every scenario and every year" if worst > 0
                 else f"Reported EPS accretion, FY28–FY31 (worst case {worst:.0%})")
    charts.fan(res["accretion"], YEARS, OUT / "2_accretion_fan.png", fan_title,
               "Reported EPS accretion", refs=[(0, "breakeven")], pct=True)
    charts.tornado(tor_acc, OUT / "3_tornado_fy28_accretion.png",
                   "What moves FY28 accretion? Each input at its P10 and P90, others at base",
                   "FY28 reported EPS accretion", base_acc)
    lev = np.column_stack([res["nd_ebitda_close"], res["nd_ebitda"]])
    charts.fan(lev, ["At close", *YEARS], OUT / "4_leverage_fan.png",
               f"Net debt / EBITDA: under 1.0x by FY30 in {(res['nd_ebitda'][:, 2] <= 1).mean():.0%} of scenarios",
               "Net debt / EBITDA (x)",
               refs=[(SUN_STATED_LEVERAGE, "Sun's stated 2.3x at close"), (3.0, "3.0x stress line")])
    charts.value_histogram(value, OFFER, *MS_DCF, OUT / "5_organon_value_distribution.png")
    charts.tornado(tor_val, OUT / "6_tornado_organon_value.png",
                   "What moves Organon's standalone value? Each input at its P10 and P90",
                   "DCF value per Organon share ($)", base_val, fmt="${:.2f}")
    charts.delivery_scatter(draws["org_delivery"].to_numpy(), m["FY28 EPS accretion, reported"],
                            draws["RunRateSyn"].to_numpy(), be, OUT / "7_accretion_vs_delivery.png")
    stable_after = charts.convergence(m["FY28 EPS accretion, reported"], OUT / "8_convergence.png")

    return {"summary": summary, "probabilities": probs, "tornado_accretion": tor_acc,
            "tornado_value": tor_val, "breakeven_delivery": be, "stable_after": stable_after, "draws": draws, "metrics": m}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=N)
    ap.add_argument("--seed", type=int, default=SEED)
    a = ap.parse_args()
    r = main(a.n, a.seed)
    pd.set_option("display.width", 160, "display.max_columns", 20)
    print(r["summary"].round(4).to_string(index=False))
    print()
    print(r["probabilities"].to_string(index=False))
    print(f"\nFY28 EPS breakeven: Organon must deliver at least {r['breakeven_delivery']:.1%} of plan EBITDA")
