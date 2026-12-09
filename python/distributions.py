"""
What we are uncertain about, and how uncertain.

Every distribution is an assumption (tag A) unless the note says the range comes from a filing (F).
Change a row here and re-run `run_monte_carlo.py`; nothing else needs editing.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Lever:
    name: str          # key used by deal_model.run_deal
    label: str         # plain-English label for charts
    dist: str          # triangular | normal | lognormal | uniform
    a: float           # triangular: low  | normal/lognormal: centre | uniform: low
    b: float           # triangular: mode | normal/lognormal: sd      | uniform: high
    c: float = np.nan  # triangular: high
    lo: float = -np.inf
    hi: float = np.inf
    unit: str = ""
    why: str = ""


DEAL_LEVERS = [
    Lever("org_delivery", "Organon EBITDA vs plan", "triangular", 0.80, 0.97, 1.08, unit="x plan",
          why="A. Skewed down. The plan needs adjusted EBITDA to rise from $1.91bn (CY2025, F) to $2.15bn (CY2029) "
              "on a mostly off-patent portfolio, so a miss is likelier than a beat. One multiplier applies to every year."),
    Lever("RunRateSyn", "Run-rate synergies", "triangular", 0, 150, 300, unit="$ mn",
          why="A. Sun has not published a number. 0 to ~4.5% of Organon revenue."),
    Lever("IntegCost", "Integration costs", "triangular", 100, 150, 300, unit="$ mn",
          why="A. One-off; skewed up because integrations usually cost more than planned."),
    Lever("SOFR", "SOFR", "normal", 0.039, 0.006, lo=0.015, hi=0.065, unit="%",
          why="Centre F (NewsBytes, Nov 2026: ~3.9%); spread A."),
    Lever("BridgeRate", "Bridge / bond rate", "normal", 0.0575, 0.005, lo=0.0425, hi=0.08, unit="%",
          why="A. Moves with SOFR (correlation 0.6 on the normal scale)."),
    Lever("TLMargin", "Term-loan margin", "uniform", 0.009, 0.015, unit="%", why="A. Margin not disclosed."),
    Lever("FX", "Rupee per dollar", "lognormal", 92.9, 0.06, unit="₹/$",
          why="Centre F (early-Dec 2026 ~₹92.9/$); ±6% one-sigma A. A weaker rupee raises Organon's weight in ₹ EPS."),
    Lever("SunCashUsed", "Sun cash used", "uniform", 2000, 2500, unit="$ mn",
          why="Range F: Sun said it would use US$2.0–2.5bn of its own cash (reported by multibagg.ai); uniform shape A."),
    Lever("CashYield", "Yield lost on that cash", "uniform", 0.055, 0.075, unit="%", why="A."),
    Lever("sun_growth_shift", "Sun revenue growth (shift)", "normal", 0.0, 0.02, unit="pp a year",
          why="A. Shifts every Sun growth year up or down together."),
    Lever("sun_margin_shift", "Sun EBITDA margin (shift)", "normal", 0.0, 0.01, unit="pp",
          why="A. Shifts every Sun margin year together."),
    Lever("IntangPct", "New intangibles (% of EV)", "uniform", 0.30, 0.50, unit="%",
          why="A. Drives PPA amortisation, so reported (not adjusted) EPS only."),
    Lever("IntangLife", "Intangibles life", "uniform", 10, 15, unit="years", why="A."),
]

VALUATION_LEVERS = [
    Lever("WACC", "WACC", "uniform", 0.102, 0.109, unit="%", why="Range F (Morgan Stanley DCF, Organon DEFM14A p.59); uniform shape A."),
    Lever("TGR", "Terminal growth", "uniform", -0.02, 0.0, unit="%", why="Range F (Morgan Stanley, DEFM14A p.59); uniform shape A."),
    Lever("CapexPct", "Capex (% of revenue)", "normal", 0.026, 0.004, lo=0.01, hi=0.05, unit="%",
          why="Centre D (CY2025 capex ÷ revenue); spread A."),
]

CORRELATIONS = {("SOFR", "BridgeRate"): 0.6}   # A: both are driven by USD rates


def _marginal(lever: Lever, z: np.ndarray, u: np.ndarray) -> np.ndarray:
    """Turn standard-normal z (and uniform u = Phi(z)) into the lever's distribution."""
    if lever.dist == "normal":
        x = lever.a + lever.b * z
    elif lever.dist == "lognormal":
        x = lever.a * np.exp(lever.b * z)          # a = median
    elif lever.dist == "uniform":
        x = lever.a + (lever.b - lever.a) * u
    elif lever.dist == "triangular":
        lo, mode, hi = lever.a, lever.b, lever.c
        fc = (mode - lo) / (hi - lo)
        x = np.where(u < fc, lo + np.sqrt(u * (hi - lo) * (mode - lo)),
                     hi - np.sqrt((1 - u) * (hi - lo) * (hi - mode)))
    else:
        raise ValueError(lever.dist)
    return np.clip(x, lever.lo, lever.hi)


def sample(levers: list[Lever], n: int, rng: np.random.Generator, shared_z: dict | None = None) -> pd.DataFrame:
    """Draw n scenarios. Correlations are applied on the normal scale (Gaussian copula)."""
    from scipy.stats import norm

    names = [lv.name for lv in levers]
    k = len(levers)
    corr = np.eye(k)
    for (x, y), r in CORRELATIONS.items():
        if x in names and y in names:
            i, j = names.index(x), names.index(y)
            corr[i, j] = corr[j, i] = r
    z = rng.standard_normal((n, k)) @ np.linalg.cholesky(corr).T
    if shared_z:
        for nm, zz in shared_z.items():
            if nm in names:
                z[:, names.index(nm)] = zz
    u = norm.cdf(z)
    return pd.DataFrame({lv.name: _marginal(lv, z[:, i], u[:, i]) for i, lv in enumerate(levers)}), z


def percentile_value(lever: Lever, q: float) -> float:
    """The q-quantile of one lever on its own (used by the tornado chart)."""
    from scipy.stats import norm
    z = np.array([norm.ppf(q)])
    return float(_marginal(lever, z, np.array([q]))[0])


def table(levers: list[Lever]) -> pd.DataFrame:
    rows = []
    for lv in levers:
        if lv.dist == "triangular":
            spec = f"triangular(low {lv.a:g}, most likely {lv.b:g}, high {lv.c:g})"
        elif lv.dist == "uniform":
            spec = f"uniform({lv.a:g} to {lv.b:g})"
        elif lv.dist == "normal":
            spec = f"normal(mean {lv.a:g}, sd {lv.b:g})"
        else:
            spec = f"lognormal(median {lv.a:g}, sigma {lv.b:.0%})"
        rows.append({"Input": lv.label, "Distribution": spec, "Unit": lv.unit,
                     "P10": percentile_value(lv, 0.10), "P90": percentile_value(lv, 0.90), "Why": lv.why})
    return pd.DataFrame(rows)
