# IRRBB: NII and EVE Sensitivity under the Six Basel Shock Scenarios: detailed notes

## What it is
A Python model of a **stylized $10B bank** that computes the change in Economic Value of Equity (dEVE) and the 12-month change in Net Interest Income (dNII) under the six BCBS IRRBB (April 2016, d368) interest-rate shock scenarios, expressed as % of Tier 1 capital, and tests the worst-case dEVE against the 15%-of-Tier-1 supervisory outlier threshold. It also stress-tests the two most judgmental assumptions: deposit betas and non-maturity-deposit (NMD) behavioral life.

**All balance-sheet inputs are STYLIZED and illustrative. This is not any real bank's data.** The only real data is the base Treasury curve (FRED DGS3MO...DGS30, latest observation 2026-09-24, downloaded on the run).

## Results
Base curve: 3M 4.24%, 2y 4.87%, 10y 5.18%, 30y 5.47% (FRED, 2026-09-24). Base rate-sensitive EVE $1,145.8M; base annual NII $345.6M (stylized).

| Scenario | dEVE $M | dEVE % T1 | dNII 12m $M | dNII % T1 |
|---|---|---|---|---|
| Parallel up | -191.9 | -21.32% | +0.5 | +0.06% |
| Parallel down | +172.0 | +19.11% | -1.4 | -0.16% |
| Steepener | +58.8 | +6.53% | +4.6 | +0.52% |
| Flattener | -106.4 | -11.82% | -4.6 | -0.51% |
| Short rate up | -165.6 | -18.40% | -3.7 | -0.41% |
| Short rate down | +175.7 | +19.52% | +3.7 | +0.41% |

- **Worst-case dEVE: parallel up, -21.3% of Tier 1, which exceeds the 15% outlier threshold** (short-rate-up at -18.4% also breaches). In this stylized bank the driver is a long fixed-rate asset book (mortgages, fixed loans, securities) funded by short-dated/floating liabilities plus NMDs with capped lives.
- The -15% test is flagged as breached in the base assumptions; the floor never binds (lowest shocked rate 1.20%, short-rate-down).
- NII sensitivity is small (worst -0.51% of Tier 1, flattener). This is partly an artifact of my calibration: floating assets (3,400) roughly offset repricing liabilities and betas, so the near-zero result should not be read as a general property of banks.
- **Sensitivity (worst-scenario dEVE, % of Tier 1; rows = beta scale, columns = NMD average-life scale, 1.0x = BCBS caps):**

| beta \ life | 0.4x | 0.6x | 0.8x | 1.0x |
|---|---|---|---|---|
| 0.50x | -29.4 | -24.1 | -19.7 | -15.9 |
| 1.00x | -31.8 | -27.6 | -24.2 | -21.3 |
| 1.50x | -34.3 | -31.2 | -28.7 | -26.7 |

Across the full grid worst dEVE ranges from -15.9% to -34.3% of Tier 1: no combination passes the 15% test, but the outcome moves by ~18 points on NMD assumptions alone. Worst dNII ranges -0.51% (beta 1.0x) to -3.70% (beta 1.5x) and -2.87% (beta 0.5x); it does not depend on NMD life (life only affects EVE). NII is minimised in absolute size at beta 1.0x by the stylized calibration, and gets worse either way (higher betas hurt in rising-rate scenarios, lower betas hurt in falling-rate ones).

Charts: `chart_eve_nii_by_scenario.png` (dEVE and dNII by scenario with the -15% line); `chart_sensitivity_beta_nmd_life.png` (heatmaps of worst dEVE/dNII vs beta and NMD life).

## Tech
Python (numpy, pandas, scipy `brentq` for spread calibration, matplotlib); FRED data pull; discounted cash-flow valuation on shocked curves; BCBS IRRBB standardized framework (six scenarios, floor, NMD caps, 15% Tier 1 outlier test); behavioral modeling (prepayment, deposit beta, NMD run-off); EVE vs NII (economic vs earnings perspective); sensitivity/scenario analysis.

## Limitations
- Balance sheet, margins, betas, CPR, and Tier 1 are **assumed**, not real data; conclusions describe this toy bank only.
- Par yields treated as zero rates (no bootstrapping); coupons use the continuous rate as a proxy for the simple rate; discount spreads are a constant per instrument, whereas the BCBS framework allows spread choices (I hold them constant, which is one permitted convention but not the only one).
- Floating items valued to the next reset only (no margin value beyond it); no options besides mortgage prepayment (no term-deposit early withdrawal, no caps/floors on loans, no automatic-option add-on); no basis or credit-spread shocks.
- NMD interest on non-core balances is not in EVE; deposit pass-through in NII is instantaneous and constant, with no lag; static balance sheet, no growth or mix shift; single currency.
- Tier 1 taken as equal to book equity; no deductions. Standardized-framework details (e.g., 5% "other" treatment, tier-1 add-back for the NMD cap by segment) simplified.
- The 10y-driven NII repricing and tenor-matched reinvestment are simplifications; the nearly zero base-case NII sensitivity is largely a calibration outcome.
