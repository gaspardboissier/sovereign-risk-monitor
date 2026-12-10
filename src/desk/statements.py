"""
Desk tool 4, step 1: download the texts of ECB and FOMC monetary policy statements since 2004.

    ECB   introductory statement / monetary policy statement of each press conference listed in
          data/events/calendar.csv (Q&A cut off: the rule scores the statement only)
    FOMC  post-meeting statement (boarddocs pages in 2004-2005, press-release pages from 2006)
Texts are saved in data/raw/statements/<ECB|FOMC>/<date>.txt (not published).

How to run (project root):  .venv/bin/python -m src.desk.statements
"""

import html
import re
import time

import pandas as pd
import requests

from src.config import DATA_RAW, PROJECT_ROOT

OUT = DATA_RAW / "statements"
CALENDAR = PROJECT_ROOT / "data" / "events" / "calendar.csv"
HEADERS = {"User-Agent": "sovereign-risk-monitor (academic project)"}
ECB_SITE = "https://www.ecb.europa.eu"
ECB_YEAR = ECB_SITE + "/press/press_conference/monetary-policy-statement/{y}/html/index_include.en.html"
FED = "https://www.federalreserve.gov"
QA_CUT = re.compile(r"(at your disposal for questions|we are now ready to take your questions|"
                    r"\n\s*Question:)", re.I)
# The Federal Reserve files the statement of the 27-28 June 2007 meeting under a 18 June address.
FOMC_URL_EXCEPTIONS = {"2007-06-28": "monetary20070618a"}
QA_LINK = re.compile(r"Jump to the transcript of the questions and answers", re.I)


def get(url: str) -> str | None:
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
        except requests.RequestException:
            time.sleep(2 * (attempt + 1)); continue
        if r.status_code == 200:
            r.encoding = r.encoding or "utf-8"
            return r.text
        if r.status_code == 404:
            return None
        time.sleep(2 * (attempt + 1))
    return None


def to_text(fragment: str) -> str:
    fragment = re.sub(r"(?is)<(script|style|nav|header|footer)[^>]*>.*?</\1>", " ", fragment)
    fragment = re.sub(r"(?i)<br\s*/?>|</p>|</h\d>|</li>|</div>", "\n", fragment)
    text = html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    text = re.sub(r"[ \t\xa0]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n", text).strip()


def ecb_links(year: int) -> dict:
    page = get(ECB_YEAR.format(y=year)) or ""
    links = {}
    for href in re.findall(r'href="([^"]*is(\d{6})[^"]*\.en\.html)"', page):
        url, code = href
        date = pd.Timestamp(f"20{code[:2]}-{code[2:4]}-{code[4:]}")
        links.setdefault(date, url if url.startswith("http") else ECB_SITE + url)
    return links


def ecb_text(url: str) -> str | None:
    page = get(url)
    if page is None:
        return None
    m = re.search(r"(?is)<main[^>]*>(.*)</main>", page)
    body = m.group(1) if m else page
    qa = re.search(r'<[^>]+id="qa"', body)               # the Q&A section starts here
    if qa:
        body = body[: qa.start()]
    text = QA_LINK.sub(" ", to_text(body))
    cut = QA_CUT.search(text)
    text = text[: cut.start()] if cut else text
    late = re.search(r"Before we take your questions[^\n]*\n", text)   # 12 March 2020: Q&A follows
    return text[: late.end()] if late else text


def fomc_text(date: pd.Timestamp) -> str | None:
    if date.year <= 2005:
        page = get(f"{FED}/boarddocs/press/monetary/{date.year}/{date:%Y%m%d}/default.htm")
        if page is None:
            return None
        m = re.search(r"(?is)<body[^>]*>(.*)</body>", page)
    else:
        name = FOMC_URL_EXCEPTIONS.get(f"{date:%Y-%m-%d}", f"monetary{date:%Y%m%d}a")
        page = get(f"{FED}/newsevents/pressreleases/{name}.htm")
        if page is None:
            return None
        m = re.search(r'(?is)<div[^>]+id="article"[^>]*>(.*?)<div[^>]+class="[^"]*lastUpdate', page) or \
            re.search(r'(?is)<div[^>]+id="article"[^>]*>(.*)', page)
    text = to_text(m.group(1) if m else page)
    for stop in ("Implementation Note", "For media inquiries", "Last Update"):
        i = text.find(stop)
        if i > 0:
            text = text[:i]
    return text


def main(refresh: tuple = ()) -> None:
    cal = pd.read_csv(CALENDAR, parse_dates=["date"])
    cal = cal[cal["date"] <= pd.Timestamp.today()]
    report = []
    for bank in ("ECB", "FOMC"):
        (OUT / bank).mkdir(parents=True, exist_ok=True)
        dates = cal.loc[cal["event"] == bank, "date"]
        links = {}
        if bank == "ECB":
            for y in sorted(dates.dt.year.unique()):
                links.update(ecb_links(y)); time.sleep(0.3)
        for d in dates:
            path = OUT / bank / f"{d:%Y-%m-%d}.txt"
            if bank not in refresh and path.exists() and path.stat().st_size > 500:
                report.append((bank, d, "cached", path.stat().st_size)); continue
            text = ecb_text(links[d]) if bank == "ECB" and d in links else (
                fomc_text(d) if bank == "FOMC" else None)
            if text:
                path.write_text(text, encoding="utf-8")
            report.append((bank, d, "ok" if text else "MISSING", len(text or "")))
            time.sleep(0.1)
    r = pd.DataFrame(report, columns=["bank", "date", "status", "chars"])
    print(r.groupby(["bank", "status"]).size().to_string())
    print(r.groupby("bank")["chars"].describe()[["min", "50%", "max"]].round(0).to_string())
    missing = r[r["status"] == "MISSING"]
    if len(missing):
        print("\nMissing:", ", ".join(f"{b} {d:%Y-%m-%d}" for b, d in zip(missing["bank"], missing["date"])))


if __name__ == "__main__":
    import sys
    main(refresh=tuple(a for a in sys.argv[1:] if a in ("ECB", "FOMC")))   # e.g. "... statements ECB"
