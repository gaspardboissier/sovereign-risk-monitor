"""
Desk tool 1a (with 2c and the OAT-Bund range of tool 5): calibrated one-month ranges.
Rules fixed beforehand in docs/preregistration.md (tool 1a and change log of 8 Dec 2026).

Client question: "How far can this rate / this spread / EURUSD move over the next month?"
For each series, on Fridays:
    centre = change priced by the forwards over 1 month (yields, slopes); 0 for EURUSD
             (forward premium puzzle: the FX forward is not a better centre than no change)
    scale  = HAR forecast of daily volatility (log realised vol over 5, 20, 60 days,
             re-estimated every 1 January on past Fridays only, purged) x sqrt(20)
    range  = centre +/- q x scale, q = 80% (90%) quantile of |actual - centre| / scale over
             PAST out-of-sample weeks only (split conformal prediction)
Benchmark: constant-width range from the same past weeks (quantile of |actual - centre|).
Coverage measured on 2011-2022 (2010 only feeds the first quantiles). Nothing after the
2 Dec 2022 row is used: the course hold-out (2023-2026) stays untouched.

Output: reports/desk/ranges_eval.csv
How to run (project root):  .venv/bin/python -m src.desk.ranges
"""

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from src.config import DATA_PROCESSED
from src.desk import period
from src.expectations import implied_leg
from src.features import HORIZON, slopes
from src.models import PURGE, split
from src.risk import HAR, volatility_columns
from src.variants import MATURITIES, implied_slope_change

LEVELS = (0.8, 0.9)
DECISION_LEVEL = 0.8          # pass/fail is judged at the level shown on the site
TOLERANCE = 5.0               # coverage must be within +/- 5 points of the target level
LAST_ROW = period.END - PURGE  # dev: 2 Dec 2022, the last Friday whose 1-month outcome ends in 2022
H = 1 / 12                    # one month, in years, for the forwards

# Curves used for the forwards: {maturity in years: panel column}. Germany and France have no
# free daily 3-month point: the ECB AAA 3M is used (pre-registration, change log, point iv).
CURVES = {
    "EUR": MATURITIES["EUR"],
    "US": MATURITIES["US"],
    "DE": {0.25: "EUR_3M", **{m: f"DE_{m}Y" for m in (1, 2, 3, 5, 7, 10, 15, 20, 30)}},
    "FR": {0.25: "EUR_3M", **{m: f"FR_{m}Y" for m in (2, 3, 5, 7, 10, 15, 20, 30)}},
}


def series_table(panel: pd.DataFrame) -> dict:
    """name -> (level, centre, unit). Yields and spreads in bp, EURUSD in % (100 x log)."""
    out = {}
    for zone, curve_cols in CURVES.items():
        curve = pd.DataFrame({m: panel[c] for m, c in curve_cols.items()})
        for T in (2, 10):
            level = panel[curve_cols[T]] * 100
            out[f"{zone} {T}Y"] = (level, implied_leg(curve, T, H), "bp")
    s = slopes(panel)                                    # course definition of 2s10s, in bp
    for zone in ("EUR", "US"):
        out[f"{zone} 2s10s"] = (s[zone], implied_slope_change(panel, zone, H), "bp")
    oat_bund = (panel["FR_10Y"] - panel["DE_10Y"]) * 100
    out["OAT-Bund 10Y"] = (oat_bund, pd.Series(0.0, index=panel.index), "bp")
    eurusd = 100 * np.log(panel["EURUSD"])
    out["EURUSD"] = (eurusd, pd.Series(0.0, index=panel.index), "%")
    return out


def weekly(level: pd.Series, centre: pd.Series) -> pd.DataFrame:
    """Friday rows: HAR inputs, realised-vol target, realised 1-month change and centre."""
    level = level.dropna()
    d = volatility_columns(level)
    d["actual"] = level.shift(-HORIZON) - level          # change over the next 20 business days
    d["centre"] = centre.reindex(d.index)
    d = d[d.index.day_of_week == 4]
    d = d.dropna(subset=HAR + ["centre"])
    return d[d.index <= LAST_ROW]                        # hold-out untouched


