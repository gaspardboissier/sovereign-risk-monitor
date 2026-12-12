"""
Which sample the desk evaluation scripts use (docs/preregistration.md, section 0 and change log
of 12 Dec 2026). One switch, read from the environment variable DESK_PERIOD:

    dev       (default) test years 2010-2022, as run on 8 Dec 2026. Outputs: reports/desk/<name>.csv
    holdout   the single final evaluation on 2023-2026, run once after the course final test.
              Same code, same rules, same annual walk-forward: the expanding window simply goes on
              through 2023-2026 (models refitted every 1 January on all earlier data, purged), and
              the statistics are computed on the hold-out years only.
              Data frozen at DATA_FREEZE: nothing after that date is read.
              Outputs: reports/desk/<name>_holdout.csv (src/desk/holdout.py refuses to run twice).
    dryrun    checks the hold-out code path without touching 2023-2026: same mechanics as holdout,
              but the "hold-out" is 2019-2022 and the data stop at 31 Dec 2022.
              Outputs: reports/desk/dryrun/ (not committed).

Only the dates below differ between the modes; every model, window and pass mark is unchanged.
"""

import os

import pandas as pd

from src.config import PROJECT_ROOT

PERIOD = os.environ.get("DESK_PERIOD", "dev")
DATA_FREEZE = pd.Timestamp("2026-12-04")       # last observation of the panel when the rule was written

_SETTINGS = {
    #            last data day                   first reported year, last reported year
    "dev":     (pd.Timestamp("2022-12-31"), 2010, 2022),
    "holdout": (DATA_FREEZE, 2023, 2026),
    "dryrun":  (pd.Timestamp("2022-12-31"), 2019, 2022),
}
if PERIOD not in _SETTINGS:
    raise ValueError(f"DESK_PERIOD must be one of {list(_SETTINGS)}, not {PERIOD!r}")

END, FIRST_REPORT_YEAR, LAST_REPORT_YEAR = _SETTINGS[PERIOD]
FIRST_REPORT = pd.Timestamp(f"{FIRST_REPORT_YEAR}-01-01")
WALK_FORWARD_YEARS = range(2010, END.year + 1)                   # annual refits, always from 2010
REPORT_YEARS = range(FIRST_REPORT_YEAR, LAST_REPORT_YEAR + 1)
# Tool 1a measures coverage from 2011 in dev (2010 only feeds the first conformal quantiles).
COVERAGE_YEARS = range(2011, 2023) if PERIOD == "dev" else REPORT_YEARS
LABEL = f"{FIRST_REPORT_YEAR}-{LAST_REPORT_YEAR}"

_DIR = PROJECT_ROOT / "reports" / "desk"
OUT = _DIR / "dryrun" if PERIOD == "dryrun" else _DIR


def out_file(name: str):
    """reports/desk/<name>, with _holdout before the extension in hold-out mode."""
    OUT.mkdir(parents=True, exist_ok=True)
    if PERIOD != "holdout":
        return OUT / name
    stem, _, ext = name.rpartition(".")
    return OUT / f"{stem}_holdout.{ext}"


def cut(df):
    """Drop every row after END (panel, series or table indexed by date)."""
    return df[df.index <= END]
