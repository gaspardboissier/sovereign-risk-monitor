"""
Desk tool 1b: event-day risk (docs/preregistration.md, tool 1b and change log of 8 Dec 2026).

Client question: "Which upcoming dates carry the most rate risk, and how big is a typical move?"

For the 2Y and 10Y yields (EUR AAA spot curve, U.S. Treasuries), on each trading day t:
    target   log |daily change| in bp (floor 0.5 bp: U.S. yields are quoted to 1 bp)
    HAR      log realised volatility over 5, 20, 60 days, up to t-1
    events   one dummy per type: ECB, FOMC, US_CPI, US_NFP
             timing: ECB (13:45 CET), CPI and NFP (14:30 CET) are before the European close
             -> day t for both zones; FOMC (20:00 CET) -> day t for the U.S., t+1 for the EUR curve
Walk-forward, re-estimated every 1 January (test years 2010-2022, purged), HAR with dummies
against the same HAR without dummies. Diebold-Mariano on squared errors, one-sided.
Pass (per series): t > 1.65 on all days AND on event days.
Descriptive, in sample 2004-2022: event-day multiplier = exp(dummy coefficient), with a
95% interval from heteroskedasticity-robust standard errors.

Outputs: reports/desk/event_risk_eval.csv, reports/desk/event_multipliers.csv
How to run (project root):  .venv/bin/python -m src.desk.event_risk
"""

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from src.config import DATA_RAW, PROJECT_ROOT
from src.desk import period
from src.models import newey_west_t, split

CALENDAR = PROJECT_ROOT / "data" / "events" / "calendar.csv"
SERIES = ["EUR_2Y", "EUR_10Y", "US_2Y", "US_10Y"]
EVENTS = ["ECB", "FOMC", "US_CPI", "US_NFP"]
AFTER_EUROPEAN_CLOSE = {"FOMC"}       # enters the EUR model on the next EUR trading day
FLOOR_BP = 0.5
LAST_DAY = period.END                   # dev: 31 Dec 2022, course hold-out untouched
HAR_D = ["har_5", "har_20", "har_60"]


def load(name: str) -> pd.Series:
    """Yield in bp on the series' own trading days (raw file, no forward-filled holidays)."""
    raw = pd.read_csv(DATA_RAW / f"{name}.csv", parse_dates=["date"]).set_index("date")["value"]
    return (raw.dropna() * 100).sort_index()


def event_days(trading_days: pd.DatetimeIndex, dates: pd.Series, next_day: bool) -> pd.Series:
    """Dummy on the trading day of each event (the next trading day if the event falls on a
    non-trading day, or if next_day=True because it happens after this market's close)."""
    pos = trading_days.searchsorted(pd.DatetimeIndex(dates), side="right" if next_day else "left")
    pos = pos[pos < len(trading_days)]
    flag = pd.Series(0.0, index=trading_days)
    flag.iloc[np.unique(pos)] = 1.0
    return flag


def design(name: str, cal: pd.DataFrame, last_day: pd.Timestamp = LAST_DAY) -> pd.DataFrame:
    y = load(name)
    ch = y.diff()
    d = pd.DataFrame({"target": np.log(np.maximum(ch.abs(), FLOOR_BP))})
    for k in (5, 20, 60):
        rv = np.sqrt((ch ** 2).rolling(k).mean())
        d[f"har_{k}"] = np.log(np.maximum(rv, FLOOR_BP)).shift(1)       # known before day t
    zone = name.split("_")[0]
    for ev in EVENTS:
        late = zone == "EUR" and ev in AFTER_EUROPEAN_CLOSE
        d[ev] = event_days(d.index, cal.loc[cal["event"] == ev, "date"], next_day=late)
    d["abs_bp"] = ch.abs()
    d = d.dropna()
    return d[d.index <= last_day]


def walk_forward(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for year in period.WALK_FORWARD_YEARS:
        train, test = split(d, year)
        if test.empty:
            continue
        p = pd.DataFrame({"actual": test["target"],
                          "any_event": test[EVENTS].max(axis=1)}, index=test.index)
        p["har"] = LinearRegression().fit(train[HAR_D], train["target"]).predict(test[HAR_D])
        p["har_events"] = LinearRegression().fit(train[HAR_D + EVENTS], train["target"]).predict(
            test[HAR_D + EVENTS])
        rows.append(p)
    return pd.concat(rows)


def robust_ols(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """OLS with a constant, White (heteroskedasticity-robust) standard errors."""
    X = np.column_stack([np.ones(len(X)), X])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    XtX_inv = np.linalg.inv(X.T @ X)
    cov = XtX_inv @ (X * e[:, None] ** 2).T @ X @ XtX_inv
    return beta, np.sqrt(np.diag(cov))


def main() -> None:
    cal = pd.read_csv(CALENDAR, parse_dates=["date"])
    evals, mults = [], []
    for name in SERIES:
        d = design(name, cal)
        p = walk_forward(d)
        p = p[p.index.year.isin(period.REPORT_YEARS)]          # statistics on the reported years only
        loss_diff = (p["actual"] - p["har"]) ** 2 - (p["actual"] - p["har_events"]) ** 2
        row = {"series": name}
        for label, mask in (("all days", slice(None)), ("event days", p["any_event"] == 1)):
            ld = loss_diff[mask]
            mse_har = ((p["actual"] - p["har"]) ** 2)[mask].mean()
            row[f"n ({label})"] = len(ld)
            row[f"MSE gain % ({label})"] = round(100 * ld.mean() / mse_har, 1)
            row[f"DM t ({label})"] = round(newey_west_t(ld, lags=0), 2)
        row["passes"] = row["DM t (all days)"] > 1.65 and row["DM t (event days)"] > 1.65
        evals.append(row)

        beta, se = robust_ols(d["target"].values, d[HAR_D + EVENTS].values)
        quiet = d[d[EVENTS].max(axis=1) == 0]["abs_bp"].median()
        for i, ev in enumerate(EVENTS, start=1 + len(HAR_D)):
            on = d[d[ev] == 1]
            mults.append({"series": name, "event": ev, "n days": len(on),
                          "multiplier": round(np.exp(beta[i]), 2),
                          "95% low": round(np.exp(beta[i] - 1.96 * se[i]), 2),
                          "95% high": round(np.exp(beta[i] + 1.96 * se[i]), 2),
                          "median |move| bp on event days": round(on["abs_bp"].median(), 1),
                          "median |move| bp on quiet days": round(quiet, 1)})
    ev_t, mu_t = pd.DataFrame(evals), pd.DataFrame(mults)
    ev_t.to_csv(period.out_file("event_risk_eval.csv"), index=False)
    mu_t.to_csv(period.out_file("event_multipliers.csv"), index=False)
    pd.set_option("display.width", 180)
    print(f"Out of sample {period.LABEL}: HAR + event dummies vs HAR (loss = squared error of log |change|)\n")
    print(ev_t.to_string(index=False))
    print(f"\nIn sample 2004-{LAST_DAY.year}: event-day multiplier of the typical absolute move (HAR held fixed)\n")
    print(mu_t.to_string(index=False))
    print(f"\nTool 1b passes on {int(ev_t['passes'].sum())}/{len(ev_t)} series (pre-registered rule).")


if __name__ == "__main__":
    main()
