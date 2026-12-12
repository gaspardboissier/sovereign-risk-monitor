"""
Desk edition: the snapshot the website reads -> site_data/desk/snapshot.json

The evaluation scripts in src/desk/ answer "does this tool work?" (2010-2022, rules fixed
beforehand). This script answers "what does each tool say today?", using exactly the same
definitions, and writes one small JSON file for src/desk/build_site.py.

Live since 12 Dec 2026 (after the course final test and the single desk hold-out run): "today"
is the last day of the panel. With HOLD_OUT_MODE = True, "today" is 30 Dec 2022 and the panel is
cut at that date before anything is computed (the development version of the site).

Every block carries the verdicts of its pre-registered test on both periods, 2010-2022 and the
2023-2026 hold-out, so the site can say plainly which numbers are tested forecasts and which are
context.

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

HOLD_OUT_MODE = False
DEV_AS_OF = pd.Timestamp("2022-12-30")
OUT = PROJECT_ROOT / "site_data" / "desk"
REPORTS = PROJECT_ROOT / "reports" / "desk"
CALENDAR = PROJECT_ROOT / "data" / "events" / "calendar.csv"            # past events, built by src/desk/events.py
SCHEDULED = PROJECT_ROOT / "data" / "events" / "scheduled.csv"          # forward calendars, copied by hand
LEVELS = (0.8, 0.9)
EVENT_NAMES = {"ECB": "ECB monetary policy meeting", "FOMC": "FOMC decision",
               "US_CPI": "U.S. CPI release", "US_NFP": "U.S. employment report"}
# Meetings announced without a policy decision (calendar.csv, built from the Fed's meeting page,
# lists them like any other): left out of the forward calendar.
NO_DECISION = {("FOMC", "2027-10-27")}
EVENT_HORIZON_DAYS = 35          # calendar days of upcoming events shown on the site


def load_panel() -> tuple[pd.DataFrame, pd.Timestamp]:
    panel = pd.read_csv(DATA_PROCESSED / "panel_daily.csv", index_col=0, parse_dates=True)
    as_of = DEV_AS_OF if HOLD_OUT_MODE else panel.index[-1]
    return panel[panel.index <= as_of], as_of            # cut first: nothing after as_of exists below


def verdicts(name: str) -> dict:
    """{period: table} for a result file of reports/desk: "dev" = 2010-2022, "holdout" = 2023-2026
    (the latter only once it exists and the site is live)."""
    out = {"dev": pd.read_csv(REPORTS / f"{name}.csv")}
    h = REPORTS / f"{name}_holdout.csv"
    if h.exists() and not HOLD_OUT_MODE:
        out["holdout"] = pd.read_csv(h)
    return out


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
    as_of = level.index[level.index <= as_of][-1]                 # last day this series is quoted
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
    verdict = {k: v.set_index("series") for k, v in verdicts("ranges_verdict").items()}
    ev = {k: v[v["level"] == 80].set_index(["series", "weeks"]) for k, v in verdicts("ranges_eval").items()}
    rows = []
    for name, (level, centre, unit) in series_table(panel).items():
        row = {"series": name, "unit": unit, **live_range(level, centre, as_of)}
        for p in verdict:
            row[p] = {"passes": bool(verdict[p].loc[name, "adaptive_passes"]),
                      "coverage_all": r(ev[p].loc[(name, "all"), "coverage_adaptive"]),
                      "coverage_stress": r(ev[p].loc[(name, "volatile"), "coverage_adaptive"]),
                      "coverage_stress_fixed": r(ev[p].loc[(name, "volatile"), "coverage_constant"])}
        rows.append(row)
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
    ev = pd.concat([cal, sched]).drop_duplicates(["date", "event"])
    ev = ev[~ev.apply(lambda e: (e["event"], e["date"].strftime("%Y-%m-%d")) in NO_DECISION, axis=1)]
    return ev.sort_values("date").reset_index(drop=True)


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
    verdict = {k: v.set_index("series")["passes"] for k, v in verdicts("event_risk_eval").items()}
    typical = {}
    for name in event_risk.SERIES:
        d = event_risk.design(name, cal, last_day=as_of)    # every scheduled event up to as_of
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
                         **{p: bool(v[name]) for p, v in verdict.items()}}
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
            "passes": {p: int(v["passes"].sum()) for p, v in verdicts("analogues_eval").items()}}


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
    ev = {p: v.iloc[0] for p, v in verdicts("fx_rates_eval").items()}
    weekly = g[g.index.day_of_week == 4]
    return {"eurusd": r(last["EURUSD"], 4), "implied": r(last["rates-implied EURUSD"], 4),
            "gap_pct": r(last["gap %"]), "gap_z": r(last["gap z"], 2),
            "tests": {p: {"r2_oos": r(e["R2 OOS vs no change %"]), "passes": bool(e["passes"]),
                          "slope": r(e["slope (% per % of gap)"], 3), "hit": r(e["direction hit %"])} for p, e in ev.items()},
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
    out["tests"] = {p: [{"test": t["test"], "half_life_months": r(t["half-life (months)"]),
                         "r2_oos": r(t["R2 OOS vs no change %"]), "passes": bool(t["passes"])} for _, t in v.iterrows()]
                    for p, v in verdicts("curve_meanrev_eval").items()}
    out["as_of"] = c.index[-1].strftime("%Y-%m-%d")
    return out


# --- tool 4: central bank tone (description only) --------------------------------------------
def tone_block(as_of: pd.Timestamp) -> dict:
    hist = REPORTS / ("tone_scores_holdout.csv" if not HOLD_OUT_MODE else "tone_scores.csv")
    s = pd.read_csv(hist, parse_dates=["date"])                 # scores need the statement texts (not in CI)
    s = s[s["date"] <= as_of]
    ev = {p: v.set_index("bank") for p, v in verdicts("tone_eval").items()}
    out = {}
    for bank in ("ECB", "FOMC"):
        b = s[s["bank"] == bank].sort_values("date")
        last = b.iloc[-1]
        out[bank] = {"date": last["date"].strftime("%Y-%m-%d"), "score": r(last["score"], 2),
                     "hawkish": int(last["hawkish"]), "dovish": int(last["dovish"]),
                     "change": r(last["score change"], 2),
                     "tests": {p: {"passes": bool(e.loc[bank, "passes"]), "no_phrase": int(e.loc[bank, "statements with no phrase"]),
                                   "meetings": int(e.loc[bank, "meetings"]), "t": r(e.loc[bank, "t"], 2)} for p, e in ev.items()},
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
    cc = list(verdicts("spreads_crosscheck").values())[-1].iloc[0]      # longest sample available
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