def har_out_of_sample(d: pd.DataFrame) -> pd.Series:
    """HAR volatility forecast (daily, same unit as the series), one refit per test year."""
    preds = []
    for year in period.WALK_FORWARD_YEARS:
        train, test = split(d, year)
        train = train.dropna(subset=["target_log_rv"])
        if test.empty or len(train) < 100:
            continue
        model = LinearRegression().fit(train[HAR], train["target_log_rv"])
        preds.append(pd.Series(model.predict(test[HAR]), index=test.index))
    return np.exp(pd.concat(preds))


def evaluate(name: str, d: pd.DataFrame, unit: str) -> list:
    d = d.assign(vol=har_out_of_sample(d)).dropna(subset=["vol", "actual"])
    d["scale"] = d["vol"] * np.sqrt(HORIZON)
    d["err"] = d["actual"] - d["centre"]
    d["norm_err"] = d["err"] / d["scale"]
    rows = []
    for level in LEVELS:
        parts = []
        for year in period.COVERAGE_YEARS:
            start = pd.Timestamp(f"{year}-01-01")
            past = d[d.index < start - PURGE]             # outcomes known before the year starts
            test = d[d.index.year == year].copy()
            if test.empty:
                continue
            q_adapt = np.quantile(past["norm_err"].abs(), level)
            q_const = np.quantile(past["err"].abs(), level)
            test["in_adaptive"] = test["err"].abs() <= q_adapt * test["scale"]
            test["in_constant"] = test["err"].abs() <= q_const
            test["width_adaptive"] = 2 * q_adapt * test["scale"]
            test["width_constant"] = 2 * q_const
            test["volatile"] = test["vol"] > past["vol"].quantile(2 / 3)   # past-only threshold
            parts.append(test)
        t = pd.concat(parts)
        for regime, g in (("all", t), ("calm", t[~t["volatile"]]), ("volatile", t[t["volatile"]])):
            rows.append({"series": name, "unit": unit, "level": int(level * 100), "weeks": regime,
                         "n": len(g),
                         "coverage_adaptive": round(100 * g["in_adaptive"].mean(), 1),
                         "coverage_constant": round(100 * g["in_constant"].mean(), 1),
                         "width_adaptive": round(g["width_adaptive"].mean(), 1),
                         "width_constant": round(g["width_constant"].mean(), 1)})
    return rows


def verdict(table: pd.DataFrame) -> pd.DataFrame:
    """Pre-registered rule: within +/- 5 points of 80% on all weeks AND on volatile weeks."""
    t = table[table["level"] == int(DECISION_LEVEL * 100)]
    target = DECISION_LEVEL * 100
    out = []
    for name, g in t.groupby("series", sort=False):
        g = g.set_index("weeks")
        ok = lambda col: all(abs(g.loc[w, col] - target) <= TOLERANCE for w in ("all", "volatile"))
        out.append({"series": name, "adaptive_passes": ok("coverage_adaptive"),
                    "constant_passes": ok("coverage_constant")})
    return pd.DataFrame(out)


def main() -> None:
    panel = period.cut(pd.read_csv(DATA_PROCESSED / "panel_daily.csv", index_col=0, parse_dates=True))
    rows = []
    for name, (level, centre, unit) in series_table(panel).items():
        rows += evaluate(name, weekly(level, centre), unit)
    table = pd.DataFrame(rows)
    table.to_csv(period.out_file("ranges_eval.csv"), index=False)
    v = verdict(table)
    v.to_csv(period.out_file("ranges_verdict.csv"), index=False)

    pd.set_option("display.width", 160)
    print(f"Coverage (%) and average width, out of sample {period.COVERAGE_YEARS[0]}-{period.COVERAGE_YEARS[-1]}, Fridays\n")
    print(table.to_string(index=False))
    print("\nPre-registered decision at 80% (within +/- 5 points on all AND volatile weeks):\n")
    print(v.to_string(index=False))
    n_a, n_c = int(v["adaptive_passes"].sum()), int(v["constant_passes"].sum())
    print(f"\nAdaptive passes on {n_a}/{len(v)} series, constant width on {n_c}/{len(v)} -> "
          f"tool 1a {'PASSES' if n_a >= n_c and n_a > 0 else 'FAILS'} the pre-registered rule.")


if __name__ == "__main__":
    main()
