"""Safeguards of the desk edition: hold-out switch, forward calendar, live ranges."""

import pandas as pd
import pytest

from src.desk import period, publish


def test_dev_period_is_the_evaluated_sample():
    """Default mode = the 2010-2022 evaluation: the switch must not move it."""
    assert period.PERIOD == "dev"
    assert period.END == pd.Timestamp("2022-12-31")
    assert list(period.WALK_FORWARD_YEARS) == list(range(2010, 2023))
    assert list(period.COVERAGE_YEARS) == list(range(2011, 2023))


def test_forward_calendar_is_clean():
    ev = publish.all_events()
    assert not ev.duplicated(["date", "event"]).any()
    # strategy-only FOMC meeting of Oct 2027: no policy decision, not a scheduled event
    assert not ((ev["event"] == "FOMC") & (ev["date"] == pd.Timestamp("2027-10-27"))).any()
    days = ev[ev["date"] >= "2026-12-01"]
    assert (days.loc[days["event"] == "ECB", "date"].dt.day_name() == "Thursday").all()
    assert (days.loc[days["event"] == "US_NFP", "date"].dt.day_name() == "Friday").all()


@pytest.mark.skipif(not (publish.DATA_PROCESSED / "panel_daily.csv").exists(), reason="panel not built yet (CI runs this test again after build_data)")
def test_live_ranges_are_ordered():
    panel, as_of = publish.load_panel()
    assert panel.index.max() <= as_of
    for name, (level, centre, _) in list(publish.series_table(panel).items())[:3]:
        r = publish.live_range(level, centre, as_of)
        assert r["low_90"] <= r["low_80"] <= r["centre"] <= r["high_80"] <= r["high_90"]
