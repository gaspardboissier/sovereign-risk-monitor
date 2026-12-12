"""
Desk edition website: static HTML pages in _site/, from site_data/desk/snapshot.json (written by
src/desk/publish.py) and the pre-registered verdicts in reports/desk/.

Same machinery and look as the course site (Jinja2 templates, Archivo, Plotly drawn by
site/static/charts.js; EUR cobalt, U.S. orange), with pages organised around the questions the
desk's clients ask:

    index.html          the morning note: three sentences, next events, ranges, where to issue
    risk.html           how far can rates and EURUSD move (1a), event days (1b), analogues (1c)
    reserves.html       hedged yields (2a), EURUSD versus rates (2b)
    curve.html          where to issue: rich/cheap, butterflies, carry and roll-down (3)
    countries.html      OAT, BTP, Bonos against the Bund (5)
    central-banks.html  tone of ECB and Fed statements (4)
    scorecard.html      every tool, its pre-registered test and its verdict
    why.html            why I built this (written with Gaspard, placeholder for now)

How to run (project root):
    .venv/bin/python -m src.desk.publish
    .venv/bin/python -m src.desk.build_site        then open _site/index.html
"""

import json
import math
import shutil
from datetime import datetime, timezone

import pandas as pd
from jinja2 import Environment, FileSystemLoader

from src.build_site import INK, INK2, INK3, RULE, ZONE, ZONE_LIGHT, layout, plain, signed
from src.config import PROJECT_ROOT

SNAPSHOT = PROJECT_ROOT / "site_data" / "desk" / "snapshot.json"
SOURCE = PROJECT_ROOT / "site"
OUT = PROJECT_ROOT / "_site"
NAV = [("index.html", "Morning note"), ("risk.html", "Risk"), ("reserves.html", "Reserves"),
       ("curve.html", "Where to issue"), ("countries.html", "Country spreads"),
       ("central-banks.html", "Central banks"), ("scorecard.html", "What works"), ("why.html", "Why I built this")]
SERIES_LABEL = {"EUR 2Y": "Euro AAA 2Y", "EUR 10Y": "Euro AAA 10Y", "US 2Y": "U.S. 2Y", "US 10Y": "U.S. 10Y",
                "DE 2Y": "Germany 2Y", "DE 10Y": "Germany 10Y", "FR 2Y": "France 2Y", "FR 10Y": "France 10Y",
                "EUR 2s10s": "Euro 2s10s", "US 2s10s": "U.S. 2s10s", "OAT-Bund 10Y": "OAT–Bund 10Y", "EURUSD": "EURUSD",
                "EUR_2Y": "Euro 2Y", "EUR_10Y": "Euro 10Y", "US_2Y": "U.S. 2Y", "US_10Y": "U.S. 10Y"}
PERIODS = {"dev": "2010–2022", "holdout": "2023–2026"}
EVENT_SHORT = {"ECB": "ECB", "FOMC": "Fed", "US_CPI": "U.S. CPI", "US_NFP": "U.S. payrolls"}


def level_text(r: dict) -> str:
    """Current level: yields in %, slopes and spreads in bp, EURUSD as a rate (stored as 100 x log)."""
    if r["series"] == "EURUSD":
        return f"{math.exp(r['level'] / 100):.4f}"
    if r["series"].endswith("Y") and "Bund" not in r["series"]:
        return f"{r['level'] / 100:.2f}%"
    return f"{plain(r['level'], 0)} bp"


def zone_of(series: str) -> str:
    return "US" if series.startswith("US") else "EUR"


def day(d: str) -> str:
    return pd.Timestamp(d).strftime("%a %-d %b")


def long_date(d: str) -> str:
    return pd.Timestamp(d).strftime("%-d %B %Y")


def mat(m: float) -> str:
    return "3M" if m == 0.25 else f"{m:g}Y"


def verdict_badge(kind: str) -> str:
    text = {"pass": "Tested: works", "fail": "Tested: does not forecast", "desc": "Descriptive"}[kind]
    return f'<span class="verdict {kind}">{text}</span>'


# --- small inline SVG ---------------------------------------------------------------------------
def band_svg(row: dict) -> str:
    """80% (dark) and 90% (light) one-month range around the forward-implied centre, in bp or %."""
    zone = zone_of(row["series"])
    span = max(abs(row["low_90"]), abs(row["high_90"])) * 1.15
    w, pad = 300, 8
    x = lambda v: pad + (v + span) / (2 * span) * (w - 2 * pad)
    return (f'<svg class="band-svg" viewBox="0 0 {w} 26" role="img" aria-label="80% range {plain(row["low_80"])} to '
            f'{plain(row["high_80"])}, 90% range {plain(row["low_90"])} to {plain(row["high_90"])}">'
            f'<rect x="{x(row["low_90"]):.1f}" y="5" width="{x(row["high_90"]) - x(row["low_90"]):.1f}" height="16" rx="4" fill="{ZONE_LIGHT[zone]}"/>'
            f'<rect x="{x(row["low_80"]):.1f}" y="5" width="{x(row["high_80"]) - x(row["low_80"]):.1f}" height="16" rx="4" fill="{ZONE[zone]}"/>'
            f'<line x1="{x(0):.1f}" x2="{x(0):.1f}" y1="1" y2="25" stroke="{INK}" stroke-width="1"/>'
            f'<line x1="{x(row["centre"]):.1f}" x2="{x(row["centre"]):.1f}" y1="5" y2="21" stroke="#ffffff" stroke-width="2.5"/></svg>')


