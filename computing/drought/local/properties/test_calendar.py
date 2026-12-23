"""Properties of weeks.py: the calendar the whole drought layer is laid out on.

A season is a run of standard meteorological weeks (IMD: 52 a year, week 1 = 1-7 January), looked at through 4-week
windows, and the MODIS vegetation and moisture inputs come as 8-day composites that do not line up with weeks. Everything
downstream (which windows a season has, which composites feed a window, with what weight) rests on these few functions, so
their arithmetic is checked here against `reference.py`, which builds the same calendar by walking through the days.
"""
import datetime as dt

import pytest
from hypothesis import given, strategies as st

from computing.drought.local import weeks as wk
from computing.drought.local.properties import reference as ref

YEARS = st.integers(min_value=1950, max_value=2100)
DAYS = st.dates(min_value=dt.date(1950, 1, 1), max_value=dt.date(2100, 12, 31))
WEEK_NUMBERS = st.integers(min_value=1, max_value=52)


# ----------------------------------------------------------------------------------------------------
# Weeks
# ----------------------------------------------------------------------------------------------------

@given(year=YEARS)
def test_the_weeks_are_the_ones_the_reference_walks_out(year):
    expected = ref.week_table(year)
    assert [(wk.week_start(year, w), wk.week_end(year, w)) for w in range(1, 53)] == expected


@given(year=YEARS)
def test_the_52_weeks_tile_the_year_with_no_gap_and_no_overlap(year):
    assert wk.week_start(year, 1) == dt.date(year, 1, 1)
    assert wk.week_end(year, 52) == dt.date(year, 12, 31)
    for w in range(1, 52):
        assert wk.week_start(year, w + 1) == wk.week_end(year, w) + dt.timedelta(days=1)


@given(year=YEARS)
def test_every_week_has_seven_days_except_week_9_in_a_leap_year_and_week_52(year):
    lengths = {w: (wk.week_end(year, w) - wk.week_start(year, w)).days + 1 for w in range(1, 53)}
    odd = {w: n for w, n in lengths.items() if n != 7}
    assert odd == ({9: 8, 52: 8} if ref.is_leap(year) else {52: 8})


@given(year_a=YEARS, year_b=YEARS, week=st.integers(min_value=10, max_value=52))
def test_from_week_10_on_a_week_has_the_same_dates_every_year(year_a, year_b, week):
    """Week 9 absorbs the leap day, so weeks 10-52 start on the same calendar date in every year (week 52 also ends on
    31 December). The season's weeks 19-43 therefore cover the same dates every year."""
    a, b = wk.week_start(year_a, week), wk.week_start(year_b, week)
    assert (a.month, a.day) == (b.month, b.day)


@given(day=DAYS)
def test_week_of_a_day_is_the_week_that_contains_it(day):
    week = wk.week_of(day)
    assert wk.week_start(day.year, week) <= day <= wk.week_end(day.year, week)
    assert week == ref.week_of(day)


@given(day=DAYS)
def test_the_week_number_never_goes_backwards_and_never_skips_a_week(day):
    today, tomorrow = wk.week_of(day), wk.week_of(day + dt.timedelta(days=1))
    if (day + dt.timedelta(days=1)).year == day.year:
        assert tomorrow - today in (0, 1)
    else:
        assert (today, tomorrow) == (52, 1)


@given(year=YEARS, week=st.one_of(st.integers(max_value=0), st.integers(min_value=53)))
def test_a_week_outside_1_to_52_is_refused(year, week):
    with pytest.raises(ValueError):
        wk.week_start(year, week)
    with pytest.raises(ValueError):
        wk.week_end(year, week)


# ----------------------------------------------------------------------------------------------------
# Windows
# ----------------------------------------------------------------------------------------------------

@given(year=YEARS, start=st.integers(min_value=1, max_value=49))
def test_a_window_runs_from_the_start_of_its_first_week_to_the_end_of_its_fourth(year, start):
    first, last = wk.window_dates(year, start)
    assert first == wk.week_start(year, start)
    assert last == wk.week_end(year, start + 3)
    assert (last - first).days + 1 in (28, 29)            # 29 only when week 9 (leap day) is inside


@given(year=YEARS, start=st.integers(min_value=19, max_value=40))
def test_every_window_of_a_season_is_exactly_28_days(year, start):
    first, last = wk.window_dates(year, start)
    assert (last - first).days + 1 == 28


@given(onset=st.integers(min_value=-5, max_value=60))
def test_a_season_has_the_windows_from_the_onset_week_to_the_last_that_fits(onset):
    starts = list(wk.season_window_starts(onset))
    assert starts == [w for w in range(19, 41) if w >= onset]
    assert all(w + 3 <= 43 for w in starts)            # each window ends by week 43
    assert starts == sorted(set(starts))


