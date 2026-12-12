"""
Desk edition: the snapshot the website reads -> site_data/desk/snapshot.json

The evaluation scripts in src/desk/ answer "does this tool work?" (2010-2022, rules fixed
beforehand). This script answers "what does each tool say today?", using exactly the same
definitions, and writes one small JSON file for src/desk/build_site.py.

Hold-out rule: until the course final test is done, "today" is AS_OF = 30 Dec 2022 and the panel
is cut at that date BEFORE anything is computed, so no number on the site can use 2023-2026 data.
Switching the site to live data = setting HOLD_OUT_MODE to False (after the final test only).

Every block carries the verdict of its pre-registered test, so the site can say plainly which
numbers are tested forecasts and which are context.

How to run (project root):  .venv/bin/python -m src.desk.publish
"""

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from src.config import DATA_PROCESSED, DATA_RAW, PROJECT_ROOT
from src.desk import analogues, curve, event_risk, fx_rates
from src.desk.ranges import series_table
from src.expectations import zero_rate
from src.features import HORIZON
from src.models import PURGE
from src.risk import HAR, volatility_columns

HOLD_OUT_MODE = True
DEV_AS_OF = pd.Timestamp("2022-12-30")
OUT = PROJECT_ROOT / "site_data" / "desk"
REPORTS = PROJECT_ROOT / "reports" / "desk"
CALENDAR = PROJECT_ROOT / "data" / "events" / "calendar.csv"            # past events, built by src/desk/events.py
SCHEDULED = PROJECT_ROOT / "data" / "events" / "scheduled.csv"          # forward calendars, copied by hand
LEVELS = (0.8, 0.9)
EVENT_NAMES = {"ECB": "ECB monetary policy meeting", "FOMC": "FOMC decision",
               "US_CPI": "U.S. CPI release", "US_NFP": "U.S. employment report"}
EVENT_HORIZON_DAYS = 35          # calendar days of upcoming events shown on the site


def load_panel() -> tuple[pd.DataFrame, pd.Timestamp]:
    panel = pd.read_csv(DATA_PROCESSED / "panel_daily.csv", index_col=0, parse_dates=True)
    as_of = DEV_AS_OF if HOLD_OUT_MODE else panel.index[-1]
    return panel[panel.index <= as_of], as_of            # cut first: nothing after as_of exists below


def r(x, digits: int = 1):
    """Round for JSON; NaN -> None."""
    return None if x is None or pd.isna(x) else round(float(x), digits)


# --- tool 1a: one-month ranges ------------------------------------------------------------
def live_range(level: pd.Series, centre: pd.Series, as_of: pd.Timestamp) -> dict:
    """Same construction as src/desk/ranges.py, fitted on everything known at as_of:
    HAR refit every 1 January (out-of-sample scaled errors for the conformal quantile),
    then one last fit on all Fridays whose 20-day outcome is known, applied to as_of."""
    level = level.dropna()
    d = volatility_columns(level)
    d["actual"] = level.shift(-HORIZON) - level
    d["centre"] = centre.reindex(d.index)
    now = d.loc[as_of]                                           # HAR inputs known at as_of
    fri = d[(d.index.day_of_week == 4) & (d.index <= as_of - PURGE)].dropna(subset=HAR + ["centre", "actual"])

    errs = []                                                    # out-of-sample scaled errors
    for year in range(2010, as_of.year + 1):
        start = pd.Timestamp(f"{year}-01-01")
        train = fri[fri.index < start - PURGE].dropna(subset=["target_log_rv"])
        test = fri[(fri.index >= start) & (fri.index.year == year)]
        if test.empty or len(train) < 100:
            continue
        vol = np.exp(LinearRegression().fit(train[HAR], train["target_log_rv"]).predict(test[HAR]))
        errs.append((test["actual"] - test["centre"]).abs() / (vol * np.sqrt(HORIZON)))
    errs = pd.concat(errs)

    train = fri.dropna(subset=["target_log_rv"])                 # its 20-day window ends before as_of
    model = LinearRegression().fit(train[HAR], train["target_log_rv"])
    scale = float(np.exp(model.predict(now[HAR].to_frame().T.astype(float))[0]) * np.sqrt(HORIZON))
    c = float(now["centre"])
    out = {"level": r(level.loc[as_of], 2), "centre": r(c), "scale": r(scale)}
    for lv in LEVELS:
        q = float(np.quantile(errs, lv))
        out[f"low_{int(lv * 100)}"], out[f"high_{int(lv * 100)}"] = r(c - q * scale), r(c + q * scale)
    return out


