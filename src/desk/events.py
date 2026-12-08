"""
Desk tool 1b, step 1: calendar of scheduled market events since 2004 (docs/preregistration.md).

    ECB    monetary policy meetings with a press conference (ECB website, one page per year);
           an emergency decision without a press conference is not a scheduled meeting.
    FOMC   scheduled FOMC meetings, decision on the last day (Federal Reserve website:
           historical pages up to 2020, meeting calendar from 2021); conference calls and
           meetings marked "unscheduled" are excluded (they are not in a forward calendar).
    US_CPI, US_NFP   first-publication dates of the CPI and of the employment report, taken
           from the ALFRED vintages already downloaded by the pipeline (data/raw), so that the
           annual seasonal-factor release is not counted as a CPI release.

Output: data/events/calendar.csv  (date, event) - public information, published with the site.
How to run (project root):  .venv/bin/python -m src.desk.events
"""

import re
import time

import pandas as pd
import requests

from src.config import DATA_RAW, PROJECT_ROOT, START_DATE

OUT = PROJECT_ROOT / "data" / "events" / "calendar.csv"
HEADERS = {"User-Agent": "sovereign-risk-monitor (academic project)"}
FED = "https://www.federalreserve.gov/monetarypolicy"
ECB = "https://www.ecb.europa.eu/press/press_conference/monetary-policy-statement/{y}/html/index_include.en.html"
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july",
                                      "august", "september", "october", "november", "december"], 1)}


def get(url: str) -> str:
    for attempt in range(3):
        r = requests.get(url, headers=HEADERS, timeout=30)
        if r.status_code == 200:
            return r.text
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"HTTP {r.status_code} for {url}")


# The yearly page also lists press conferences that are not about monetary policy (e.g. the
# 2014 banking "comprehensive assessment", balance-of-payments releases): keep only the titles
# of monetary policy press conferences.
ECB_KEEP = re.compile(r"Introductory statement (with (the )?Q&A|to the press conference)|Monetary policy statement"
                      r"|Press Briefing .{0,120}following the meeting", re.I)
ECB_DROP = re.compile(r"comprehensive assessment|winning design", re.I)
DATE_RE = (r"(\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|"
           r"November|December) \d{4})")


def ecb_meetings(years) -> list:
    dates = set()
    for y in years:
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", get(ECB.format(y=y)))).replace("&nbsp;", " ")
        parts = re.split(DATE_RE, text)          # [.., date, entry text, date, entry text, ..]
        for date, entry in zip(parts[1::2], parts[2::2]):
            title = entry[:250]
            if ECB_KEEP.search(title) and not ECB_DROP.search(title):
                dates.add(pd.Timestamp(date))
        time.sleep(0.5)
    return sorted(dates)


def _month(name: str) -> int:
    return next(i for k, i in MONTHS.items() if k.startswith(name.strip().lower()[:3]))


def fomc_historical(years) -> list:
    """Pages fomchistorical<year>.htm: lines such as 'January 29-30 Meeting - 2008',
    'January 31-February 1 Meeting - 2006', 'March 15 Meeting (unscheduled) - 2020'."""
    pat = re.compile(r">\s*([A-Za-z/]+)\s+(\d{1,2})(?:\s*-\s*(?:([A-Za-z]+)\s+)?(\d{1,2}))?\s+Meeting([^<]*)-\s*(\d{4})\s*<")
    dates = []
    for y in years:
        for m1, d1, m2, d2, extra, yy in pat.findall(get(f"{FED}/fomchistorical{y}.htm")):
            if "unscheduled" in extra.lower() or int(yy) != y:
                continue
            month = _month(m2 or (m1.split("/")[-1] if d2 else m1.split("/")[0]))   # 'Jan/Feb 31-1' 
            dates.append(pd.Timestamp(y, month, int(d2 or d1)))
        time.sleep(0.5)
    return sorted(set(dates))


def fomc_calendar(first_year: int) -> list:
    """Current calendar page (recent and coming years). Month cells can read 'Jan/Feb' with a
    date '31-1': the decision day then belongs to the second month."""
    h = get(f"{FED}/fomccalendars.htm")
    dates = []
    for y in sorted(set(int(x) for x in re.findall(r"(\d{4}) FOMC Meetings", h))):
        if y < first_year:
            continue
        i = h.find(f"{y} FOMC Meetings")
        j = h.find("FOMC Meetings", i + 20)
        blk = h[i:j if j > 0 else None]
        months = re.findall(r"fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>", blk)
        days = re.findall(r"fomc-meeting__date[^>]*>([^<]+)<", blk)
        for m, d in zip(months, days):
            if any(w in (d + m).lower() for w in ("unscheduled", "notation")):   # e.g. '22 (notation vote)' 
                continue
            last_day = int(re.findall(r"\d+", d)[-1])
            month = _month(m.split("/")[-1])
            dates.append(pd.Timestamp(y, month, last_day))
    return sorted(set(dates))


def release_dates(name: str) -> list:
    d = pd.read_csv(DATA_RAW / f"{name}.csv", parse_dates=["date", "available"])
    return sorted(set(d.loc[d["real_time"].astype(bool), "available"]))


def main() -> None:
    start = pd.Timestamp(START_DATE)
    this_year = pd.Timestamp.today().year
    events = {
        "ECB": ecb_meetings(range(start.year, this_year + 1)),
        "FOMC": fomc_historical(range(start.year, 2021)) + fomc_calendar(2021),
        "US_CPI": release_dates("US_CPI_YOY"),
        "US_NFP": release_dates("US_PAYROLLS_CHG"),
    }
    cal = pd.concat([pd.DataFrame({"date": v, "event": k}) for k, v in events.items()])
    cal = cal[cal["date"] >= start].sort_values(["date", "event"]).reset_index(drop=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    cal.to_csv(OUT, index=False, date_format="%Y-%m-%d")
    counts = cal.assign(year=cal["date"].dt.year).pivot_table(index="year", columns="event",
                                                              aggfunc="size", fill_value=0)
    print(counts.to_string())
    print(f"\n{len(cal)} events -> {OUT.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
