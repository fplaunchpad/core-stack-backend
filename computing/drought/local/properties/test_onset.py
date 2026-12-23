"""Properties of onset.py: when the monsoon is taken to start in each cell (rule v1.2, rainfall only).

The onset week decides where a cell's season begins, so which windows count and how many dry-spell weeks are added up.
The rule has four steps (the Kerala date, a latitude limit, a climatology floor, and a two-day area-rain test), and each
step is a small array function. They are checked against the loops in `reference.py`, then for the structure the rule
promises: more rain at the Kerala stations never moves the Kerala date later, the latitude limit grows with latitude, and
the area rain is a real average of the rain of the India cells around a cell.
"""
import datetime as dt
import math

import numpy as np
import pytest
from hypothesis import assume, given, strategies as st
from hypothesis.extra.numpy import arrays

from computing.drought.local import onset
from computing.drought.local.properties import reference as ref
from computing.drought.local.weeks import week_end, week_start

NAN = float("nan")
YEARS = st.integers(min_value=1981, max_value=2030)
STATION_RAIN = st.sampled_from([0.0, 5.0, 14.99, 15.0, 15.01, 40.0, NAN])


# ----------------------------------------------------------------------------------------------------
# Which days are read
# ----------------------------------------------------------------------------------------------------

@given(year=YEARS)
def test_the_onset_days_run_from_the_first_day_of_week_19_to_31_august_with_no_gap(year):
    days = onset.onset_days(year)
    assert days[0] == week_start(year, 19) and days[-1] == dt.date(year, 8, 31)
    assert all(b - a == dt.timedelta(days=1) for a, b in zip(days, days[1:]))


# ----------------------------------------------------------------------------------------------------
# Step 1: the Kerala date
# ----------------------------------------------------------------------------------------------------

@st.composite
def kerala_rain(draw):
    year = draw(YEARS)
    days = onset.onset_days(year)
    rain = draw(arrays(np.float64, (len(days), 12), elements=STATION_RAIN))
    return year, days, rain


def outcome(days, rain):
    try:
        return onset.kerala_date(rain, days)
    except ValueError:
        return None


@given(case=kerala_rain())
def test_the_kerala_date_matches_the_reference_or_both_find_none(case):
    _, days, rain = case
    try:
        expected = ref.kerala_date(rain.tolist(), days)
    except ValueError:
        expected = None
    assert outcome(days, rain) == expected


@given(year=YEARS, stations=st.integers(min_value=0, max_value=12), offset=st.integers(min_value=1, max_value=60))
def test_two_wet_days_in_a_row_at_enough_stations_set_the_date_on_the_second_day(year, stations, offset):
    """Make two consecutive days wet at `stations` of the 12 stations, from a day on or after 22 May, and nothing else wet:
    the date is the second of the two days when enough stations (6) are wet, and there is none otherwise."""
    days = onset.onset_days(year)
    first = next(i for i, d in enumerate(days) if d >= dt.date(year, 5, 22)) + offset
    rain = np.zeros((len(days), 12))
    rain[first:first + 2, :stations] = 15.0
    if stations >= onset.KERALA_MIN_STATIONS:
        assert outcome(days, rain) == days[first + 1].timetuple().tm_yday
    else:
        assert outcome(days, rain) is None


@given(case=kerala_rain())
def test_a_missing_station_reading_counts_as_a_dry_day(case):
    _, days, rain = case
    assert outcome(days, np.nan_to_num(rain)) == outcome(days, rain)


@given(year=YEARS)
def test_wet_stations_before_22_may_cannot_set_the_date(year):
    days = onset.onset_days(year)
    rain = np.zeros((len(days), 12))
    before = [i for i, d in enumerate(days) if d < dt.date(year, 5, 21)]
    rain[before] = 40.0                                         # every station wet on every day until 20 May
    assert outcome(days, rain) is None


@given(case=kerala_rain(), extra=st.integers(min_value=0, max_value=10_000))
def test_more_rain_at_the_stations_never_moves_the_kerala_date_later(case, extra):
    _, days, rain = case
    wetter = rain.copy()
    rows, cols = np.unravel_index(extra % rain.size, rain.shape)
    wetter[rows, cols] = 40.0
    before, after = outcome(days, rain), outcome(days, wetter)
    if before is not None:
        assert after is not None and after <= before


# ----------------------------------------------------------------------------------------------------
# Step 2: the latitude limit
# ----------------------------------------------------------------------------------------------------

@given(kerala=st.floats(min_value=130, max_value=180), lat=st.floats(min_value=0, max_value=40), speed=st.floats(min_value=0.1, max_value=3))
def test_the_latitude_limit_is_the_kerala_date_plus_the_days_the_monsoon_needs_to_travel_north_of_10_degrees(kerala, lat, speed):
    limit = float(onset.latitude_limit(kerala, np.float64(lat), np.float64(speed)))
    assert limit == pytest.approx(kerala + max(0.0, lat - 10.0) / speed)
    assert limit >= kerala                                          # the monsoon never reaches a cell before Kerala


