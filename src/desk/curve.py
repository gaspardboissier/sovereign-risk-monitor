"""
Desk tool 3: where to issue on the curve (docs/preregistration.md, tool 3 and change log).

Client question (debt management office, supranational): "Which maturity is cheapest for me to
issue today, and will that last?"

3a  PCA of daily yield changes over a rolling 504-business-day window, four curves (EUR AAA, U.S.,
    Germany, France): share of variance of level / slope / curvature, loadings.
3b  Rich/cheap (U.S. and France only: the EUR AAA and Bundesbank curves are smoothed fits, so
    their residuals would measure the fit, not the market): yield minus its reconstruction from
    the first three components of the yield levels over the window, and its z-score.
    RICH = yield below the curve = the cheapest point for an issuer.
    Butterflies 2s5s10s = 2x5Y - 2Y - 10Y and 5s10s30s = 2x10Y - 5Y - 30Y (all curves), 1-year z-score.
    3-month carry (yield - 3M rate, over a quarter) and roll-down (yield(m) - yield(m - 0.25)).
3c  Do the gaps close? Change over the next 20 business days on the current value, Fridays
    2010-2022, pooled by curve, Driscoll-Kraay errors (NW 8). Pass: slope < 0, t < -1.65 and
    out-of-sample R2 > 0 against "no change" (annual refit on past Fridays, purged).

Outputs in reports/desk/: curve_pca.csv, curve_richcheap_2022-12-30.csv, curve_flies_2022-12-30.csv,
curve_carry_roll_2022-12-30.csv, curve_meanrev_eval.csv
How to run (project root):  .venv/bin/python -m src.desk.curve
"""

import numpy as np
import pandas as pd

from src.config import DATA_PROCESSED, PROJECT_ROOT
from src.features import HORIZON
from src.desk import period
from src.models import NW_LAGS, PURGE, r2_oos
from src.variants import zero_rate

OUT = PROJECT_ROOT / "reports" / "desk"
WINDOW, FLY_WINDOW, N_PC = 504, 252, 3
LAST_DAY, LAST_ROW = period.END, period.END - PURGE                  # dev: 2022 only, hold-out untouched
CURVES = {
    "EUR AAA": {0.25: "EUR_3M", 1: "EUR_1Y", 2: "EUR_2Y", 5: "EUR_5Y", 10: "EUR_10Y", 30: "EUR_30Y"},
    "US": {0.25: "US_3M", 1: "US_1Y", 2: "US_2Y", 3: "US_3Y", 5: "US_5Y", 7: "US_7Y", 10: "US_10Y",
           20: "US_20Y", 30: "US_30Y"},
    "Germany": {m: f"DE_{m}Y" for m in (1, 2, 3, 5, 7, 10, 15, 20, 30)},
    "France": {m: f"FR_{m}Y" for m in (2, 3, 5, 7, 10, 15, 20, 30)},
}
SHORT_RATE = {"EUR AAA": "EUR_3M", "US": "US_3M", "Germany": "EUR_3M", "France": "EUR_3M"}
RICH_CHEAP = ("US", "France")


def curve_bp(panel: pd.DataFrame, name: str) -> pd.DataFrame:
    c = pd.DataFrame({m: panel[col] * 100 for m, col in CURVES[name].items()})
    return c[c.index <= LAST_DAY].dropna()