def ranges_block(panel: pd.DataFrame, as_of: pd.Timestamp) -> list:
    verdict = pd.read_csv(REPORTS / "ranges_verdict.csv").set_index("series")
    ev = pd.read_csv(REPORTS / "ranges_eval.csv")
    ev = ev[ev["level"] == 80].set_index(["series", "weeks"])
    rows = []
    for name, (level, centre, unit) in series_table(panel).items():
        rg = live_range(level, centre, as_of)
        rows.append({"series": name, "unit": unit, **rg,
                     "passes": bool(verdict.loc[name, "adaptive_passes"]),
                     "coverage_all": r(ev.loc[(name, "all"), "coverage_adaptive"]),
                     "coverage_stress": r(ev.loc[(name, "volatile"), "coverage_adaptive"]),
                     "coverage_stress_fixed": r(ev.loc[(name, "volatile"), "coverage_constant"])})
    return rows


# --- tool 1b: upcoming events and the typical move ------------------------------------------
def all_events() -> pd.DataFrame:
    """Past calendar plus the official forward calendars (ECB, Fed, BLS), one row per (date, event).
    scheduled.csv is copied by hand from the official pages (its source column says which), because
    the ECB page lists future meetings but the past-calendar builder reads past ones only, and the
    CPI and payroll dates of calendar.csv come from data already published.
    Left out on purpose: the FOMC meeting of 26-27 Oct 2027, which the Fed announced (12 Nov 2026)
    as a strategy discussion without a policy decision, like the unscheduled meetings excluded
    from calendar.csv."""
    cal = pd.read_csv(CALENDAR, parse_dates=["date"])
    sched = pd.read_csv(SCHEDULED, parse_dates=["date"])[["date", "event"]]
    return pd.concat([cal, sched]).drop_duplicates(["date", "event"]).sort_values("date").reset_index(drop=True)


def check_forward_calendar(events: pd.DataFrame, as_of: pd.Timestamp) -> None:
    """Every event type must have a known date within the next 70 days (the longest normal gap
    between two meetings is about 7 weeks); otherwise scheduled.csv needs its next year added."""
    for ev in event_risk.EVENTS:
        nxt = events[(events["event"] == ev) & (events["date"] > as_of)]["date"]
        if nxt.empty or nxt.iloc[0] > as_of + pd.Timedelta(days=70):
            print(f"WARNING: no {ev} date in the next 70 days: update data/events/scheduled.csv")


def events_block(as_of: pd.Timestamp) -> dict:
    cal = pd.read_csv(CALENDAR, parse_dates=["date"])           # the evaluated sample, as in tool 1b
    events = all_events()
    check_forward_calendar(events, as_of)
    upcoming = events[(events["date"] > as_of) & (events["date"] <= as_of + pd.Timedelta(days=EVENT_HORIZON_DAYS))]
    verdict = pd.read_csv(REPORTS / "event_risk_eval.csv").set_index("series")["passes"]
    typical = {}
    for name in event_risk.SERIES:
        d = event_risk.design(name, cal)                   # 2004-2022, the evaluated sample
        d = d[d.index <= as_of]
        X = d[event_risk.HAR_D + event_risk.EVENTS].values
        beta, _ = event_risk.robust_ols(d["target"].values, X)
        resid = d["target"].values - np.column_stack([np.ones(len(X)), X]) @ beta
        to_median = float(np.median(np.exp(resid)))       # log model -> typical (median) move
        y = event_risk.load(name)
        ch = y[y.index <= as_of].diff()
        har_now = [np.log(max(np.sqrt((ch.iloc[-k:] ** 2).mean()), event_risk.FLOOR_BP)) for k in (5, 20, 60)]
        quiet = float(np.exp(beta[0] + np.dot(beta[1:4], har_now)) * to_median)
        mult = {ev: float(np.exp(beta[4 + i])) for i, ev in enumerate(event_risk.EVENTS)}
        typical[name] = {"quiet_bp": r(quiet), "multiplier": {k: r(v, 2) for k, v in mult.items()},
                         "passes": bool(verdict[name])}
    rows = []
    for _, e in upcoming.iterrows():
        moves = {}
        for name, t in typical.items():
            m = t["multiplier"][e["event"]]
            moves[name] = {"bp": r(t["quiet_bp"] * m), "x": m,
                           "next_day": name.startswith("EUR") and e["event"] in event_risk.AFTER_EUROPEAN_CLOSE}
        rows.append({"date": e["date"].strftime("%Y-%m-%d"), "event": e["event"],
                     "label": EVENT_NAMES[e["event"]], "moves": moves})
    return {"upcoming": rows, "series": typical}


