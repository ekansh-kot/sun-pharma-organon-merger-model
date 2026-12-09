# Monte Carlo on the Sun Pharma × Organon merger model

The Excel model gives one answer for one set of inputs. This folder runs the same model **10,000 times**, each time drawing the uncertain inputs from a range, and turns the answers into probabilities.

**Start here:** [`sun_organon_monte_carlo.ipynb`](sun_organon_monte_carlo.ipynb). GitHub shows it with every table and chart already run.

## Results (10,000 scenarios, seed 2026)

| Question | Answer |
|---|---|
| Chance FY28 EPS is diluted | **0%**. Accretion is positive in every scenario and every year |
| FY28 reported EPS accretion | Median **30%**, 90% range **18% to 42%** (Excel base case 35%) |
| Scenarios below the Excel base case | **75%**. The base case is on the optimistic side |
| Organon delivery needed for FY28 EPS to break even | **63% of plan EBITDA** (all else at base). The worst simulated is 80% |
| Biggest driver of FY28 accretion | Organon's EBITDA vs plan: 22.7% to 37.5% from its P10 to its P90, twice any other input |
| Do synergies matter? | Barely. P10 to P90 moves accretion from 34.0% to 36.3% |
| Net debt / EBITDA at close | Median **2.05x**. Above Sun's stated 2.3x in **1.8%** of scenarios; the highest is 2.47x |
| Net debt / EBITDA in FY30 | Median **0.95x**. Under 1.0x in **64%** of scenarios |
| Organon DCF value per share | Median **$6.48**, 90% range $1.05 to $11.51 |
| Chance Organon is worth the $14 offer on its own | **0.5%** |

**In one line:** Sun can comfortably afford Organon and EPS rises in every scenario, but on its own Organon is almost never worth $14. Sun's cheap financing pays for the premium.

![FY28 accretion distribution](outputs/1_fy28_accretion_distribution.png)

![What moves FY28 accretion](outputs/3_tornado_fy28_accretion.png)

![Leverage path](outputs/4_leverage_fan.png)

![Organon value per share](outputs/5_organon_value_distribution.png)

More charts in [`outputs/`](outputs): accretion by year, accretion vs Organon delivery, what moves Organon's value, and a convergence check.

## How it works

1. **`deal_model.py`** reads every input straight from `../Sun_Pharma_Organon_Merger_Model.xlsx` (named cells and the yearly rows). It then rebuilds the workbook's maths in numpy: Sun standalone, the calendar-to-fiscal mapping of Organon's plan, sources & uses, the purchase price allocation, the debt schedule with its cash sweep, pro forma EPS and the Organon DCF. Any input can be a single number or an array of 10,000 draws.
2. **`test_reconciliation.py`** proves the Python matches Excel before anything is simulated. The base case agrees to the sixth decimal on accretion, leverage and DCF value. It also checks that arrays give the same answer as single numbers, that the same seed gives the same result, and that each input moves results the way finance says it should.
3. **`distributions.py`** holds every range, with its reason and its tag. SOFR and the bridge/bond rate are drawn together (correlation 0.6, Gaussian copula); the rest are independent.
4. **`run_monte_carlo.py`** draws the scenarios, runs the engine once on all of them (vectorised; the whole run takes a few seconds), and writes the CSVs and charts to `outputs/`.
5. **`charts.py`** draws the eight charts.

## What is uncertain (tag A = our assumption, F = from a filing)

| Input | Distribution | P10 → P90 | Why |
|---|---|---|---|
| Organon EBITDA vs plan | triangular(0.80, **0.97**, 1.08) × plan | 0.87 → 1.02 | A. The plan needs EBITDA to rise from $1.91bn (CY2025, F) to $2.15bn (CY2029) on a mostly off-patent portfolio, so a miss is likelier than a beat |
| Run-rate synergies | triangular($0, **$150**, $300) mn | $67 → $233 mn | A. Sun has not published a number |
| Integration costs | triangular($100, **$150**, $300) mn | $132 → $245 mn | A. Skewed up: integrations usually cost more than planned |
| SOFR | normal(3.9%, 0.6%) | 3.1% → 4.7% | Centre F (NewsBytes, Nov 2026); spread A |
| Bridge / bond rate | normal(5.75%, 0.5%), correlated with SOFR | 5.1% → 6.4% | A |
| Term-loan margin | uniform(0.90% to 1.50%) | 0.96% → 1.44% | A. Not disclosed |
| Rupee per dollar | lognormal(median ₹92.9, σ 6%) | ₹86.0 → ₹100.3 | Centre F (early-Dec 2026); spread A |
| Sun cash used | uniform($2.0 to $2.5bn) | $2.05 → $2.45bn | Range F (Sun, reported by multibagg.ai); shape A |
| Yield lost on that cash | uniform(5.5% to 7.5%) | 5.7% → 7.3% | A |
| Sun revenue growth | base path ± normal(0, 2pp) every year | −2.6 → +2.6pp | A |
| Sun EBITDA margin | base path ± normal(0, 1pp) every year | −1.3 → +1.3pp | A |
| New intangibles | uniform(30% to 50% of EV) | 32% → 48% | A. Affects reported EPS only |
| Intangibles life | uniform(10 to 15 years) | 10.5 → 14.5 | A |
| WACC | uniform(10.2% to 10.9%) | 10.3% → 10.8% | Range F (Morgan Stanley, DEFM14A p.59); shape A |
| Terminal growth | uniform(−2.0% to 0.0%) | −1.8% → −0.2% | Range F (Morgan Stanley, DEFM14A p.59); shape A |
| Capex (% of revenue) | normal(2.6%, 0.4%) | 2.1% → 3.1% | Centre D (CY2025 capex ÷ revenue); spread A |

Organon's delivery multiplier also feeds the DCF, so a weak Organon lowers both Sun's accretion and Organon's standalone value in the same scenario.

## Files in `outputs/`

| File | What it holds |
|---|---|
| `summary.csv` | Excel base case, mean and P5/P10/P50/P90/P95 for every result |
| `probabilities.csv` | The probability questions above |
| `tornado_fy28_accretion.csv`, `tornado_organon_value.csv` | One-at-a-time P10/P90 swings |
| `assumptions.csv` | Every distribution with its reason |
| `scenarios.csv` | All 10,000 draws and their key results, to open in Excel |
| `1_…png` to `8_…png` | The charts |

## Run it yourself

```bash
cd python
pip install -r requirements.txt
python test_reconciliation.py      # Python must match Excel first
python run_monte_carlo.py          # 10,000 scenarios -> outputs/
python run_monte_carlo.py --n 50000 --seed 1
```

To test your own view, change a range in `distributions.py` and re-run. To change a base input, edit the yellow cell in Excel, recalculate and save, then re-run. The engine reads the workbook's saved values.

## Limitations

- The ranges are our assumptions, not market-implied. Different ranges give different probabilities; the ranking of what matters is more robust than any single percentage.
- One delivery multiplier applies to every year. Inputs are independent apart from SOFR and the bond rate.
- The tornado moves one input at a time from the Excel base case and ignores correlation.
- In 2.2% of scenarios the DCF equity value is below zero. Real equity cannot go below zero, so read that tail as "distressed", not as a literal price.
- The Excel model's simplifications carry over: a single 25% tax rate, no FX hedging, Sun's existing debt held flat.
- Built from public information only. A student project, not investment advice.
