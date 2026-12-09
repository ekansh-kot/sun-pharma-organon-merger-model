# Sun Pharma × Organon: merger model

An Excel merger model of Sun Pharmaceutical Industries' all-cash acquisition of Organon & Co. The deal was announced on 27 April 2026 at US$14.00 per share, for an enterprise value of US$11.75bn. Closing is expected in early 2027.

**Files:** `Sun_Pharma_Organon_Merger_Model.xlsx` (the model) and [`python/`](python) (a 10,000-scenario Monte Carlo on it). The workbook has no macros, no data tables and no circular references, so it recalculates in Excel, Excel Online and Google Sheets.

## The question

Does buying Organon add to Sun Pharma's earnings per share? Can Sun carry the debt? And was $14 a fair price?

## What the model says (base case, prices as of 9 Dec 2026)

| Output | Result |
|---|---|
| Equity purchase price | $3,989 mn (284.9 mn fully diluted shares × $14) |
| EV / LTM adjusted EBITDA | 6.4x, inside Morgan Stanley's 6.2–6.5x precedent range |
| Premium to unaffected price ($6.91) | 103% |
| New acquisition debt | $9.5 bn ($4 bn term loan + $5.5 bn bridge/bonds), within the $12 bn committed bridge |
| Net debt / EBITDA at close | 2.05x (Sun says 2.3x; the sensitivity sheet shows the gap comes from how much of Sun's investments count as cash) |
| FY28 EPS accretion, reported | +35% |
| FY28 EPS accretion, adjusted (ex PPA amortisation and integration costs) | +58% |
| Synergies needed for neutral EPS | None: the deal is accretive with zero synergies |
| FY28 accretion if Organon delivers only 85% of its plan and there are no synergies | +19% |
| Net debt / EBITDA path, FY28 to FY31 | 1.6x → 1.2x → 0.9x → 0.6x |
| Our DCF value per Organon share | $8.88, so the $14 offer is 58% above our standalone value |

**Reading it together:** for Sun, the deal is cheap. Organon is bought at about 6x EBITDA and funded with ~5–6% debt, so EPS rises sharply even without synergies. For Organon shareholders, $14 is a full price. It sits at the top of Morgan Stanley's DCF range and well above our own DCF. Sun is effectively paying away the value of its cheaper cost of capital.

## Monte Carlo in Python: how sure can we be?

The [`python/`](python) folder rebuilds this workbook in numpy, checks that it matches Excel to the sixth decimal, and then runs it **10,000 times** with the uncertain inputs drawn from ranges: Organon's delivery against plan, synergies, integration costs, SOFR and the bond rate, the rupee, the purchase price allocation, Sun's own growth, and the DCF inputs.

| Question | Answer |
|---|---|
| Chance FY28 EPS is diluted | **0%**. Accretion is positive in every scenario and every year |
| FY28 reported EPS accretion | Median **30%**, 90% range **18% to 42%**. 75% of scenarios come in below the 35% base case |
| How much can Organon miss before FY28 EPS stops rising? | It can deliver as little as **63% of its plan EBITDA** (all else at base) |
| What matters most? | Organon's delivery against plan, by far. Synergies barely move the answer |
| Net debt / EBITDA | Median **2.05x** at close (above Sun's stated 2.3x in 1.8% of scenarios), **0.95x** by FY30 |
| Chance Organon is worth $14 on its own | **0.5%**. Median DCF value $6.48 per share |

![FY28 accretion distribution](python/outputs/1_fy28_accretion_distribution.png)

![What moves FY28 accretion](python/outputs/3_tornado_fy28_accretion.png)

![Organon value per share](python/outputs/5_organon_value_distribution.png)

Full write-up, every range with its reason, and how to run it: [`python/README.md`](python/README.md) and the executed notebook [`python/sun_organon_monte_carlo.ipynb`](python/sun_organon_monte_carlo.ipynb).

## What's inside

| Sheet | What it does |
|---|---|
| Cover | Question, live answer box, how to use, sources |
| Inputs | Every hard-coded number, with a source note and an F/D/A tag |
| Sun_Standalone | Sun FY26 actuals rebuilt from Screener.in (within 1% of the company's adjusted profit), projected to FY31, then converted to US$ |
| Organon | Management projections from the merger proxy (2026E–2030E), mapped from calendar years to Sun's April–March fiscal year |
| Transaction | Price paid, implied multiples, sources & uses (no circularity), leverage at close, simplified purchase price allocation |
| Debt_Schedule | Term-loan amortisation, cash sweep on the bridge, cash build, net debt / EBITDA, interest cover |
| Pro_Forma | Earnings bridge, reported and adjusted EPS accretion, breakeven synergies |
| Sensitivity | Accretion vs synergies × bond rate; accretion vs Organon EBITDA delivery × synergies; leverage vs investments treated as cash |
| Valuation | Our DCF of Organon on management cash flows, a WACC × growth grid, Morgan Stanley's ranges and a football-field chart |
| Checks | Sources = uses, debt within the bridge, no negative cash or debt, FY weights, WACC > g |
| `python/` | Monte Carlo: numpy rebuild of the model, reconciliation tests, 10,000-scenario simulation, charts and an executed notebook |

## Method in brief

- **Organon:** the management plan disclosed in the DEFM14A. FY28 = 75% of CY2027 + 25% of CY2028, and so on.
- **Sun standalone:** revenue growth anchored to H1 FY27 (+11%), a flat 28.5% operating EBITDA margin, and other income held flat.
- **Deal P&L:** Organon EBITDA − depreciation − new PPA amortisation + synergies − integration costs − interest on new debt − fee amortisation − treasury income lost on Sun's cash, all taxed at 25%.
- **Interest** is charged on opening balances. That keeps the model free of circular references.
- **DCF:** valuation date 31 Mar 2026, mid-period discounting, terminal value from a normalised 2030 cash flow. A switch lets you use management's 2030 UFCF instead, which still carries one-off costs and gives a value near zero.

## Assumptions worth pushing on

| Assumption | Base | Why it matters |
|---|---|---|
| Run-rate synergies | $150 mn | Sun has not published a number. The grid shows it barely matters for EPS |
| Rate on bridge / bonds | 5.75% | Every 50bp moves FY28 accretion by about 1.3pp |
| Organon delivering its plan | 100% | The biggest swing. At 85% of plan, accretion falls from 35% to 19% |
| New intangibles / amortisation life | 40% of EV / 12 years | Drives the gap between reported and adjusted EPS |
| Sun investments counted as cash | 100% | At ~50%, our day-one leverage matches Sun's 2.3x |
| WACC / terminal growth | 10.5% / −1% | Midpoints of Morgan Stanley's ranges |
| FX | ₹92.9/$ | Held flat |

## Sources

- Organon 8-K Ex.99.1 (27 Apr 2026): deal terms
- Organon DEFM14A (17 Jun 2026): projections, fully diluted shares, net debt, Morgan Stanley's analyses, $12 bn bridge
- Organon 10-K FY2025 and 10-Q Q3 2026, via SEC XBRL company facts
- Sun Pharma Q4 FY26 release and earnings call (May 2026); Q2 FY27 results (Oct 2026)
- Screener.in: Sun Pharma consolidated financials and price (9 Dec 2026)
- Bloomberg (bridge loan); Economic Times via Investing.com / NewsBytes ($4 bn syndicated loan, SOFR ~3.9%)

## Limitations

- Organon's "adjusted" EBITDA excludes one-off costs (Merck supply-exit, restructuring), so reported earnings will be lower in the early years.
- The tax rate is a single 25% on all deal adjustments. It does not model the US/India split.
- There is no FX hedging, no refinancing of the bridge into specific bond tranches, and Sun's existing debt is held flat.
- The model is built from public information only. It is a student model, not investment advice.
