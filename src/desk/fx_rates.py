"""
Desk tool 2b: EURUSD versus rates (docs/preregistration.md, tool 2b and change log of 8 Dec 2026).

Client question (reserve manager): "Is EURUSD where rate differentials put it, or far from it?"

Rolling OLS over the past 504 business days (2 years) of log EURUSD on: EUR-U.S. 2Y spread,
EUR-U.S. 10Y spread, EUR 2s10s, U.S. 2s10s, log VIX, log Brent.
    rates-implied EURUSD = fitted value;   gap (%) = 100 x (log EURUSD - fitted); z-score of the
    gap over the same window.
Caveat stated in advance: a regression in levels of non-stationary series can be spurious; the
gap describes where EURUSD stands relative to its recent co-movement with rates, it is not a fair
value in the economic sense.
Timing: the ECB reference rate is fixed at 14:15 CET, before the closes, so the gap used on day t
is computed with all data of day t-1; outcome = 100 x log change of EURUSD from t to t+20.
Test (Fridays, NW 8 lags): next 20-day change on the gap. Pass: slope < 0 with t < -1.65 (in
sample 2006-2022) AND out-of-sample R2 > 0 against "no change" (annual refit, 2010-2022).

Outputs: reports/desk/fx_rates_eval.csv, reports/desk/fx_rates_daily.csv, reports/desk/fx_rates.png
How to run (project root):  .venv/bin/python -m src.desk.fx_rates
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import DATA_PROCESSED, PROJECT_ROOT
from src.expectations import ols_hac
from src.features import HORIZON, slopes
from src.desk import period
from src.models import NW_LAGS, PURGE, r2_oos, split

WINDOW = 504
LAST_ROW = period.END - PURGE         # dev: 2 Dec 2022, the last Friday whose outcome ends in 2022
REGRESSORS = ["2Y spread", "10Y spread", "EUR 2s10s", "US 2s10s", "log VIX", "log Brent"]


def inputs(panel: pd.DataFrame) -> pd.DataFrame:
    s = slopes(panel)
    return pd.DataFrame({
        "log EURUSD": np.log(panel["EURUSD"]),
        "2Y spread": panel["EUR_2Y"] - panel["US_2Y"], "10Y spread": panel["EUR_10Y"] - panel["US_10Y"],
        "EUR 2s10s": s["EUR"] / 100, "US 2s10s": s["US"] / 100,
        "log VIX": np.log(panel["VIX"]), "log Brent": np.log(panel["BRENT"]),
    }).dropna()


def rolling_gap(x: pd.DataFrame) -> pd.DataFrame:
    """For each day, OLS on the previous WINDOW days including that day; gap = residual of that day."""
    y, X = x["log EURUSD"].values, np.column_stack([np.ones(len(x)), x[REGRESSORS].values])
    fitted = np.full(len(x), np.nan)
    gap_hist = {}
    for i in range(WINDOW - 1, len(x)):
        sl = slice(i - WINDOW + 1, i + 1)
        beta, *_ = np.linalg.lstsq(X[sl], y[sl], rcond=None)
        res = y[sl] - X[sl] @ beta
        fitted[i] = X[i] @ beta
        gap_hist[i] = (res[-1] - res.mean()) / res.std()
    out = pd.DataFrame(index=x.index)
    out["rates-implied EURUSD"] = np.exp(fitted)
    out["EURUSD"] = np.exp(y)
    out["gap %"] = 100 * (y - fitted)
    out["gap z"] = pd.Series(gap_hist).reindex(range(len(x))).values
    return out


def main() -> None:
    panel = period.cut(pd.read_csv(DATA_PROCESSED / "panel_daily.csv", index_col=0, parse_dates=True))
    x = inputs(panel)
    g = rolling_gap(x)
    log_fx = np.log(panel["EURUSD"]).reindex(g.index)
    g["outcome"] = 100 * (log_fx.shift(-HORIZON) - log_fx)          # t -> t+20
    g["gap used"] = g["gap %"].shift(1)                              # known before the 14:15 fix
    w = g[(g.index.day_of_week == 4) & (g.index <= LAST_ROW)].dropna(subset=["gap used", "outcome"])

    wi = w if period.PERIOD == "dev" else w[w.index >= period.FIRST_REPORT]   # dev: all 2006-2022 Fridays
    ins = ols_hac(wi["outcome"].values, wi["gap used"].values, NW_LAGS)
    preds = []
    for year in period.WALK_FORWARD_YEARS:
        train, test = split(w, year)
        if len(train) < 52:
            continue
        b = np.polyfit(train["gap used"], train["outcome"], 1)
        preds.append(pd.Series(np.polyval(b, test["gap used"]), index=test.index))
    f = pd.concat(preds)
    f = f[f.index.year.isin(period.REPORT_YEARS)]
    y = w.loc[f.index, "outcome"]
    r2 = r2_oos(y, f)
    hit = ((np.sign(f) == np.sign(y))[y != 0]).mean()
    passes = ins["beta"] < 0 and ins["t(beta=0)"] < -1.65 and r2 > 0
    ev = pd.DataFrame([{"in-sample Fridays": ins["n"], "slope (% per % of gap)": round(ins["beta"], 3),
                        "t (NW 8)": round(ins["t(beta=0)"], 2), "R2 in sample %": round(ins["R2 (%)"], 1),
                        f"OOS Fridays {period.LABEL}": len(f), "R2 OOS vs no change %": round(r2, 1),
                        "direction hit %": round(100 * hit, 1), "passes": passes}])
    ev.to_csv(period.out_file("fx_rates_eval.csv"), index=False)
    g.drop(columns=["outcome"]).round(4).to_csv(period.out_file("fx_rates_daily.csv"))

    d = g
    fig, ax = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True)
    ax[0].plot(d.index, d["EURUSD"], color="#333333", lw=0.9, label="EURUSD")
    ax[0].plot(d.index, d["rates-implied EURUSD"], color="#2456d6", lw=0.9, label="rates-implied (rolling 2y)")
    ax[0].legend(frameon=False); ax[0].set_title("EURUSD and its rates-implied level", loc="left")
    ax[1].plot(d.index, d["gap %"], color="#e0691f", lw=0.8); ax[1].axhline(0, color="grey", lw=0.6)
    ax[1].set_ylabel("%"); ax[1].set_title("Gap (EURUSD minus rates-implied)", loc="left")
    fig.text(0.99, 0.01, "Regression in levels: description of co-movement, not an economic fair value.",
             ha="right", fontsize=7, color="grey")
    fig.tight_layout(); fig.savefig(period.out_file("fx_rates.png"), dpi=130); plt.close(fig)

    pd.set_option("display.width", 170)
    print(ev.to_string(index=False))
    print(f"\nTool 2b {'PASSES' if passes else 'FAILS'} the pre-registered rule "
          f"(slope < 0, t < -1.65 and R2 OOS > 0).")
    print(f"Gap on {d.index[-1].date()}: {d['gap %'].iloc[-1]:+.1f}% (z = {d['gap z'].iloc[-1]:+.1f}); "
          f"typical size: median |gap| {d['gap %'].abs().median():.1f}%.")


if __name__ == "__main__":
    main()
