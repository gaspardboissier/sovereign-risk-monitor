"""
Desk tool 5: country spreads versus the Bund (docs/preregistration.md, tool 5). Descriptive.

Client question: "Where do OAT, BTP and Bonos trade against the Bund, and how much can that move?"
    France - Germany, daily: TEC 10Y (Banque de France) minus 10Y Svensson yield (Bundesbank).
        Two different constructions: the level is approximate, changes are more reliable.
        Cross-check against the ECB monthly averages (same method for both countries).
    Italy, Spain - Germany: ECB monthly averages only ("monthly, for context").
The 1-month OAT-Bund range is tool 1a (passed). Shown up to Dec 2022 until the course final test.

Outputs: reports/desk/spreads_summary.csv, reports/desk/spreads_crosscheck.csv, reports/desk/spreads.png
How to run (project root):  .venv/bin/python -m src.desk.spreads
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.desk import period
from src.config import DATA_RAW, PROJECT_ROOT

OUT = PROJECT_ROOT / "reports" / "desk"
LAST_DAY = period.END                  # dev: 2022 only


def raw(name: str) -> pd.Series:
    d = pd.read_csv(DATA_RAW / f"{name}.csv", parse_dates=["date"]).set_index("date")["value"]
    return d.dropna().sort_index()


def describe(s: pd.Series, label: str, freq: str) -> dict:
    s = s[s.index <= LAST_DAY].dropna()
    step_w, step_m = (5, 21) if freq == "daily" else (None, 1)
    return {"spread": label, "frequency": freq, "as of": s.index[-1].date(), "bp": round(s.iloc[-1], 1),
            "1w change": round(s.iloc[-1] - s.iloc[-1 - step_w], 1) if step_w else None,
            "1m change": round(s.iloc[-1] - s.iloc[-1 - step_m], 1),
            "percentile since start": round(100 * (s <= s.iloc[-1]).mean()),
            "min": round(s.min(), 1), "max": round(s.max(), 1), "since": s.index[0].date()}


def main() -> None:
    daily = ((raw("FR_10Y") - raw("DE_10Y")) * 100).dropna()
    monthly = {c: ((raw(f"{c}_10Y_M") - raw("DE_10Y_M")) * 100).dropna() for c in ("FR", "IT", "ES")}
    monthly = {c: s[s.index >= "2004-09-01"] for c, s in monthly.items()}

    rows = [describe(daily, "OAT - Bund 10Y (TEC vs Svensson)", "daily")]
    rows += [describe(monthly[c], f"{name} - Bund 10Y (ECB)", "monthly")
             for c, name in (("FR", "OAT"), ("IT", "BTP"), ("ES", "Bonos"))]
    summary = pd.DataFrame(rows)

    # Cross-check: monthly average of the daily OAT-Bund spread vs the ECB monthly spread.
    d_m = daily[daily.index <= LAST_DAY].resample("MS").mean()
    both = pd.concat({"daily-based": d_m, "ECB": monthly["FR"]}, axis=1).dropna()
    both = both[both.index <= LAST_DAY]
    diff = both["daily-based"] - both["ECB"]
    cc = pd.DataFrame([{"months": len(both), "mean difference (bp)": round(diff.mean(), 1),
                        "mean |difference| (bp)": round(diff.abs().mean(), 1),
                        "max |difference| (bp)": round(diff.abs().max(), 1),
                        "correlation of levels": round(both.corr().iloc[0, 1], 3),
                        "correlation of monthly changes": round(both.diff().corr().iloc[0, 1], 3)}])
    by_year = diff.groupby(diff.index.year).mean().round(1)

    summary.to_csv(period.out_file("spreads_summary.csv"), index=False)
    cc.to_csv(period.out_file("spreads_crosscheck.csv"), index=False)

    fig, ax = plt.subplots(figsize=(10, 4.5))
    dd = daily[daily.index <= LAST_DAY]
    ax.plot(dd.index, dd, color="#2456d6", lw=0.7, label="OAT - Bund, daily (TEC vs Svensson)")
    for c, col, name in (("FR", "#2456d6", "OAT"), ("IT", "#1a9850", "BTP"), ("ES", "#d73027", "Bonos")):
        m = monthly[c][monthly[c].index <= LAST_DAY]
        ax.plot(m.index, m, color=col, lw=1.6 if c != "FR" else 1.0, ls="-" if c != "FR" else "--",
                label=f"{name} - Bund, monthly (ECB)")
    ax.set_ylabel("bp"); ax.legend(frameon=False, fontsize=8)
    ax.set_title("10-year spreads versus Germany", loc="left")
    fig.tight_layout(); fig.savefig(period.out_file("spreads.png"), dpi=130); plt.close(fig)

    pd.set_option("display.width", 180)
    print(summary.to_string(index=False))
    print("\nCross-check of the daily OAT-Bund spread against the ECB monthly spread (same method):\n")
    print(cc.to_string(index=False))
    print("\nMean difference by year (bp): " + ", ".join(f"{y}: {v:+.0f}" for y, v in by_year.items()))


if __name__ == "__main__":
    main()