# --- charts (Plotly dictionaries) ------------------------------------------------------------------
def line_chart(x: list, series: list, unit: str, zero: bool = True) -> dict:
    data = [{"x": x, "y": y, "name": name, "mode": "lines", "line": {"color": col, "width": w},
             "hovertemplate": "%{y:.1f}" + unit} for name, y, col, w in series]
    return {"data": data, "layout": layout(yaxis={"ticksuffix": unit, "zeroline": zero}, xaxis={"type": "date"})}


def richcheap_chart(rows: list, zone: str) -> dict:
    x = [mat(r["maturity"]) for r in rows]
    z = [r["z"] for r in rows]
    cols = [ZONE[zone] if v <= -1 else (INK3 if v >= 1 else ZONE_LIGHT[zone]) for v in z]
    return {"data": [{"type": "bar", "x": x, "y": z, "marker": {"color": cols},
                      "customdata": [r["bp"] for r in rows],
                      "hovertemplate": "z %{y:.2f}<br>%{customdata:.1f} bp versus the curve<extra></extra>"}],
            "layout": layout(hovermode="closest", showlegend=False, xaxis={"type": "category"},
                             yaxis={"title": {"text": "z-score (rich < 0 < cheap)", "font": {"size": 12}}, "range": [-3, 3]},
                             shapes=[{"type": "line", "xref": "paper", "x0": 0, "x1": 1, "y0": v, "y1": v,
                                      "line": {"color": RULE, "dash": "dot"}} for v in (-1, 1)])}


# --- page contexts ---------------------------------------------------------------------------------
def morning_note(s: dict) -> list:
    """Three sentences written from the snapshot. Each states a number the sales can use and
    what it is (a tested range, an event-day multiplier, a descriptive level)."""
    rg = {r["series"]: r for r in s["ranges"]}
    u2, e2, fx = rg["US 2Y"], rg["EUR 2Y"], rg["EURUSD"]
    first = (f"Over the next month, the U.S. 2Y has an 80% range of {plain(u2['low_80'], 0)} to {signed(u2['high_80'], '', 0)} bp "
             f"around {u2['level'] / 100:.2f}%, the euro 2Y {plain(e2['low_80'], 0)} to {signed(e2['high_80'], '', 0)} bp "
             f"around {e2['level'] / 100:.2f}%, and EURUSD ±{fx['high_80']:.1f}%.")
    sentences = [first]
    up = s["events"]["upcoming"]
    if up:
        e = up[0]
        key = "US_2Y" if e["event"] != "ECB" else "EUR_2Y"
        m = e["moves"][key]
        sentences.append(f"Next scheduled risk: the {e['label']} on {pd.Timestamp(e['date']).strftime('%A %-d %B')}; "
                         f"on such days the {SERIES_LABEL[key]} typically moves {m['bp']:.1f} bp, {m['x']:.2f} times a quiet day.")
    h = s["hedged"]
    p = h["pickup"]["eur_aaa"]
    rank = (f"lower than on {100 - h['pickup_percentile']}% of days since 2004" if h["pickup_percentile"] <= 50
            else f"higher than on {h['pickup_percentile']}% of days since 2004")
    if p < 0:
        sentences.append(f"A U.S. Treasury hedged into euros yields {plain(abs(p), 0)} bp less than a euro AAA 10Y, {rank}; "
                         f"for a dollar-based reserve manager, euro bonds hedged into dollars pick up the same {plain(abs(p), 0)} bp.")
    else:
        sentences.append(f"A U.S. Treasury hedged into euros yields {plain(p, 0)} bp more than a euro AAA 10Y, {rank}.")
    return sentences


def issue_points(s: dict) -> list:
    out = []
    for curve, rows in s["curve"]["rich_cheap"].items():
        rich = sorted([r for r in rows if r["z"] <= -1], key=lambda r: r["z"])[:3]
        name = "U.S. Treasuries" if curve == "US" else "France (OATs)"
        if rich:
            pts = ", ".join(f"{mat(r['maturity'])} ({plain(r['bp'])} bp, z {plain(r['z'], 1)})" for r in rich)
            out.append(f"{name}: rich, so cheapest to issue versus their own recent history: {pts}.")
        else:
            out.append(f"{name}: no maturity stands out from the curve today (all |z| below 1).")
    return out


