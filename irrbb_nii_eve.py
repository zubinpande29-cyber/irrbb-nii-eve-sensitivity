"""IRRBB: change in EVE and 12m change in NII under the six BCBS (April 2016, d368) shock scenarios.
Stylized $10B bank. Base curve = latest FRED Treasury CMT yields (fallback: assumed curve, stated in output).
Run: python3 irrbb_nii_eve.py
"""
import io, json, subprocess, os, time
import numpy as np, pandas as pd
from scipy.optimize import brentq
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = os.path.dirname(os.path.abspath(__file__))
N = 360  # monthly grid, 30y
M = np.arange(N + 1); T = M / 12.0

# ---------------- (2) base curve from FRED ----------------
SER = {"DGS3MO": .25, "DGS6MO": .5, "DGS1": 1, "DGS2": 2, "DGS3": 3, "DGS5": 5, "DGS7": 7, "DGS10": 10, "DGS20": 20, "DGS30": 30}
ASSUMED = {.25: 3.7, .5: 3.7, 1: 3.6, 2: 3.6, 3: 3.7, 5: 3.9, 7: 4.1, 10: 4.3, 20: 4.8, 30: 4.8}  # only used on failure

def fetch(s):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}&cosd=2026-06-01"  # date-limited: full-history CSV downloads time out
    for attempt in range(3):
        try:
            raw = subprocess.run(["curl", "-sf", "-m", "30", url], capture_output=True, text=True, check=True).stdout  # curl: urllib stalled on FRED in this environment
            df = pd.read_csv(io.StringIO(raw)); df.columns = ["date", "v"]
            df["v"] = pd.to_numeric(df["v"], errors="coerce"); df = df.dropna()
            return df.iloc[-1]["date"], float(df.iloc[-1]["v"])
        except Exception as e:
            err = e; time.sleep(2)
    raise RuntimeError(err)

try:
    got = {t: fetch(s) for s, t in SER.items()}
    dates = {d for d, _ in got.values()}
    curve_src = f"FRED DGS series, latest obs per series (dates: {sorted(dates)})"
    ten = sorted(got); yld = np.array([got[t][1] for t in ten]) / 100
except Exception as e:
    curve_src = f"ASSUMED curve (FRED download failed twice: {e})"
    ten = sorted(ASSUMED); yld = np.array([ASSUMED[t] for t in ten]) / 100
z_knots = 2 * np.log(1 + yld / 2)  # semi-annual bond-equivalent yield -> continuous; par yield treated as zero rate (approximation)
def z0(t): return np.interp(t, ten, z_knots)

# ---------------- (3) BCBS scenarios, USD parameters ----------------
PAR, SHORT, LONG = 0.02, 0.03, 0.015
def floor_rate(t): return np.minimum(-0.01 + 0.0005 * np.asarray(t, float), 0.0)  # -1% at t=0, +5bp/yr, 0 from 20y
def delta(scn, t):
    t = np.asarray(t, float); s = np.exp(-t / 4); l = 1 - s
    return {"Parallel up": PAR + 0 * t, "Parallel down": -PAR + 0 * t,
            "Steepener": -0.65 * SHORT * s + 0.9 * LONG * l, "Flattener": 0.8 * SHORT * s - 0.6 * LONG * l,
            "Short rate up": SHORT * s, "Short rate down": -SHORT * s}[scn]
SCN = ["Parallel up", "Parallel down", "Steepener", "Flattener", "Short rate up", "Short rate down"]
def zs(scn, t):
    if scn == "Base": return z0(t)
    return np.maximum(z0(t) + delta(scn, t), floor_rate(t))

# ---------------- (1) stylized bank ($M) ----------------
# coupons are set at run time = base curve at the tranche tenor + margin (so book is at-market at t0)
A = [  # name, type, balance, rem. maturity yrs (or WAM), margin, reinvest tenor, CPR
 ("Cash & central bank reserves", "float", 800, 0.25, 0.000, 0.25, 0),
 ("Securities 0.5y bullet", "bullet", 300, 0.5, 0.002, 0.5, 0), ("Securities 2y bullet", "bullet", 700, 2, 0.002, 2, 0),
 ("Securities 4y bullet", "bullet", 900, 4, 0.002, 4, 0), ("Securities 8y bullet", "bullet", 500, 8, 0.002, 8, 0),
 ("Fixed commercial loans 2y WAM (amortizing)", "amort", 600, 2, 0.025, 2, 0),
 ("Fixed commercial loans 5y WAM (amortizing)", "amort", 1200, 5, 0.025, 5, 0),
 ("Floating commercial loans (3M reset)", "float", 2600, 0.25, 0.020, 0.25, 0),
 ("Fixed residential mortgages (22y WAM, CPR 8%)", "mort", 2000, 22, 0.015, 10, 0.08)]