def test_an_onset_after_week_40_leaves_no_window():
    assert list(wk.season_window_starts(41)) == []
    assert len(list(wk.season_window_starts(19))) == 22


@given(season=st.integers(min_value=2000, max_value=2100))
def test_the_vci_history_runs_from_2000_to_the_season_and_never_later(season):
    years = list(wk.vci_history_years(season))
    assert years[0] == 2000 and years[-1] == season
    assert years == sorted(years) and len(years) == season - 1999


# ----------------------------------------------------------------------------------------------------
# MODIS 8-day composites
# ----------------------------------------------------------------------------------------------------

@given(year=YEARS)
def test_the_46_composites_of_a_year_tile_it(year):
    starts = wk.composite_starts(year)
    ends = [wk.composite_end(s) for s in starts]
    assert len(starts) == 46 and starts[0] == dt.date(year, 1, 1)
    assert [(s, e) for s, e in zip(starts, ends)] == ref.composites(year)
    assert all(b == a + dt.timedelta(days=1) for a, b in zip(ends, starts[1:]))
    assert ends[-1] == dt.date(year, 12, 31)
    lengths = [(e - s).days + 1 for s, e in zip(starts, ends)]
    assert lengths[:-1] == [8] * 45
    assert lengths[-1] == (6 if ref.is_leap(year) else 5)    # the last composite stops at 31 December


@given(first=st.dates(min_value=dt.date(1999, 1, 1), max_value=dt.date(2100, 12, 31)),
       length=st.integers(min_value=1, max_value=120), shift=st.integers(min_value=-30, max_value=30),
       length2=st.integers(min_value=1, max_value=120))
def test_days_inside_counts_the_overlap_of_two_date_ranges(first, length, shift, length2):
    a0, a1 = first, first + dt.timedelta(days=length - 1)
    b0 = first + dt.timedelta(days=shift)
    b1 = b0 + dt.timedelta(days=length2 - 1)
    expected = len({a0 + dt.timedelta(days=i) for i in range(length)} & {b0 + dt.timedelta(days=i) for i in range(length2)})
    assert wk.days_inside(a0, a1, b0, b1) == expected
    assert wk.days_inside(b0, b1, a0, a1) == expected


@given(year=YEARS, week=st.integers(min_value=10, max_value=49))
def test_the_composite_weights_of_a_window_account_for_every_day_of_it_once(year, week):
    """A composite counts for a window by the share of its days inside the window. Adding up weight x composite length over
    the composites must give back exactly the window's days: no day dropped and none counted twice."""
    first, last = wk.window_dates(year, week)
    weights = wk.mai_weights(first, last)
    length = {s: (wk.composite_end(s) - s).days + 1 for s in weights}
    assert sum(weights[s] * length[s] for s in weights) == pytest.approx((last - first).days + 1)
    assert all(0 < w <= 1 for w in weights.values())
    assert weights.keys() == ref.composite_share_in_window(first, last).keys()
    for s, w in ref.composite_share_in_window(first, last).items():
        assert weights[s] == pytest.approx(w)


@given(start=st.dates(min_value=dt.date(1999, 6, 1), max_value=dt.date(2100, 6, 1)), days=st.integers(min_value=1, max_value=60))
def test_the_weights_also_hold_for_a_range_that_crosses_new_year(start, days):
    last = start + dt.timedelta(days=days - 1)
    weights = wk.mai_weights(start, last)
    expected = ref.composite_share_in_window(start, last)
    assert weights.keys() == expected.keys()
    assert all(weights[s] == pytest.approx(expected[s]) for s in expected)


@given(year=YEARS, week=st.integers(min_value=10, max_value=49))
def test_a_composite_counts_for_vci_when_at_least_4_of_its_8_days_are_in_the_window(year, week):
    first, last = wk.window_dates(year, week)
    chosen = set(wk.vci_composites(first, last))
    expected = {c0 for c0, c1 in ref.composites(year)
                if len({c0 + dt.timedelta(days=i) for i in range((c1 - c0).days + 1)}
                       & {first + dt.timedelta(days=i) for i in range((last - first).days + 1)}) >= 4}
    assert chosen == expected
    assert 3 <= len(chosen) <= 4                                # 28 days hold three or four composites with 4+ days


@given(year=YEARS)
def test_the_season_composites_are_those_that_touch_weeks_19_to_43(year):
    first, last = wk.week_start(year, 19), wk.week_end(year, 43)
    expected = [s for s, e in ref.composites(year) if s <= last and e >= first]
    assert wk.season_composites(year) == expected