def build_charts_and_pages(s: dict, env: Environment, common: dict) -> None:
    def render(template: str, title: str, charts: dict, **ctx) -> None:
        page = env.get_template(template).render(page=template, title=title, charts_json=json.dumps(charts), **common, **ctx)
        (OUT / template).write_text(page)

    ranges = [{**r, "label": SERIES_LABEL[r["series"]], "svg": band_svg(r),
               "unit_txt": "%" if r["unit"] == "%" else " bp",
               "level_txt": level_text(r)}
              for r in s["ranges"]]
    events = [{**e, "day": day(e["date"]), "short": EVENT_SHORT[e["event"]]} for e in s["events"]["upcoming"]]

    # home: the morning note
    render("index.html", "Morning note", {}, note=morning_note(s), events=events,
           key_ranges=[r for r in ranges if r["series"] in ("EUR 2Y", "EUR 10Y", "US 2Y", "US 10Y", "OAT-Bund 10Y", "EURUSD")],
           issue=issue_points(s), hedged=s["hedged"], fx=s["fx"], tone=s["tone"])

    # risk
    mult = [{"label": SERIES_LABEL[k], "quiet": v["quiet_bp"], "passes": {p: v[p] for p in PERIODS if p in v},
             **{ev: v["multiplier"][ev] for ev in EVENT_SHORT}} for k, v in s["events"]["series"].items()]
    an = s["analogues"]
    render("risk.html", "Risk", {}, ranges=ranges, events=events, mult=mult, analogues=an,
           badge_pass=verdict_badge("pass"), badge_fail=verdict_badge("fail"))

    # reserves
    h, fx = s["hedged"], s["fx"]
    charts = {"hedged": line_chart(h["history"]["dates"], [
                  ("Hedged UST minus euro AAA 10Y", h["history"]["pickup_eur_aaa"], ZONE["US"], 2.2),
                  ("Hedged UST minus Bund 10Y", h["history"]["pickup_bund"], ZONE_LIGHT["US"], 1.4)], " bp"),
              "fx": line_chart(fx["history"]["dates"], [
                  ("EURUSD", fx["history"]["eurusd"], INK, 2.2),
                  ("Where rates put it (2-year rolling fit)", fx["history"]["implied"], ZONE["EUR"], 1.8)], "", zero=False)}
    charts["fx"]["layout"]["yaxis"]["tickformat"] = ".2f"
    charts["fx"]["layout"]["yaxis"]["ticksuffix"] = ""
    render("reserves.html", "Reserves", charts, hedged=h, fx=fx,
           fx_range=next(r for r in ranges if r["series"] == "EURUSD"))

    # where to issue
    c = s["curve"]
    charts = {f"rc_{k}": richcheap_chart(v, "US" if k == "US" else "EUR") for k, v in c["rich_cheap"].items()}
    carry = {k: [{**r, "label": mat(r["maturity"]), "total": round(r["carry"] + r["roll"], 1)} for r in v]
             for k, v in c["carry_roll"].items()}
    render("curve.html", "Where to issue", charts, curve=c, carry=carry, issue=issue_points(s))

    # countries
    sp = s["spreads"]
    cols = {"OAT": ZONE["EUR"], "BTP": "#1a9850", "Bonos": "#c0392b"}
    charts = {"spreads": line_chart([d + "-01" for d in sp["monthly"][0]["history"]["dates"]],
                                    [(f"{m['country']} – Bund", m["history"]["bp"], cols[m["country"]], 2) for m in sp["monthly"]], " bp")}
    oat_range = next(r for r in ranges if r["series"] == "OAT-Bund 10Y")
    render("countries.html", "Country spreads", charts, sp=sp, oat_range=oat_range)

    # central banks
    t = s["tone"]
    charts = {"tone": {"data": [{"x": t[b]["history"]["dates"], "y": t[b]["history"]["score"], "name": n, "mode": "lines+markers",
                                 "line": {"color": ZONE[z], "width": 1.4, "shape": "hv"}, "marker": {"size": 4},
                                 "hovertemplate": "%{y:.2f}"} for b, n, z in (("ECB", "ECB", "EUR"), ("FOMC", "Fed", "US"))],
                       "layout": layout(yaxis={"range": [-1.1, 1.1], "title": {"text": "dovish  ←  score  →  hawkish", "font": {"size": 12}}},
                                        xaxis={"type": "date"})}}
    render("central-banks.html", "Central banks", charts, tone=t)

    render("scorecard.html", "What works", {}, scorecard=scorecard(s))
    render("why.html", "Why I built this", {})