def top_vectors(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    vals, vecs = np.linalg.eigh(np.cov(X, rowvar=False))
    order = np.argsort(vals)[::-1]
    return vals[order], vecs[:, order]


# --- 3a -------------------------------------------------------------------------------------
def pca_history(c: pd.DataFrame) -> pd.DataFrame:
    """Share of variance of the first three components of daily changes, at each month end."""
    d = c.diff().dropna()
    rows = []
    for t in d.index[WINDOW:][d.index[WINDOW:].is_month_end | (d.index[WINDOW:] == d.index[-1])]:
        vals, vecs = top_vectors(d.loc[:t].iloc[-WINDOW:].values)
        share = vals / vals.sum()
        rows.append({"date": t, "level %": 100 * share[0], "slope %": 100 * share[1],
                     "curvature %": 100 * share[2]})
    return pd.DataFrame(rows).set_index("date")


# --- 3b -------------------------------------------------------------------------------------
def residuals_at(c: pd.DataFrame, t: pd.Timestamp) -> tuple[pd.Series, pd.Series]:
    """Rich/cheap residual (bp) of each maturity on day t, and its z-score over the window."""
    W = c.loc[:t].iloc[-WINDOW:]
    mean = W.mean().values
    _, vecs = top_vectors(W.values)
    V = vecs[:, :N_PC]
    C = W.values - mean
    R = C - C @ V @ V.T                                 # residuals of every day of the window
    resid = pd.Series(R[-1], index=c.columns)
    return resid, resid / R.std(axis=0)


def flies(c: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"2s5s10s": 2 * c[5] - c[2] - c[10], "5s10s30s": 2 * c[10] - c[5] - c[30]})


def carry_roll(panel: pd.DataFrame, name: str) -> pd.DataFrame:
    c = curve_bp(panel, name)
    if 0.25 not in c.columns:
        c[0.25] = panel[SHORT_RATE[name]].reindex(c.index) * 100
    c = c[sorted(c.columns)]
    last = c.iloc[[-1]]
    rows = []
    for m in [x for x in c.columns if x >= 1]:
        y, y_short = last[m].iloc[0], last[0.25].iloc[0]
        rolled = zero_rate(last, m - 0.25).iloc[0]
        carry, roll = (y - y_short) / 4, y - rolled
        rows.append({"curve": name, "maturity (y)": m, "yield %": round(y / 100, 3),
                     "carry 3m (bp)": round(carry, 1), "roll-down 3m (bp)": round(roll, 1),
                     "carry + roll 3m (bp)": round(carry + roll, 1)})
    return pd.DataFrame(rows)