# --- tool 1c: analogues (narrative only) ----------------------------------------------------
def analogues_block(panel: pd.DataFrame, as_of: pd.Timestamp) -> dict:
    state, outcome = analogues.tables(panel)
    t = state.index[state.index <= as_of][-1]
    chosen, _ = analogues.neighbours(state, t)
    sc = outcome.loc[chosen]
    return {"date": t.strftime("%Y-%m-%d"),
            "analogues": [{"date": d.strftime("%Y-%m-%d"), **{k: r(v) for k, v in sc.loc[d].items()}}
                          for d in sorted(chosen)],
            "median": {k: r(v) for k, v in sc.median().items()},
            "verdict": "fails (0/7 variables beat the unconditional distribution): narrative only"}


# --- tool 2: hedged yields and EURUSD vs rates ------------------------------------------------
def hedged_block(panel: pd.DataFrame) -> dict:
    cost = (panel["US_3M"] - panel["EUR_3M"]) * 100
    d = pd.DataFrame({"hedge_cost": cost, "ust": panel["US_10Y"] * 100, "eur_aaa": panel["EUR_10Y"] * 100,
                      "bund": panel["DE_10Y"] * 100, "oat": panel["FR_10Y"] * 100}).dropna(subset=["ust", "eur_aaa", "hedge_cost"])
    d["ust_hedged_eur"] = d["ust"] - d["hedge_cost"]
    for k in ("eur_aaa", "bund", "oat"):
        d[f"pickup_{k}"] = d["ust_hedged_eur"] - d[k]             # EUR investor: hedged UST minus euro bond
    last = d.iloc[-1]
    s = d["pickup_eur_aaa"]
    weekly = d[d.index.day_of_week == 4]
    return {"as_of": d.index[-1].strftime("%Y-%m-%d"),
            "hedge_cost": r(last["hedge_cost"]), "ust": r(last["ust"]), "ust_hedged_eur": r(last["ust_hedged_eur"]),
            "eur_aaa": r(last["eur_aaa"]), "bund": r(last["bund"]), "oat": r(last["oat"]),
            "pickup": {k: r(last[f"pickup_{k}"]) for k in ("eur_aaa", "bund", "oat")},
            "pickup_percentile": int(round(100 * (s <= s.iloc[-1]).mean())),
            "pickup_1m_change": r(s.iloc[-1] - s.iloc[-22]),
            "history": {"dates": weekly.index.strftime("%Y-%m-%d").tolist(),
                        "pickup_eur_aaa": weekly["pickup_eur_aaa"].round(1).tolist(),
                        "pickup_bund": weekly["pickup_bund"].round(1).tolist()}}


def fx_block(panel: pd.DataFrame) -> dict:
    x = fx_rates.inputs(panel)
    g = fx_rates.rolling_gap(x.iloc[-(fx_rates.WINDOW + 520):]).dropna(subset=["gap %"])
    last = g.iloc[-1]
    ev = pd.read_csv(REPORTS / "fx_rates_eval.csv").iloc[0]
    weekly = g[g.index.day_of_week == 4]
    return {"eurusd": r(last["EURUSD"], 4), "implied": r(last["rates-implied EURUSD"], 4),
            "gap_pct": r(last["gap %"]), "gap_z": r(last["gap z"], 2),
            "r2_oos": r(ev["R2 OOS vs no change %"]), "passes": bool(ev["passes"]),
            "history": {"dates": weekly.index.strftime("%Y-%m-%d").tolist(),
                        "eurusd": weekly["EURUSD"].round(4).tolist(),
                        "implied": weekly["rates-implied EURUSD"].round(4).tolist()}}


# --- tool 3: where to issue -------------------------------------------------------------------
def curve_block(panel: pd.DataFrame) -> dict:
    out = {"rich_cheap": {}, "flies": [], "carry_roll": {}, "pca": []}
    for name, cols in curve.CURVES.items():
        c = pd.DataFrame({m: panel[col] * 100 for m, col in cols.items()}).dropna()
        f = curve.flies(c)
        z = (f - f.rolling(curve.FLY_WINDOW).mean()) / f.rolling(curve.FLY_WINDOW).std()
        out["flies"] += [{"curve": name, "fly": k, "bp": r(f[k].iloc[-1]), "z": r(z[k].iloc[-1], 2)} for k in f.columns]
        if name in curve.RICH_CHEAP:
            res, zr = curve.residuals_at(c, c.index[-1])
            out["rich_cheap"][name] = [{"maturity": float(m), "bp": r(res[m]), "z": r(zr[m], 2)} for m in c.columns]
        cc = c.copy()
        if 0.25 not in cc.columns:
            cc[0.25] = panel[curve.SHORT_RATE[name]].reindex(cc.index) * 100
        cc = cc[sorted(cc.columns)]
        last = cc.iloc[[-1]]
        y_short = last[0.25].iloc[0]
        out["carry_roll"][name] = [{"maturity": float(m), "yield": r(last[m].iloc[0] / 100, 3),
                                    "carry": r((last[m].iloc[0] - y_short) / 4),
                                    "roll": r(last[m].iloc[0] - zero_rate(last, m - 0.25).iloc[0])}
                                   for m in cc.columns if m >= 1]
        vals, _ = curve.top_vectors(c.diff().dropna().iloc[-curve.WINDOW:].values)
        share = 100 * vals / vals.sum()
        out["pca"].append({"curve": name, "level": r(share[0]), "slope": r(share[1]), "curvature": r(share[2])})
    tests = pd.read_csv(REPORTS / "curve_meanrev_eval.csv")
    out["tests"] = [{"test": t["test"], "half_life_months": r(t["half-life (months)"]),
                     "r2_oos": r(t["R2 OOS vs no change %"]), "passes": bool(t["passes"])} for _, t in tests.iterrows()]
    out["as_of"] = c.index[-1].strftime("%Y-%m-%d")
    return out


