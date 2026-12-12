"""
Desk tool 4: central bank tone (docs/preregistration.md, tool 4 and change log of 8 Dec 2026).

Client question: "Was today's ECB / Fed message more hawkish or dovish than last time, and did
the front end react?"

Lexicon (frozen before reading any statement): Apel and Blix Grimaldi (2012), Sveriges Riksbank
Working Paper 261, appendix, English translation, unchanged. A phrase = hawkish or dovish
adjective placed before one of the nouns, at most one word in between, same sentence.
Score = (hawkish - dovish) / (hawkish + dovish), 0 if no phrase.
Test, meetings 2010-2022: same-day change of the 2Y yield (EUR AAA for the ECB, U.S. 2Y for the
Fed) on the change in score since the previous meeting, controlling for the policy-rate change
decided that day. Pass: coefficient > 0 with t > 1.65 (robust errors). R2 gained reported.

Outputs: reports/desk/tone_scores.csv, reports/desk/tone_eval.csv, reports/desk/tone.png
How to run (project root):  .venv/bin/python -m src.desk.tone
"""

import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import DATA_RAW, PROJECT_ROOT
from src.desk import period
from src.desk.event_risk import robust_ols
from src.sources import fetch_fred

OUT = PROJECT_ROOT / "reports" / "desk"
TEXTS = DATA_RAW / "statements"
LAST_DAY = period.END                              # dev: 31 Dec 2022, course hold-out untouched
FIRST_TEST = period.FIRST_REPORT                   # dev: 2010

# Nouns as word sequences (stems: a word "starts with" the stem). "oil price" is tried first.
NOUNS = [("oil", "price"), ("cyclical", "position"), ("inflation",), ("growth",), ("price",),
         ("wage",), ("development",)]
HAWK = ("high", "strong", "increasing", "increas", "fast")
DOVE = ("low", "weak", "decreasing", "decreas", "slow")


def phrases(text: str) -> tuple[int, int, list]:
    """Count hawkish and dovish adjective + noun phrases; returns the matches for inspection."""
    hawk = dove = 0
    found = []
    for sentence in re.split(r"[.;:!?\n]+", text.lower()):
        words = re.findall(r"[a-z]+", sentence)
        i = 0
        while i < len(words):
            noun = next((n for n in NOUNS if len(words) >= i + len(n)
                         and all(words[i + k].startswith(n[k]) for k in range(len(n)))), None)
            if noun is None:
                i += 1
                continue
            for back in (1, 2):                         # adjective right before, or one word between
                if i - back < 0:
                    break
                w = words[i - back]
                if w.startswith(HAWK):
                    hawk += 1; found.append(("hawk", " ".join(words[i - back:i + len(noun)]))); break
                if w.startswith(DOVE):
                    dove += 1; found.append(("dove", " ".join(words[i - back:i + len(noun)]))); break
            i += len(noun)
    return hawk, dove, found


def scores() -> pd.DataFrame:
    rows = []
    for bank in ("ECB", "FOMC"):
        for path in sorted((TEXTS / bank).glob("*.txt")):
            h, d, found = phrases(path.read_text(encoding="utf-8"))
            rows.append({"bank": bank, "date": pd.Timestamp(path.stem), "hawkish": h, "dovish": d,
                         "score": (h - d) / (h + d) if h + d else 0.0, "examples": "; ".join(
                             f"{k}:{p}" for k, p in found[:6])})
    s = pd.DataFrame(rows).sort_values(["bank", "date"])
    s["score change"] = s.groupby("bank")["score"].diff()
    return s


def raw(name: str) -> pd.Series:
    d = pd.read_csv(DATA_RAW / f"{name}.csv", parse_dates=["date"]).set_index("date")["value"]
    return d.dropna().sort_index()


def change_around(s: pd.Series, t: pd.Timestamp, after_days: int) -> float:
    before = s[s.index < t]
    after = s[s.index <= t + pd.Timedelta(days=after_days)]
    return float(after.iloc[-1] - before.iloc[-1]) if len(before) and len(after) else np.nan


