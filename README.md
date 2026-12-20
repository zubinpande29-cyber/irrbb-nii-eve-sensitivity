# IRRBB: NII and EVE Sensitivity under the Six Basel Shock Scenarios

A Python model of a **stylized $10B bank** that computes the change in Economic Value of Equity (dEVE) and the 12-month change in Net Interest Income (dNII) under the six BCBS IRRBB (April 2016, d368) interest-rate shock scenarios, expressed as % of Tier 1 capital, and tests the worst-case dEVE against the 15%-of-Tier-1 supervisory outlier threshold. It also stress-tests the two most judgmental assumptions: deposit betas and non-maturity-deposit (NMD) behavioral life.

**All balance-sheet inputs are STYLIZED and illustrative. This is not any real bank's data.** The only real data is the base Treasury curve (FRED DGS3MO...DGS30, latest observation 2026-09-24, downloaded on the run).

## How to run
Python 3 with: matplotlib, numpy, scipy.
```
pip install matplotlib numpy scipy
python3 irrbb_nii_eve.py
```
Run from this folder. Cached data files are included, so no network is needed unless noted.

## Results (from the included run)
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


(Full results in [NOTES.md](NOTES.md).)

Full details: [NOTES.md](NOTES.md).

## Limitations
- Balance sheet, margins, betas, CPR, and Tier 1 are **assumed**, not real data; conclusions describe this toy bank only.
- Par yields treated as zero rates (no bootstrapping); coupons use the continuous rate as a proxy for the simple rate; discount spreads are a constant per instrument, whereas the BCBS framework allows spread choices (I hold them constant, which is one permitted convention but not the only one).
- Floating items valued to the next reset only (no margin value beyond it); no options besides mortgage prepayment (no term-deposit early withdrawal, no caps/floors on loans, no automatic-option add-on); no basis or credit-spread shocks.
- NMD interest on non-core balances is not in EVE; deposit pass-through in NII is instantaneous and constant, with no lag; static balance sheet, no growth or mix shift; single currency.
- Tier 1 taken as equal to book equity; no deductions. Standardized-framework details (e.g., 5% "other" treatment, tier-1 add-back for the NMD cap by segment) simplified.
- The 10y-driven NII repricing and tenor-matched reinvestment are simplifications; the nearly zero base-case NII sensitivity is largely a calibration outcome.