@given(kerala=st.floats(min_value=130, max_value=180), lats=st.tuples(st.floats(min_value=-10, max_value=40), st.floats(min_value=-10, max_value=40)),
       speed=st.floats(min_value=0.1, max_value=3))
def test_a_cell_further_north_is_never_limited_to_an_earlier_day(kerala, lats, speed):
    south, north = sorted(lats)
    assert float(onset.latitude_limit(kerala, np.float64(south), np.float64(speed))) <= float(onset.latitude_limit(kerala, np.float64(north), np.float64(speed)))


@given(kerala=st.floats(min_value=130, max_value=180), lat=st.floats(min_value=10.5, max_value=40), speeds=st.tuples(st.floats(min_value=0.1, max_value=3), st.floats(min_value=0.1, max_value=3)))
def test_a_faster_monsoon_gives_an_earlier_or_equal_limit(kerala, lat, speeds):
    slow, fast = sorted(speeds)
    assert float(onset.latitude_limit(kerala, np.float64(lat), np.float64(fast))) <= float(onset.latitude_limit(kerala, np.float64(lat), np.float64(slow)))


# ----------------------------------------------------------------------------------------------------
# Step 5: the first two wet days in a row
# ----------------------------------------------------------------------------------------------------

THRESHOLDS = st.sampled_from([NAN, 0.5, 1.0, 2.5, 5.0])
AREA_RAIN = st.sampled_from([0.0, 0.25, 0.5, 0.75, 1.0, 2.0, 2.5, 5.0, 12.0, NAN])    # exact in float32, as the thresholds are


@st.composite
def pair_cases(draw):
    n_days = draw(st.integers(min_value=3, max_value=40))
    cells = draw(st.integers(min_value=1, max_value=4))
    area = draw(arrays(np.float32, (n_days, cells), elements=AREA_RAIN))
    threshold = np.array([draw(THRESHOLDS) for _ in range(cells)], dtype=np.float32)
    first_doy = draw(st.integers(min_value=120, max_value=130))
    earliest = np.array([draw(st.floats(min_value=first_doy - 3, max_value=first_doy + n_days + 3)) for _ in range(cells)])
    return area, first_doy, threshold, earliest


@given(case=pair_cases())
def test_the_onset_day_and_its_source_match_the_reference(case):
    area, first_doy, threshold, earliest = case
    days, sources = onset.first_pair(area, first_doy, threshold, earliest)
    for cell in range(area.shape[1]):
        day, source = ref.onset_pair(area[:, cell].tolist(), first_doy, float(threshold[cell]), float(earliest[cell]))
        assert (int(days[cell]), int(sources[cell])) == (day, source)


@given(case=pair_cases())
def test_a_rain_onset_is_a_wet_pair_on_or_after_the_earliest_day_and_the_first_such_pair(case):
    area, first_doy, threshold, earliest = case
    days, sources = onset.first_pair(area, first_doy, threshold, earliest)
    n_days = area.shape[0]
    for cell in np.flatnonzero(sources == onset.SOURCE_RAIN):
        i = int(days[cell]) - first_doy
        thr = threshold[cell]
        start = min(max(math.ceil(earliest[cell]) - first_doy, 1), n_days - 1)
        assert i >= start
        assert area[i, cell] >= thr and area[i - 1, cell] >= thr
        for j in range(start, i):                                    # no earlier qualifying pair
            assert not (area[j, cell] >= thr and area[j - 1, cell] >= thr)


@given(case=pair_cases())
def test_a_cell_with_no_rain_test_or_no_wet_pair_gets_the_earliest_day(case):
    area, first_doy, threshold, earliest = case
    days, sources = onset.first_pair(area, first_doy, threshold, earliest)
    n_days = area.shape[0]
    for cell in range(area.shape[1]):
        start_day = min(max(math.ceil(earliest[cell]) - first_doy, 1), n_days - 1) + first_doy
        if math.isnan(threshold[cell]):
            assert sources[cell] == onset.SOURCE_NO_RAIN_TEST
        if sources[cell] != onset.SOURCE_RAIN:
            assert int(days[cell]) == start_day


@given(case=pair_cases())
def test_the_onset_day_is_always_within_the_days_read(case):
    area, first_doy, threshold, earliest = case
    days, sources = onset.first_pair(area, first_doy, threshold, earliest)
    assert (days >= first_doy + 1).all() and (days <= first_doy + area.shape[0] - 1).all()
    assert set(sources.tolist()) <= {onset.SOURCE_RAIN, onset.SOURCE_NO_RAIN_TEST, onset.SOURCE_FALLBACK}


# ----------------------------------------------------------------------------------------------------
# Area rain
# ----------------------------------------------------------------------------------------------------

@st.composite
def rain_fields(draw):
    rows = draw(st.integers(min_value=3, max_value=26))
    cols = draw(st.integers(min_value=3, max_value=26))
    days = draw(st.integers(min_value=1, max_value=3))
    india = draw(arrays(np.bool_, (rows, cols), elements=st.booleans()))
    daily = draw(arrays(np.float32, (days, rows, cols), elements=st.sampled_from([0.0, 0.5, 1.0, 3.0, 20.0, NAN])))
    return daily, india