# --- tool 4: central bank tone (description only) --------------------------------------------
def tone_block(as_of: pd.Timestamp) -> dict:
    s = pd.read_csv(REPORTS / "tone_scores.csv", parse_dates=["date"])
    s = s[s["date"] <= as_of]
    ev = pd.read_csv(REPORTS / "tone_eval.csv").set_index("bank")
    out = {}
    for bank in ("ECB", "FOMC"):
        b = s[s["bank"] == bank].sort_values("date")
        last = b.iloc[-1]
        out[bank] = {"date": last["date"].strftime("%Y-%m-%d"), "score": r(last["score"], 2),
                     "hawkish": int(last["hawkish"]), "dovish": int(last["dovish"]),
                     "change": r(last["score change"], 2), "passes": bool(ev.loc[bank, "passes"]),
                     "no_phrase": int(ev.loc[bank, "statements with no phrase"]), "meetings": int(ev.loc[bank, "meetings"]),
                     "history": {"dates": b["date"].dt.strftime("%Y-%m-%d").tolist(), "score": b["score"].round(2).tolist()}}
    return out


# --- tool 5: country spreads ------------------------------------------------------------------
def raw(name: str, as_of: pd.Timestamp) -> pd.Series:
    d = pd.read_csv(DATA_RAW / f"{name}.csv", parse_dates=["date"]).set_index("date")["value"].dropna().sort_index()
    return d[d.index <= as_of]


def spreads_block(as_of: pd.Timestamp) -> dict:
    daily = ((raw("FR_10Y", as_of) - raw("DE_10Y", as_of)) * 100).dropna()
    rows = []
    for c, name in (("FR", "OAT"), ("IT", "BTP"), ("ES", "Bonos")):
        m = ((raw(f"{c}_10Y_M", as_of) - raw("DE_10Y_M", as_of)) * 100).dropna()
        m = m[m.index >= "2004-09-01"]
        rows.append({"country": name, "month": m.index[-1].strftime("%Y-%m"), "bp": r(m.iloc[-1]),
                     "change_1m": r(m.iloc[-1] - m.iloc[-2]), "percentile": int(round(100 * (m <= m.iloc[-1]).mean())),
                     "min": r(m.min()), "max": r(m.max()),
                     "history": {"dates": m.index.strftime("%Y-%m").tolist(), "bp": m.round(1).tolist()}})
    month_start = daily.index[-1].replace(day=1)
    since_month_end = daily.iloc[-1] - daily[daily.index < month_start].iloc[-1]
    cc = pd.read_csv(REPORTS / "spreads_crosscheck.csv").iloc[0]
    return {"monthly": rows, "oat_daily_bp": r(daily.iloc[-1]), "oat_daily_date": daily.index[-1].strftime("%Y-%m-%d"),
            "oat_change_since_month_end": r(since_month_end), "oat_change_1w": r(daily.iloc[-1] - daily.iloc[-6]),
            "crosscheck_bias": r(cc["mean difference (bp)"]), "crosscheck_corr": r(cc["correlation of monthly changes"], 2)}


def main() -> None:
    panel, as_of = load_panel()
    snap = {"as_of": as_of.strftime("%Y-%m-%d"), "hold_out_mode": HOLD_OUT_MODE,
            "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "ranges": ranges_block(panel, as_of), "events": events_block(as_of),
            "analogues": analogues_block(panel, as_of), "hedged": hedged_block(panel),
            "fx": fx_block(panel), "curve": curve_block(panel), "tone": tone_block(as_of),
            "spreads": spreads_block(as_of)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "snapshot.json").write_text(json.dumps(snap, indent=1))
    print(f"Desk snapshot written for {snap['as_of']} ({'hold-out mode' if HOLD_OUT_MODE else 'live'}): "
          f"{len(snap['ranges'])} ranges, {len(snap['events']['upcoming'])} upcoming events")


if __name__ == "__main__":
    main()