OTHER_ASSETS = 400  # non-rate-sensitive (premises, goodwill, other): excluded from EVE/NII
TD = [("Term deposits 0.5y", "bullet", 750, 0.5, -0.0025, 0.5, 0), ("Term deposits 1y", "bullet", 450, 1, -0.0025, 1, 0),
      ("Term deposits 2y", "bullet", 300, 2, -0.0025, 2, 0)]
WF = [("Wholesale: short repo/CP (3M reset)", "float", 800, 0.25, 0.003, 0.25, 0),
      ("Wholesale: 3y senior bullet", "bullet", 800, 3, 0.012, 3, 0)]
# NMD: BCBS caps: (core share max, avg maturity cap yrs): retail transactional 90%/5y, retail non-transactional 70%/4.5y, wholesale 50%/4y
NMD = [("NMD retail transactional", 2000, 0.90, 5.0, 0.10), ("NMD retail non-transactional", 2500, 0.70, 4.5, 0.40),
       ("NMD wholesale/corporate", 1500, 0.50, 4.0, 0.60)]
EQUITY = 900.0; TIER1 = 900.0
TA = sum(a[2] for a in A) + OTHER_ASSETS
TL = sum(x[2] for x in TD + WF) + sum(n[1] for n in NMD)
assert abs(TA - 10000) < 1e-9 and abs(TA - TL - EQUITY) < 1e-9, (TA, TL)

def coupon(i): return float(z0(i[5]) + i[4])  # base coupon (approximately annual simple; continuous z used as proxy for the rate)
# NMD base rate paid = beta * base 3M rate (fixed for sensitivity runs)
R0 = {n[0]: n[4] * float(z0(.25)) for n in NMD}

def cf_bullet(B, c, n):
    n = int(round(n)); cf = np.zeros(N + 1); pr = np.zeros(N + 1)
    cf[1:n + 1] = B * c / 12; cf[n] += B; pr[n] = B; return cf, pr
def cf_amort(B, c, n, cpr):
    n = int(round(n * 12)); cf = np.zeros(N + 1); pr = np.zeros(N + 1); bal = B; r = c / 12; smm = 1 - (1 - cpr) ** (1 / 12)
    for m in range(1, n + 1):
        if bal <= 1e-9: break
        pmt = bal * r / (1 - (1 + r) ** -(n - m + 1)); it = bal * r; sch = pmt - it
        pre = (bal - sch) * smm if m < n else 0; cf[m] = it + sch + pre; pr[m] = sch + pre; bal -= sch + pre
    return cf, pr
def prepay_mult(scn):  # rate-dependent CPR: +/-1% move in 10y => -/+15% CPR multiplier, clipped to [0.5, 3]
    d = float(zs(scn, 10.0) - z0(10.0)); return float(np.clip(1 - 15 * d, 0.5, 3.0))
def flows(i, c, scn):
    kind = i[1]; B = i[2]
    if kind == "bullet": return cf_bullet(B, c, i[3] * 12)
    if kind == "float": return cf_bullet(B, c, 3 if i[3] <= 0.25 else i[3] * 12)  # priced to next reset (3M)
    if kind == "amort": return cf_amort(B, c, i[3], 0.0)
    if kind == "mort": return cf_amort(B, c, i[3], i[6] * prepay_mult(scn))

def pv(cf, scn, sp): return float(np.sum(cf / np.exp((zs(scn, T) + sp) * T)))
# calibrate a constant discount spread per instrument so base PV = par (at-market book)
SPREAD = {}
for i in A + TD + WF:
    cf, _ = flows(i, coupon(i), "Base")
    SPREAD[i[0]] = brentq(lambda s: pv(cf, "Base", s) - i[2], -0.05, 0.30)

