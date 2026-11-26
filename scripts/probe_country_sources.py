"""
Probe the free sources of DAILY 10-year government bond yields by country.

Why this script exists
----------------------
The desk edition needs country spreads (OAT, BTP, Bonos vs Bund). The ECB only
publishes country 10Y yields as MONTHLY averages (IRS dataset, convergence
criterion). Daily candidates are the Bundesbank (German curve, free API) and
the Banque de France "Webstat" API (free key). Both are blocked from Claude's
environment, so this script is run from your own Mac terminal.

What it prints (and what it deliberately does NOT print)
--------------------------------------------------------
For each series: does it answer, first date, last date, number of daily
observations, and ONE control value on the last business day of 2022 (to
check the series against known levels). It never prints a 2023-2026 value:
the course hold-out stays untouched until the final test (5-7 Dec 2026).

Run from the project root:
    .venv/bin/python scripts/probe_country_sources.py
The Banque de France part needs BDF_API_KEY in .env (never printed).
"""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
BDF_KEY = os.getenv("BDF_API_KEY", "").strip()

CONTROL_DATE = "2022-12-30"      # last business day before the hold-out
START = "2004-09-01"             # same start as the course sample
TIMEOUT = (10, 60)
REPORT = ROOT / "reports" / "source_probe.md"
lines: list[str] = []            # report rows, written at the end


def log(text: str = "") -> None:
    print(text)
    lines.append(text)


def summarise(name: str, df: pd.DataFrame | None, note: str = "") -> None:
    """One report line per series: coverage + control value, nothing after 2022."""
    if df is None or df.empty:
        log(f"| {name} | NO | - | - | - | - | {note} |")
        return
    df = df.dropna().sort_index()
    ctrl = df.loc[:CONTROL_DATE]
    ctrl_txt = f"{ctrl.index[-1]:%Y-%m-%d}: {ctrl.iloc[-1]:.3f}" if len(ctrl) else "-"
    freq = "daily" if len(df) > 2 * 12 * (df.index[-1].year - df.index[0].year + 1) else "monthly?"
    log(f"| {name} | YES | {df.index[0]:%Y-%m-%d} | {df.index[-1]:%Y-%m-%d} | "
        f"{len(df)} ({freq}) | {ctrl_txt} | {note} |")


def read_sdmx_csv(text: str) -> pd.Series:
    """Parse an SDMX-CSV answer (comma or semicolon) into a date-indexed series."""
    df = pd.read_csv(io.StringIO(text), sep=None, engine="python")
    cols = {c.upper(): c for c in df.columns}
    t, v = cols.get("TIME_PERIOD"), cols.get("OBS_VALUE")
    if t is None or v is None:
        raise ValueError(f"unexpected columns: {list(df.columns)[:8]}")
    s = pd.to_numeric(df[v], errors="coerce")
    s.index = pd.to_datetime(df[t], errors="coerce")
    return s[s.index.notna()]


# --- 1. Bundesbank: German government curve, daily (Svensson yields) --------
BBK = "https://api.statistiken.bundesbank.de/rest/data/BBSIS/"
BBK_KEY = "D.I.ZST.ZI.EUR.S1311.B.A604.{mat}.R.A.A._Z._Z.A"
BBK_CSV = {"Accept": "application/vnd.sdmx.data+csv;version=1.0.0"}


def probe_bundesbank() -> None:
    log("\n## Bundesbank (German Federal securities, daily)\n")
    log("| Series | Answers | First | Last | Obs | Control value (end 2022) | Note |")
    log("|---|---|---|---|---|---|---|")
    for mat in ["R02XX", "R05XX", "R10XX", "R30XX"]:
        key = BBK_KEY.format(mat=mat)
        try:
            r = requests.get(BBK + key, params={"startPeriod": START}, headers=BBK_CSV, timeout=TIMEOUT)
            if r.status_code != 200:
                summarise(f"DE {mat[1:3]}Y", None, f"HTTP {r.status_code}")
                continue
            summarise(f"DE {mat[1:3]}Y", read_sdmx_csv(r.text), key)
        except Exception as exc:  # network refused, parse error...
            summarise(f"DE {mat[1:3]}Y", None, f"{type(exc).__name__}: {str(exc)[:80]}")
    # If the guessed key failed, list the keys that exist for this curve.
    try:
        wild = BBK_KEY.format(mat="")
        r = requests.get(BBK + wild, params={"lastNObservations": 1, "detail": "serieskeysonly"},
                         headers=BBK_CSV, timeout=TIMEOUT)
        log(f"\nWildcard check ({wild}): HTTP {r.status_code}")
        if r.ok:
            keys = sorted({k for k in pd.read_csv(io.StringIO(r.text), sep=None, engine='python')
                           .iloc[:, :12].astype(str).agg('.'.join, axis=1)})[:12]
            log("First keys found: " + ", ".join(keys))
    except Exception as exc:
        log(f"Wildcard check failed: {type(exc).__name__}")


