"""
Desk tool 1c: historical analogue scenarios (docs/preregistration.md, tool 1c and change log).

Client question: "The last times the market looked like today, what happened over the next month?"

Snapshot of the market on day t (9 variables): EUR 2Y, U.S. 2Y, EUR 2s10s, U.S. 2s10s, 20-day
realised vol of the EUR and U.S. 10Y, log VIX, 3-month change of EURUSD, 6-month change of the
ECB deposit rate minus the fed funds rate (relative policy cycle). Each variable is standardised
with its mean and standard deviation up to t (past only).
Neighbours: the 10 closest past days (Euclidean distance, equal weights) whose 20-day outcome is
known at t, at least 20 business days apart (one episode counts once).
Scenario: the next-month changes of 7 variables over the 10 analogues.
Evaluation (Fridays 2010-2022): CRPS of the 10 analogues vs CRPS of the unconditional
distribution (all eligible past days), Diebold-Mariano one-sided. A variable passes if t > 1.65;
the tool is a forecast only if at least 4 of 7 pass, otherwise narrative context.

Outputs: reports/desk/analogues_eval.csv, reports/desk/analogues_example.csv
How to run (project root):  .venv/bin/python -m src.desk.analogues
"""

import numpy as np
import pandas as pd

from src.config import DATA_PROCESSED, PROJECT_ROOT
from src.features import HORIZON, slopes
from src.models import DEV_END, PURGE, newey_west_t

OUT = PROJECT_ROOT / "reports" / "desk"
K, MIN_GAP = 10, 20
FIRST_TEST, LAST_ROW = pd.Timestamp("2010-01-01"), DEV_END - PURGE   # hold-out untouched
EXAMPLE_DATE = pd.Timestamp("2022-12-02")                           # last evaluated Friday
STATE = ["EUR 2Y", "US 2Y", "EUR 2s10s", "US 2s10s", "EUR 10Y rvol", "US 10Y rvol",
         "log VIX", "EURUSD 3m chg", "policy cycle 6m"]
OUTCOMES = ["EUR 2Y", "EUR 10Y", "US 2Y", "US 10Y", "EUR 2s10s", "US 2s10s", "EURUSD"]


def tables(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    s = slopes(panel)
    rvol = lambda col: np.sqrt(((panel[col] * 100).diff() ** 2).rolling(20).mean())
    state = pd.DataFrame({
        "EUR 2Y": panel["EUR_2Y"], "US 2Y": panel["US_2Y"],
        "EUR 2s10s": s["EUR"], "US 2s10s": s["US"],
        "EUR 10Y rvol": rvol("EUR_10Y"), "US 10Y rvol": rvol("US_10Y"),
        "log VIX": np.log(panel["VIX"]),
        "EURUSD 3m chg": 100 * np.log(panel["EURUSD"]).diff(63),
        "policy cycle 6m": (panel["EUR_DFR"] - panel["US_FFR"]).diff(126),
    })
    levels = pd.DataFrame({
        "EUR 2Y": panel["EUR_2Y"] * 100, "EUR 10Y": panel["EUR_10Y"] * 100,
        "US 2Y": panel["US_2Y"] * 100, "US 10Y": panel["US_10Y"] * 100,
        "EUR 2s10s": s["EUR"], "US 2s10s": s["US"], "EURUSD": 100 * np.log(panel["EURUSD"]),
    })
    outcome = levels.shift(-HORIZON) - levels          # next 20 business days (bp, % for EURUSD)
    ok = state.notna().all(axis=1)
    return state[ok], outcome[ok]


def neighbours(state: pd.DataFrame, t: pd.Timestamp) -> tuple[list, pd.Index]:
    """The K analogue dates for day t, and the eligible past dates (outcome known at t)."""
    pos_t = state.index.get_loc(t)
    eligible = state.index[: max(pos_t - HORIZON, 0)]          # date <= t - 21 business days
    hist = state.loc[: t]
    z = (state - hist.mean()) / hist.std()                     # standardised with data up to t
    dist = np.sqrt(((z.loc[eligible] - z.loc[t]) ** 2).sum(axis=1)).sort_values()
    chosen, positions = [], []
    for d in dist.index:
        p = state.index.get_loc(d)
        if all(abs(p - q) >= MIN_GAP for q in positions):
            chosen.append(d)
            positions.append(p)
            if len(chosen) == K:
                break
    return chosen, eligible


def crps(sample: np.ndarray, y: float) -> float:
    """CRPS of an empirical distribution: E|X - y| - 0.5 E|X - X'| (sorted-sample formula)."""
    x = np.sort(sample[~np.isnan(sample)])
    n = len(x)
    spread = 2 * np.sum((2 * np.arange(1, n + 1) - n - 1) * x) / n ** 2
    return np.mean(np.abs(x - y)) - 0.5 * spread


def main() -> None:
    panel = pd.read_csv(DATA_PROCESSED / "panel_daily.csv", index_col=0, parse_dates=True)
    state, outcome = tables(panel)
    fridays = state.index[(state.index.day_of_week == 4) & (state.index >= FIRST_TEST)
                          & (state.index <= LAST_ROW)]
    rows = []
    for t in fridays:
        if outcome.loc[t].isna().any():
            continue
        chosen, eligible = neighbours(state, t)
        r = {"date": t}
        for v in OUTCOMES:
            y = outcome.at[t, v]
            r[f"{v}|analogue"] = crps(outcome.loc[chosen, v].values, y)
            r[f"{v}|uncond"] = crps(outcome.loc[eligible, v].values, y)
        rows.append(r)
    res = pd.DataFrame(rows).set_index("date")

    ev = []
    for v in OUTCOMES:
        d = res[f"{v}|uncond"] - res[f"{v}|analogue"]          # > 0: the analogues are better
        t_stat = newey_west_t(d, lags=HORIZON)
        ev.append({"variable": v, "Fridays": len(d),
                   "CRPS analogues": round(res[f"{v}|analogue"].mean(), 2),
                   "CRPS unconditional": round(res[f"{v}|uncond"].mean(), 2),
                   "gain %": round(100 * d.mean() / res[f"{v}|uncond"].mean(), 1),
                   "DM t": round(t_stat, 2), "passes": t_stat > 1.65})
    ev = pd.DataFrame(ev)
    OUT.mkdir(parents=True, exist_ok=True)
    ev.to_csv(OUT / "analogues_eval.csv", index=False)

    chosen, _ = neighbours(state, EXAMPLE_DATE)
    ex = outcome.loc[chosen].round(1)
    ex.index = ex.index.strftime("%Y-%m-%d")
    ex.loc["median"] = outcome.loc[chosen].median().round(1)
    ex.to_csv(OUT / "analogues_example.csv")

    pd.set_option("display.width", 160)
    print("Out of sample 2010-2022 (Fridays): CRPS of 10 analogues vs unconditional distribution\n")
    print(ev.to_string(index=False))
    n = int(ev["passes"].sum())
    print(f"\n{n}/7 variables pass -> tool 1c is {'a FORECAST' if n >= 4 else 'NARRATIVE CONTEXT only'} "
          f"(pre-registered rule: at least 4 of 7).")
    print(f"\nExample, {EXAMPLE_DATE.date()}: the 10 analogues and what followed over 20 business days\n")
    print(ex.to_string())


if __name__ == "__main__":
    main()