# NMD behavioral run-off, parameterised by avg-life scale and beta scale
def nmd_pv_and_delta(scn, life_scale, beta_scale):
    d3 = float(zs(scn, .25) - z0(.25)); tot = 0.0; dnii = 0.0
    for name, B, core, life, beta in NMD:
        b = min(1.0, beta * beta_scale); r0 = R0[name]; r1 = max(0.0, r0 + b * d3)
        nm = int(round(2 * life * life_scale * 12)); cb = B * core  # linear amortisation: avg life = nm/2/12
        outstanding = cb * (1 - (np.arange(0, N + 1)) / nm); outstanding = np.clip(outstanding, 0, None)
        prin = np.zeros(N + 1); prin[1:nm + 1] = cb / nm
        intr = np.zeros(N + 1); intr[1:] = outstanding[:-1] * r1 / 12
        tot += float(np.sum((prin + intr) / np.exp(zs(scn, T) * T))) + B * (1 - core)  # non-core is overnight at par
        dnii += -B * (r1 - r0)  # 12m: immediate pass-through, static balance
    return tot, dnii

def item_nii_delta(i, c, scn):
    """12m NII change from repricing of rolled principal at the shocked curve (static balance sheet, reinvest at same tenor)."""
    _, pr = flows(i, c, scn); B = i[2]
    if i[1] == "float": cum = np.array([B * min(1.0, max(0.0, (m - 0.5) / 3)) for m in range(0, 13)])  # resets spread evenly over 3M
    else: cum = np.cumsum(pr[:13])
    dr = float(zs(scn, i[5]) - z0(i[5]))
    if i[1] == "float": dr = float(zs(scn, .25) - z0(.25))
    return float(sum(cum[m - 1] * dr / 12 for m in range(1, 13)))

def run(scn, life_scale=1.0, beta_scale=1.0):
    pa = sum(pv(flows(i, coupon(i), scn)[0], scn, SPREAD[i[0]]) for i in A)
    pl = sum(pv(flows(i, coupon(i), scn)[0], scn, SPREAD[i[0]]) for i in TD + WF)
    pn, dn = nmd_pv_and_delta(scn, life_scale, beta_scale)
    eve = pa - pl - pn
    if scn == "Base": return eve, 0.0
    dnii = sum(item_nii_delta(i, coupon(i), scn) for i in A) - sum(item_nii_delta(i, coupon(i), scn) for i in TD + WF) + dn
    return eve, dnii

def full(life_scale=1.0, beta_scale=1.0):
    e0, _ = run("Base", life_scale, beta_scale); rows = []
    for s in SCN:
        e, n = run(s, life_scale, beta_scale)
        rows.append({"scenario": s, "dEVE_$M": e - e0, "dEVE_%T1": 100 * (e - e0) / TIER1, "dNII12m_$M": n, "dNII_%T1": 100 * n / TIER1})
    return e0, pd.DataFrame(rows)