# --- 2. Banque de France Webstat (new API, free key) ------------------------
BDF = "https://webstat.banque-france.fr/api/explore/v2.1/catalog/datasets"


def bdf_get(path: str, params: dict) -> requests.Response:
    return requests.get(f"{BDF}{path}", params=params, timeout=TIMEOUT,
                        headers={"Authorization": f"Apikey {BDF_KEY}"})


def probe_bdf() -> None:
    log("\n## Banque de France Webstat (base FM)\n")
    if not BDF_KEY:
        log("BDF_API_KEY missing in .env -> create a free account on webstat.banque-france.fr, "
            "generate a key, paste it in .env, run again.")
        return
    try:
        r = bdf_get("", {"limit": 50})
    except Exception as exc:
        log(f"Webstat unreachable: {type(exc).__name__}: {str(exc)[:80]}")
        return
    log(f"Catalogue: HTTP {r.status_code}")
    if not r.ok:
        log(r.text[:300])
        return
    ids = [d.get("dataset_id") for d in r.json().get("results", [])]
    log("Datasets: " + ", ".join(map(str, ids)))

    # Full-text search of daily FM series about 10-year yields, by country.
    log("\nDaily FM series matching '10 ans' / '10Y':\n")
    found: list[str] = []
    for words in ['"10 ans"', '"10Y"', '"TEC10"']:
        try:
            r = bdf_get("/series/records", {"where": f'{words} AND series_key LIKE "FM.D.*"', "limit": 50})
            if not r.ok:
                r = bdf_get("/series/records", {"where": words, "limit": 50})
            for rec in r.json().get("results", []):
                key = rec.get("series_key") or rec.get("key") or ""
                title = rec.get("title_en") or rec.get("title_fr") or rec.get("title") or ""
                if key.startswith("FM.D") and key not in found:
                    found.append(key)
                    log(f"- `{key}` {title[:90]}")
        except Exception as exc:
            log(f"search {words} failed: {type(exc).__name__}: {str(exc)[:80]}")
    if not found:
        log("(none found: the 'series' dataset may use other field names; first record follows)")
        try:
            log(str(bdf_get("/series/records", {"limit": 1}).json())[:600])
        except Exception:
            pass

    # Coverage of the candidates (France first, then IT / ES / DE if present).
    log("\n| Series | Answers | First | Last | Obs | Control value (end 2022) | Note |")
    log("|---|---|---|---|---|---|---|")
    for key in found[:15]:
        try:
            r = bdf_get("/observations/exports/csv",
                        {"where": f'series_key="{key}" AND time_period_start>="{START}"',
                         "select": "time_period_start,obs_value", "delimiter": ","})
            df = pd.read_csv(io.StringIO(r.text))
            s = pd.to_numeric(df.iloc[:, 1], errors="coerce")
            s.index = pd.to_datetime(df.iloc[:, 0], errors="coerce")
            summarise(key, s, "")
        except Exception as exc:
            summarise(key, None, f"{type(exc).__name__}: {str(exc)[:60]}")


# --- 3. ECB monthly country yields: the fallback (already known to work) ----
def probe_ecb_monthly() -> None:
    log("\n## ECB IRS (monthly averages, fallback)\n")
    log("| Series | Answers | First | Last | Obs | Control value (end 2022) | Note |")
    log("|---|---|---|---|---|---|---|")
    for c in ["DE", "FR", "IT", "ES"]:
        key = f"M.{c}.L.L40.CI.0000.EUR.N.Z"
        try:
            r = requests.get(f"https://data-api.ecb.europa.eu/service/data/IRS/{key}",
                             params={"startPeriod": "2004-09", "format": "csvdata"}, timeout=TIMEOUT)
            summarise(f"{c} 10Y monthly", read_sdmx_csv(r.text) if r.ok else None, key)
        except Exception as exc:
            summarise(f"{c} 10Y monthly", None, type(exc).__name__)


if __name__ == "__main__":
    log("# Probe of daily country 10Y yield sources")
    log(f"Python {sys.version.split()[0]} · values shown only up to {CONTROL_DATE}")
    probe_bundesbank()
    probe_bdf()
    probe_ecb_monthly()
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nReport written to {REPORT.relative_to(ROOT)}")
