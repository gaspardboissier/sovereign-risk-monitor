"""
The single final evaluation of the desk tools on 2023-2026 (docs/preregistration.md, change log
of 12 Dec 2026). Run ONCE, after the course final test, by Gaspard on his Mac:

    .venv/bin/python -m src.desk.holdout

What it does, in order:
    1. refuses to run if any reports/desk/*_holdout.* file exists (the evaluation is not re-run);
    2. checks the data: the panel reaches the freeze date, the statement texts are there;
    3. dry run of the eight scripts on 2019-2022 (same code path, no 2023-2026 data), so that a
       crash cannot happen in the middle of the real run; outputs in reports/desk/dryrun/;
    4. the real run, each script with DESK_PERIOD=holdout, data cut at DATA_FREEZE;
       outputs reports/desk/*_holdout.csv and the full console output in
       reports/desk/holdout_log.txt.
The verdicts use the pass marks written before 8 Dec 2026, unchanged.
"""

import os
import subprocess
import sys

import pandas as pd

from src.config import DATA_PROCESSED, DATA_RAW, PROJECT_ROOT
from src.desk.period import DATA_FREEZE

REPORTS = PROJECT_ROOT / "reports" / "desk"
# Order of docs/preregistration.md. hedged and spreads are descriptive (no test), run for the site.
SCRIPTS = ["ranges", "event_risk", "analogues", "hedged", "fx_rates", "curve", "tone", "spreads"]


def run(script: str, period: str) -> str:
    env = {**os.environ, "DESK_PERIOD": period}
    res = subprocess.run([sys.executable, "-m", f"src.desk.{script}"], cwd=PROJECT_ROOT, env=env,
                         capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stdout, res.stderr, sep="\n")
        sys.exit(f"STOP: src.desk.{script} failed in {period} mode (see above). Nothing else was run.")
    return res.stdout


def main() -> None:
    done = sorted(REPORTS.glob("*_holdout.*"))
    if done:
        sys.exit(f"STOP: the hold-out evaluation has already been run ({done[0].name} exists). "
                 "It is run once only.")

    panel_end = pd.read_csv(DATA_PROCESSED / "panel_daily.csv", index_col=0, parse_dates=True).index[-1]
    if panel_end < DATA_FREEZE:
        sys.exit(f"STOP: the panel ends on {panel_end.date()}, before the freeze date {DATA_FREEZE.date()}.")
    for bank in ("ECB", "FOMC"):
        texts = sorted((DATA_RAW / "statements" / bank).glob("2026-*.txt"))
        if not texts:
            sys.exit(f"STOP: no 2026 {bank} statement in data/raw/statements/{bank}/ (run src.desk.statements).")
    print(f"Data checked: panel to {panel_end.date()}, cut at {DATA_FREEZE.date()} for the evaluation.\n")

    print("Dry run on 2019-2022 (no 2023-2026 data) ...")
    for s in SCRIPTS:
        run(s, "dryrun")
        print(f"  {s}: ok")

    print("\nHold-out evaluation 2023-2026, single run\n")
    log = [f"Desk hold-out evaluation, run {pd.Timestamp.now():%Y-%m-%d %H:%M}, data frozen at {DATA_FREEZE.date()}\n"]
    for s in SCRIPTS:
        out = run(s, "holdout")
        block = f"\n{'=' * 100}\nsrc.desk.{s}\n{'=' * 100}\n{out}"
        print(block)
        log.append(block)
    (REPORTS / "holdout_log.txt").write_text("".join(log))
    print("\nDone. Results: reports/desk/*_holdout.csv; full output: reports/desk/holdout_log.txt")


if __name__ == "__main__":
    main()