def market_and_decisions(s: pd.DataFrame) -> pd.DataFrame:
    eur2, us2, dfr = raw("EUR_2Y"), raw("US_2Y"), raw("EUR_DFR")
    fed = pd.concat([fetch_fred("DFEDTAR", "2004-01-01").set_index("date")["value"],
                     fetch_fred("DFEDTARU", "2008-12-16").set_index("date")["value"]]).sort_index()
    fed = fed[~fed.index.duplicated(keep="last")]
    out = []
    for _, r in s.iterrows():
        t = r["date"]
        y = eur2 if r["bank"] == "ECB" else us2
        same_day = (y.loc[t] - y[y.index < t].iloc[-1]) * 100 if t in y.index else np.nan
        rate = change_around(dfr, t, 8) if r["bank"] == "ECB" else change_around(fed, t, 3)
        out.append({"2Y change same day (bp)": same_day, "rate decision (bp)": 100 * rate})
    return pd.concat([s.reset_index(drop=True), pd.DataFrame(out)], axis=1)


def r2(y, X):
    X = np.column_stack([np.ones(len(X)), X])
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    return 1 - ((y - X @ b) ** 2).sum() / ((y - y.mean()) ** 2).sum()


def main() -> None:
    s = market_and_decisions(scores())
    s = s[s["date"] <= LAST_DAY]
    s.drop(columns=["examples"]).round(4).to_csv(period.out_file("tone_scores.csv"), index=False)
    rows = []
    for bank in ("ECB", "FOMC"):
        d = s[(s["bank"] == bank) & (s["date"] >= FIRST_TEST)].dropna(
            subset=["score change", "2Y change same day (bp)", "rate decision (bp)"])
        y = d["2Y change same day (bp)"].values
        X = d[["score change", "rate decision (bp)"]].values
        beta, se = robust_ols(y, X)
        gain = 100 * (r2(y, X) - r2(y, X[:, [1]]))
        rows.append({"bank": bank, "meetings": len(d), "phrases per statement (median)":
                     float((d["hawkish"] + d["dovish"]).median()),
                     "statements with no phrase": int(((d["hawkish"] + d["dovish"]) == 0).sum()),
                     "bp per unit of score change": round(beta[1], 2), "t": round(beta[1] / se[1], 2),
                     "bp per bp of rate decision": round(beta[2], 2), "t (decision)": round(beta[2] / se[2], 2),
                     "R2 gained by tone (pp)": round(gain, 1),
                     "passes": bool(beta[1] > 0 and beta[1] / se[1] > 1.65)})
    ev = pd.DataFrame(rows)
    ev.to_csv(period.out_file("tone_eval.csv"), index=False)

    fig, ax = plt.subplots(figsize=(10, 4))
    for bank, col in (("ECB", "#2456d6"), ("FOMC", "#e0691f")):
        b = s[s["bank"] == bank]
        ax.plot(b["date"], b["score"].rolling(3, min_periods=1).mean(), color=col, label=f"{bank} (3-meeting average)")
    ax.axhline(0, color="grey", lw=0.6); ax.set_ylim(-1.05, 1.05); ax.legend(frameon=False)
    ax.set_title("Hawkish (+1) / dovish (-1) tone of policy statements, published lexicon", loc="left")
    fig.tight_layout(); fig.savefig(period.out_file("tone.png"), dpi=130); plt.close(fig)

    pd.set_option("display.width", 200)
    print(ev.to_string(index=False))
    print("\nExamples of matched phrases:")
    for bank, date in (("ECB", "2022-07-21"), ("FOMC", "2022-03-16"), ("ECB", "2020-03-12")):
        r = s[(s["bank"] == bank) & (s["date"] == pd.Timestamp(date))].iloc[0]
        print(f"  {bank} {date}: hawk {r['hawkish']}, dove {r['dovish']}, score {r['score']:+.2f} | {r['examples']}")


if __name__ == "__main__":
    main()
