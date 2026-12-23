"""The whole onset step: `onset.season_onset(paths, season, read_day)` on the tiny synthetic India (world.py).

Build a world with tiny_world(season, lag_days=..., year_rain=make_year(season, kerala_pair_start=..., area_wet_days=...)).
The result is a dict: day, week, source, earliest, region, india, kerala. Each test makes a small world, so keep
max_examples small.
"""
import datetime as dt

import numpy as np
import pytest
from hypothesis import given, settings, strategies as st

from computing.drought.local import onset
from computing.drought.local.properties import reference
from computing.drought.local.properties.onset import oracle, strategies as S
from computing.drought.local.properties.onset.scaffold import to_write
from computing.drought.local.properties.onset.world import COLS, ROWS, TRANSFORM, make_year, tiny_world

FEW = settings(max_examples=15, deadline=None)


@to_write
@FEW
@given(season=st.integers(1983, 2030), start=st.integers(20, 60))
def test_O1_the_onset_week_is_the_week_containing_the_onset_day(season, start):
    """O1. week == reference.week_of(date of day) for every land cell."""


@to_write
@FEW
@given(season=st.integers(1983, 2030), start=st.integers(20, 60))
def test_O2_no_cell_has_onset_before_week_21(season, start):
    """O2. week >= 21 for every land cell (the micro-watershed layer relies on this and raises if it fails)."""


@to_write
@FEW
@given(season=st.integers(1983, 2030), start=st.integers(20, 60), lag=S.USUAL_LAGS)
def test_O3_onset_is_never_before_the_latitude_limit_or_the_floor(season, start, lag):
    """O3. day >= earliest >= max(limit, floor) >= Kerala date (see test_first_pair P8 for the clip at 31 August)."""


@to_write
@FEW
@given(season=st.integers(1983, 2030), start=st.integers(20, 60))
def test_O4_a_cell_outside_land_has_no_onset(season, start):
    """O4. region 0 cells: day NaN, week 0, source 0."""


@to_write
@FEW
@given(season=st.integers(1983, 2030), start=st.integers(20, 60), code=S.REGION_CODES)
def test_O5_each_cell_uses_its_own_regions_settings(season, start, code):
    """O5. Change the region of all cells: the earliest day moves as the table's speed and margin say."""


@to_write
@FEW
@given(season=st.integers(1983, 2030))
def test_O6_a_season_with_no_kerala_date_stops_with_an_error(season):
    """O6. No rain at the stations: ValueError (pinned; a question for the maintainers)."""
