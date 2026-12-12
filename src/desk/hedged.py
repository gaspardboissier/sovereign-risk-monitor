"""
Desk tool 2a: FX-hedged government yields (docs/preregistration.md, tool 2a). Descriptive.

Client questions: "Does a U.S. Treasury hedged into euros pay more than a Bund or an OAT?"
(euro-based reserve manager) and the mirror question for a dollar-based investor.

3-month rolling hedge, covered interest parity, government 3-month rates as an approximation
of the hedge cost (no cross-currency basis: not available for free; the site says so):
    U.S. 10Y hedged into EUR   = U.S. 10Y - (U.S. 3M - EUR 3M)
    EUR 10Y hedged into USD    = EUR 10Y + (U.S. 3M - EUR 3M)
EUR 10Y = ECB AAA curve, Bund (Bundesbank) and OAT (Banque de France TEC), side by side.
Shown up to 30 Dec 2022 until the course final test.

Outputs: reports/desk/hedged_daily.csv, reports/desk/hedged_summary.csv, reports/desk/hedged.png
How to run (project root):  .venv/bin/python -m src.desk.hedged
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.desk import period
from src.config import DATA_PROCESSED, PROJECT_ROOT

OUT = PROJECT_ROOT / "reports" / "desk"
LAST_DAY = period.END                  # dev: 2022 only
EUR_10Y = {"EUR AAA": "EUR_10Y", "Bund": "DE_10Y", "OAT": "FR_10Y"}


def build(panel: pd.DataFrame) -> pd.DataFrame:
    hedge_cost = (panel["US_3M"] - panel["EUR_3M"]) * 100             # bp per year, EUR investor pays it
    d = pd.DataFrame({"hedge cost (US 3M - EUR 3M)": hedge_cost,
                      "UST 10Y": panel["US_10Y"] * 100})
    d["UST 10Y hedged into EUR"] = d["UST 10Y"] - hedge_cost
    for label, col in EUR_10Y.items():
        d[label + " 10Y"] = panel[col] * 100
        d[f"pick-up: hedged UST vs {label}"] = d["UST 10Y hedged into EUR"] - d[label + " 10Y"]
        d[f"pick-up: hedged {label} vs UST (USD investor)"] = (d[label + " 10Y"] + hedge_cost) - d["UST 10Y"]
    return d[d.index <= LAST_DAY].dropna(subset=["UST 10Y hedged into EUR", "EUR AAA 10Y"])


def summary(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    last = d.index[-1]
    for col in [c for c in d.columns if c.startswith("pick-up")] + ["hedge cost (US 3M - EUR 3M)"]:
        s = d[col].dropna()
        rows.append({"series (bp)": col, "as of": last.date(), "value": round(s.iloc[-1], 1),
                     "1w change": round(s.iloc[-1] - s.iloc[-6], 1),
                     "1m change": round(s.iloc[-1] - s.iloc[-21], 1),
                     "percentile since start": round(100 * (s <= s.iloc[-1]).mean(), 0),
                     "share of days > 0 (%)": round(100 * (s > 0).mean(), 0),
                     "since": s.index[0].date()})
    return pd.DataFrame(rows)


def plot(d: pd.DataFrame) -> None:
    fig, ax = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    ax[0].plot(d.index, d["UST 10Y hedged into EUR"] / 100, label="UST 10Y hedged into EUR", color="#e0691f")
    ax[0].plot(d.index, d["EUR AAA 10Y"] / 100, label="EUR AAA 10Y", color="#2456d6")
    ax[0].plot(d.index, d["Bund 10Y"] / 100, label="Bund 10Y", color="#2456d6", alpha=0.45, lw=0.8)
    ax[0].set_ylabel("%"); ax[0].legend(frameon=False); ax[0].set_title("Yields for a euro-based investor", loc="left")
    ax[1].plot(d.index, d["pick-up: hedged UST vs Bund"], color="#333333", lw=0.9)
    ax[1].axhline(0, color="grey", lw=0.6)
    ax[1].set_ylabel("bp"); ax[1].set_title("Pick-up of a hedged UST over the Bund", loc="left")
    fig.text(0.99, 0.01, "Hedge cost approximated by U.S. 3M minus EUR AAA 3M government rates (no cross-currency basis).",
             ha="right", fontsize=7, color="grey")
    fig.tight_layout(); fig.savefig(period.out_file("hedged.png"), dpi=130); plt.close(fig)


def main() -> None:
    panel = pd.read_csv(DATA_PROCESSED / "panel_daily.csv", index_col=0, parse_dates=True)
    d = build(panel)
    d.round(2).to_csv(period.out_file("hedged_daily.csv"))
    s = summary(d)
    s.to_csv(period.out_file("hedged_summary.csv"), index=False)
    plot(d)
    pd.set_option("display.width", 170)
    print(s.to_string(index=False))
    yearly = d.groupby(d.index.year)[["hedge cost (US 3M - EUR 3M)", "pick-up: hedged UST vs Bund"]].mean().round(0)
    print("\nYearly averages (bp):\n" + yearly.T.to_string())


if __name__ == "__main__":
    main()