if __name__ == "__main__":
    print("Curve source:", curve_src)
    print("Tenor yields %:", dict(zip(ten, np.round(yld * 100, 3))))
    base_nii = sum(i[2] * coupon(i) for i in A) - sum(i[2] * coupon(i) for i in TD + WF) - sum(n[1] * R0[n[0]] for n in NMD)
    # assumptions table
    rows = []
    for i in A + TD + WF:
        rows.append({"item": i[0], "side": "Asset" if i in A else "Liability", "type": i[1], "balance_$M": i[2], "rem_maturity_yrs": i[3], "coupon_%": round(100 * coupon(i), 3), "margin_vs_curve_bp": round(1e4 * i[4]), "CPR": i[6]})
    for n in NMD:
        rows.append({"item": n[0], "side": "Liability", "type": "NMD", "balance_$M": n[1], "rem_maturity_yrs": f"core {int(n[2]*100)}% avg life {n[3]}y", "coupon_%": round(100 * R0[n[0]], 3), "margin_vs_curve_bp": f"beta {n[4]}", "CPR": 0})
    rows.append({"item": "Other non-rate-sensitive assets", "side": "Asset", "type": "n/a", "balance_$M": OTHER_ASSETS})
    rows.append({"item": "Equity (= Tier 1 here)", "side": "Equity", "type": "n/a", "balance_$M": EQUITY})
    pd.DataFrame(rows).to_csv(f"{OUT}/assumptions_table.csv", index=False)
    e0, df = full(); df.round(3).to_csv(f"{OUT}/scenario_results.csv", index=False)
    print(f"Base EVE (rate-sensitive) ${e0:,.1f}M ; Base annual NII (rate-sensitive) ${base_nii:,.1f}M ; Tier1 ${TIER1}M")
    print(df.round(2).to_string(index=False))
    wi = df["dEVE_%T1"].idxmin(); worst = df.loc[wi]
    print(f"Worst dEVE: {worst.scenario} {worst['dEVE_%T1']:.2f}% of T1 -> outlier(>15%)? {worst['dEVE_%T1'] < -15}")
    mins = {s: float(np.min(zs(s, T))) * 100 for s in SCN}; print("Min shocked rate % by scenario:", {k: round(v, 3) for k, v in mins.items()})
    print("Floor binding anywhere:", any(np.any(z0(T) + delta(s, T) < floor_rate(T)) for s in SCN))
    print("Mortgage CPR multipliers:", {s: round(prepay_mult(s), 3) for s in SCN})
    # sensitivity
    LS = [0.4, 0.6, 0.8, 1.0]; BS = [0.5, 0.75, 1.0, 1.25, 1.5]
    gE = np.zeros((len(BS), len(LS))); gN = np.zeros_like(gE)
    for a, b in enumerate(BS):
        for c, l in enumerate(LS):
            _, d = full(l, b); gE[a, c] = d["dEVE_%T1"].min(); gN[a, c] = d["dNII_%T1"].min()
    print("Worst dEVE %T1 (rows beta scale, cols NMD life scale)\n", pd.DataFrame(gE, index=BS, columns=LS).round(2))
    print("Worst dNII %T1\n", pd.DataFrame(gN, index=BS, columns=LS).round(2))
    for tag, (l, b) in {"life0.4_beta1": (0.4, 1), "life1_beta0.5": (1, .5), "life1_beta1.5": (1, 1.5)}.items():
        _, d = full(l, b); print(tag, d.round(2).to_dict("list")["dEVE_%T1"], d.round(2).to_dict("list")["dNII_%T1"])
    json.dump({"curve_src": curve_src, "base_eve": e0, "base_nii": base_nii, "worst": worst.to_dict(), "grid_eve": gE.tolist(), "grid_nii": gN.tolist()}, open(f"{OUT}/results_summary.json", "w"), indent=1, default=str)
    # charts
    C = ["#c0504d" if v < 0 else "#2e75b6" for v in df["dEVE_%T1"]]
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.6))
    ax[0].bar(df.scenario, df["dEVE_%T1"], color=C); ax[0].axhline(-15, color="k", ls="--", lw=1); ax[0].text(0, -14.3, "-15% Tier 1 outlier threshold", fontsize=8)
    ax[0].set_title("Change in EVE, % of Tier 1"); ax[1].bar(df.scenario, df["dNII_%T1"], color=["#c0504d" if v < 0 else "#2e75b6" for v in df["dNII_%T1"]]); ax[1].set_title("12-month change in NII, % of Tier 1")
    for a in ax: a.tick_params(axis="x", rotation=35); a.axhline(0, color="grey", lw=.6); a.set_ylabel("% of Tier 1")
    fig.suptitle("Stylized $10B bank, BCBS IRRBB six scenarios (USD params) - inputs illustrative", fontsize=10); fig.tight_layout(); fig.savefig(f"{OUT}/chart_eve_nii_by_scenario.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    for a, g, t in [(ax[0], gE, "Worst-scenario dEVE, % of Tier 1"), (ax[1], gN, "Worst-scenario dNII, % of Tier 1")]:
        im = a.imshow(g, cmap="RdBu", aspect="auto", vmin=-abs(g).max(), vmax=abs(g).max()); a.set_xticks(range(len(LS)), [f"{x:g}x" for x in LS]); a.set_yticks(range(len(BS)), [f"{x:g}x" for x in BS])
        a.set_xlabel("NMD avg-life scale (1x = BCBS caps)"); a.set_ylabel("Deposit beta scale"); a.set_title(t)
        for r in range(len(BS)):
            for c in range(len(LS)): a.text(c, r, f"{g[r, c]:.1f}", ha="center", va="center", fontsize=8)
    fig.tight_layout(); fig.savefig(f"{OUT}/chart_sensitivity_beta_nmd_life.png", dpi=150); plt.close(fig)