# --- 3c -------------------------------------------------------------------------------------
def driscoll_kraay(y: np.ndarray, x: np.ndarray, dates: np.ndarray, lags: int) -> tuple:
    X = np.column_stack([np.ones(len(x)), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    s = pd.DataFrame(X * e[:, None]).groupby(dates).sum().values     # one score per date
    S = s.T @ s
    for k in range(1, lags + 1):
        G = s[k:].T @ s[:-k]
        S += (1 - k / (lags + 1)) * (G + G.T)
    XtX_inv = np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(XtX_inv @ S @ XtX_inv))
    return beta, se


def pooled_test(name: str, values: pd.DataFrame) -> dict:
    """values: Friday x item table. Outcome = value(t+20 business days) - value(t)."""
    long = []
    for item in values.columns:
        v = values[item]
        long.append(pd.DataFrame({"date": v.index, "item": item, "x": v.values,
                                  "y": v.shift(-4).values - v.values}))    # 4 Fridays = 20 days
    p = pd.concat(long).dropna().reset_index(drop=True)      # unique row labels across items
    p = p[p["date"] <= LAST_ROW]
    ins = p[p["date"] >= period.FIRST_REPORT]
    beta, se = driscoll_kraay(ins["y"].values, ins["x"].values, ins["date"].values, NW_LAGS)
    preds = []
    for year in period.WALK_FORWARD_YEARS:
        start = pd.Timestamp(f"{year}-01-01")
        train = p[p["date"] < start - PURGE]
        test = p[(p["date"] >= start) & (p["date"] < pd.Timestamp(f"{year + 1}-01-01"))]
        if len(train) < 100 or test.empty:
            continue
        b = np.polyfit(train["x"], train["y"], 1)
        preds.append(pd.Series(np.polyval(b, test["x"]), index=test.index))
    f = pd.concat(preds)
    f = f[p.loc[f.index, "date"].dt.year.isin(period.REPORT_YEARS)]
    r2 = r2_oos(p.loc[f.index, "y"], f)
    slope, t = beta[1], beta[1] / se[1]
    return {"test": name, "items": values.shape[1], f"observations ({period.LABEL})": len(ins),
            "slope per 20 days": round(slope, 3), "t (Driscoll-Kraay)": round(t, 2),
            "half-life (months)": round(np.log(2) / -np.log(1 + slope), 1) if -1 < slope < 0 else None,
            "R2 OOS vs no change %": round(r2, 1), "passes": bool(slope < 0 and t < -1.65 and r2 > 0)}


def main() -> None:
    panel = period.cut(pd.read_csv(DATA_PROCESSED / "panel_daily.csv", index_col=0, parse_dates=True))
    pca_rows, rc_rows, fly_rows, carry_rows, tests = [], [], [], [], []

    for name in CURVES:
        c = curve_bp(panel, name)
        h = pca_history(c)
        last = h.iloc[-1]
        pca_rows.append({"curve": name, "as of": h.index[-1].date(),
                         **{k: round(v, 1) for k, v in last.items()},
                         **{f"{k} (2006-{LAST_DAY.year} avg)": round(v, 1) for k, v in h.mean().items()}})
        f = flies(c)
        z = (f - f.rolling(FLY_WINDOW).mean()) / f.rolling(FLY_WINDOW).std()
        for fly in f.columns:
            fly_rows.append({"curve": name, "butterfly": fly, "bp": round(f[fly].iloc[-1], 1),
                             "z (1y)": round(z[fly].iloc[-1], 2)})
        carry_rows.append(carry_roll(panel, name))
        fridays = f.index[(f.index.day_of_week == 4)]
        tests.append(pooled_test(f"{name} butterflies", f.loc[fridays]))

        if name in RICH_CHEAP:
            dates = c.index[(c.index.day_of_week == 4) & (c.index >= c.index[WINDOW])]
            resid = pd.DataFrame({t: residuals_at(c, t)[0] for t in dates}).T
            tests.append(pooled_test(f"{name} rich/cheap", resid))
            r, zr = residuals_at(c, c.index[-1])
            for m in c.columns:
                rc_rows.append({"curve": name, "maturity (y)": m, "residual (bp)": round(r[m], 1),
                                "z": round(zr[m], 2),
                                "reading for an issuer": "rich: cheap to issue" if zr[m] < -1
                                else ("cheap: expensive to issue" if zr[m] > 1 else "in line")})

    last = curve_bp(panel, "US").index[-1].strftime("%Y-%m-%d")       # dev: 2022-12-30
    sets = {"curve_pca.csv": pca_rows, f"curve_richcheap_{last}.csv": rc_rows,
            f"curve_flies_{last}.csv": fly_rows, "curve_meanrev_eval.csv": tests}
    for fname, rows in sets.items():
        pd.DataFrame(rows).to_csv(period.out_file(fname), index=False)
    pd.concat(carry_rows).to_csv(period.out_file(f"curve_carry_roll_{last}.csv"), index=False)

    pd.set_option("display.width", 190)
    for title, rows in (("3a PCA of daily changes (2-year window)", pca_rows),
                        ("3b Rich/cheap on 30 Dec 2022 (U.S., France)", rc_rows),
                        ("3b Butterflies on 30 Dec 2022", fly_rows),
                        ("3c Do the gaps close within a month? (pre-registered tests)", tests)):
        print(f"\n== {title}\n" + pd.DataFrame(rows).to_string(index=False))
    cr = pd.concat(carry_rows)
    print("\n== 3b Carry + roll-down over 3 months, 30 Dec 2022 (bp)\n"
          + cr.pivot(index="maturity (y)", columns="curve", values="carry + roll 3m (bp)").to_string())


if __name__ == "__main__":
    main()