def scorecard(s: dict) -> list:
    """One row per tool: verdict and key number on 2010-2022 and on the 2023-2026 hold-out."""
    P = [p for p in PERIODS if p in s["ranges"][0]]
    rg, ev, fx = s["ranges"], s["events"]["series"], s["fx"]["tests"]
    tests, tone, an = s["curve"]["tests"], s["tone"], s["analogues"]["passes"]
    def per(fn):
        return {p: fn(p) for p in P}
    rc = lambda p, c: next(t for t in tests[p] if t["test"] == f"{c} rich/cheap")
    return [
        {"tool": "One-month ranges (rates, slopes, OAT–Bund, EURUSD)", "page": "risk.html", "kind": "pass",
         "res": per(lambda p: (True, f"{sum(r[p]['passes'] for r in rg)} of {len(rg)} series hold 80% coverage in calm and stressed weeks (fixed width: "
                                     f"{'0' if p == 'dev' else '1'} of {len(rg)}).")),
         "limit": "2010-2022: too narrow on euro short rates in stressed weeks (about 70%). 2023-2026: too wide on euro and French 10Y."},
        {"tool": "Event-day risk (ECB, Fed, U.S. CPI, payrolls)", "page": "risk.html", "kind": "pass",
         "res": per(lambda p: (True, f"Scheduled events improve the daily risk forecast on {sum(v[p] for v in ev.values())} of {len(ev)} series.")),
         "limit": "Since 2023 the gain is concentrated on U.S. rates; on the euro curve it is no longer significant."},
        {"tool": "Historical analogues", "page": "risk.html", "kind": "fail",
         "res": per(lambda p: (False, f"{an[p]} of 7 variables beat the plain historical distribution.")),
         "limit": "Shown as narrative context only."},
        {"tool": "FX-hedged yields", "page": "reserves.html", "kind": "desc", "res": None,
         "limit": "Hedge cost approximated by the 3-month government rate gap, without cross-currency basis."},
        {"tool": "EURUSD versus rates", "page": "reserves.html", "kind": "fail",
         "res": per(lambda p: (False, f"The gap to the rates-implied level does not close within a month (out-of-sample R² {plain(fx[p]['r2_oos'])}%).")),
         "limit": "Description of where EURUSD stands, not a fair value."},
        {"tool": "Rich and cheap maturities", "page": "curve.html", "kind": "pass",
         "res": per(lambda p: (rc(p, "US")["passes"] and rc(p, "France")["passes"],
                               f"Gaps close: half-life {plain(rc(p, 'US')['half_life_months'])} months (U.S.), out-of-sample R² "
                               f"{signed(rc(p, 'US')['r2_oos'], '%')} U.S., {signed(rc(p, 'France')['r2_oos'], '%')} France.")),
         "limit": "Weaker since 2023, above all in France. Euro butterflies pass on 2023-2026 but with a half-life above a year: too slow for a one-month view. Part of the reversion is measurement noise."},
        {"tool": "Central bank tone", "page": "central-banks.html", "kind": "fail",
         "res": per(lambda p: (False, f"Tone does not explain the same-day 2Y move (ECB t {plain(tone['ECB']['tests'][p]['t'], 2)}); "
                                      f"{tone['FOMC']['tests'][p]['no_phrase']} of {tone['FOMC']['tests'][p]['meetings']} Fed statements contain no lexicon phrase.")),
         "limit": "Lexicon built for long Swedish minutes; rate decisions are anticipated, and market surprises (OIS) are not available for free."},
        {"tool": "Country spreads against the Bund", "page": "countries.html", "kind": "desc", "res": None,
         "limit": f"Daily OAT–Bund mixes two curve methods (level off by about {abs(s['spreads']['crosscheck_bias']):.0f} bp); the ECB monthly level is shown."},
    ]


def main() -> None:
    s = json.loads(SNAPSHOT.read_text())
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(SOURCE / "static", OUT / "static")
    env = Environment(loader=FileSystemLoader(SOURCE / "desk"), autoescape=True)
    env.globals.update(periods_label=PERIODS, plain=plain, signed=signed, mat=mat, badge=verdict_badge, long_date=long_date, day=day)
    common = {"nav": NAV, "as_of": s["as_of"], "as_of_long": long_date(s["as_of"]), "hold_out_mode": s["hold_out_mode"],
              "built_at": s["built_at"], "year": datetime.now(timezone.utc).year,
              "version": datetime.now(timezone.utc).strftime("%Y%m%d%H%M"),
              "periods": [p for p in PERIODS if p in s["ranges"][0]]}
    build_charts_and_pages(s, env, common)
    (OUT / ".nojekyll").write_text("")
    print(f"Desk website built in _site/ ({len(list(OUT.glob('*.html')))} pages, data up to {s['as_of']})")


if __name__ == "__main__":
    main()