def area_rain_by_hand(daily, india):
    """The mean daily rain of the India cells in the 21 x 21 box around each cell (cells beyond the grid are absent)."""
    days, rows, cols = daily.shape
    out = np.full(daily.shape, np.nan)
    clean = np.nan_to_num(daily).astype(np.float64)
    for r in range(rows):
        for c in range(cols):
            box = (slice(max(r - 10, 0), r + 11), slice(max(c - 10, 0), c + 11))
            members = india[box]
            if members.any():
                out[:, r, c] = clean[:, box[0], box[1]][:, members].mean(axis=1)
    return out


@given(field=rain_fields())
def test_the_area_rain_is_the_mean_rain_of_the_india_cells_in_the_box_around_each_cell(field):
    daily, india = field
    got = onset.area_rain(daily, india)
    want = area_rain_by_hand(daily, india)
    assert np.isnan(got).tolist() == np.isnan(want).tolist()
    assert np.allclose(got, want, rtol=1e-3, atol=1e-3, equal_nan=True)


@given(field=rain_fields(), junk=st.floats(min_value=0, max_value=500, width=32))
def test_rain_on_cells_outside_india_is_ignored(field, junk):
    daily, india = field
    changed = np.where(india[None], daily, np.float32(junk))
    assert np.allclose(onset.area_rain(changed, india), onset.area_rain(daily, india), rtol=1e-3, atol=1e-3, equal_nan=True)


@given(field=rain_fields(), value=st.floats(min_value=0, max_value=100, width=32))
def test_a_field_of_one_value_has_that_value_wherever_there_is_an_india_cell_in_the_box(field, value):
    _, india = field
    daily = np.full((2,) + india.shape, value, dtype=np.float32)
    got = onset.area_rain(daily, india)
    has_box = area_rain_by_hand(np.ones_like(daily), india)
    inside = ~np.isnan(has_box)
    assert np.allclose(got[inside], value, rtol=1e-3, atol=1e-3)
    assert np.isnan(got[~inside]).all()


@given(field=rain_fields())
def test_the_area_rain_never_goes_outside_the_range_of_the_rain_it_averages(field):
    daily, india = field
    assume(india.any())
    got = onset.area_rain(daily, india)
    values = np.nan_to_num(daily)[:, india]
    ok = ~np.isnan(got)
    assert (got[ok] >= values.min() - 1e-3).all() and (got[ok] <= values.max() + 1e-3).all()


# ----------------------------------------------------------------------------------------------------
# The settings tables
# ----------------------------------------------------------------------------------------------------

def test_every_state_maps_to_a_known_region_and_every_region_is_used():
    assert set(onset.STATE_REGION.values()) <= set(onset.REGIONS)
    assert set(onset.REGIONS) <= set(onset.STATE_REGION.values())


def test_only_ladakh_has_no_rain_test_and_every_other_region_has_positive_settings():
    for code, (name, threshold, speed, margin) in onset.REGIONS.items():
        assert speed > 0 and margin >= 0
        assert (threshold is None) == (name == "Ladakh")
        assert threshold is None or threshold > 0


@given(codes=arrays(np.uint8, st.tuples(st.integers(1, 6), st.integers(1, 6)), elements=st.integers(0, 9)))
def test_the_region_settings_follow_the_table_and_unknown_cells_get_neutral_settings(codes):
    threshold, speed, margin = onset.region_settings(codes)
    for code, t, v, m in zip(codes.ravel().tolist(), threshold.ravel().tolist(), speed.ravel().tolist(), margin.ravel().tolist()):
        if code in onset.REGIONS:
            _, mm, vv, xx = onset.REGIONS[code]
            assert (math.isnan(t) if mm is None else t == pytest.approx(mm)) and v == pytest.approx(vv) and m == pytest.approx(xx)
        else:
            assert math.isnan(t) and v == 1.0 and m == 0.0


def test_the_twelve_kerala_stations_lie_in_kerala_and_coastal_karnataka():
    assert len(onset.KERALA_STATIONS) == 12
    assert onset.KERALA_MIN_STATIONS <= len(onset.KERALA_STATIONS)
    for lon, lat in onset.KERALA_STATIONS.values():
        assert 74.0 <= lon <= 77.5 and 8.0 <= lat <= 13.0


@given(rows=st.integers(min_value=1, max_value=30), cols=st.integers(min_value=1, max_value=5))
def test_the_latitude_of_each_row_falls_as_you_go_down_the_grid(rows, cols):
    from rasterio.transform import from_origin
    transform = from_origin(65.0, 38.0, 0.05, 0.05)
    lat = onset.cell_lat(transform, (rows, cols))
    assert lat.shape == (rows, cols)
    assert (np.diff(lat[:, 0]) < 0).all() and (lat == lat[:, :1]).all()
    assert lat[0, 0] == pytest.approx(38.0 - 0.025)
