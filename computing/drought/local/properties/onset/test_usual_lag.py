"""The usual lag: `onset.usual_lag(paths, season)` = the median over 1981 .. season - 1 of each cell's lag file.

These need files: use `tiny_world(season, lag_days={year: lag or (ROWS, COLS) array})` from world.py.
Files are written to a temporary folder, so keep max_examples small (settings(max_examples=25)).
"""
import numpy as np
import pytest
from hypothesis import given, settings, strategies as st

from computing.drought.local import onset
from computing.drought.local.properties.onset import oracle, strategies as S
from computing.drought.local.properties.onset.scaffold import to_write
from computing.drought.local.properties.onset.world import COLS, ROWS, tiny_world

FEW = settings(max_examples=25, deadline=None)


@to_write
@FEW
@given(lags=st.lists(S.USUAL_LAGS, min_size=1, max_size=8))
def test_U1_it_is_the_median_of_the_past_years_lags(lags):
    """U1. Year i (1981 + i) has lag lags[i]; season = 1981 + len(lags). Result == oracle.median_lag(lags)."""


@to_write
@FEW
@given(lags=st.lists(S.USUAL_LAGS, min_size=2, max_size=8), seed=st.integers(0, 100))
def test_U2_the_order_of_the_years_does_not_matter(lags, seed):
    """U2. Shuffle which year has which lag: the same usual lag."""


@to_write
@FEW
@given(lags=st.lists(S.USUAL_LAGS, min_size=1, max_size=8))
def test_U3_it_lies_between_the_smallest_and_largest_lag(lags):
    """U3. min(lags) <= usual lag <= max(lags)."""


@to_write
@FEW
@given(lags=st.lists(st.one_of(S.USUAL_LAGS, st.just(float("nan"))), min_size=1, max_size=8))
def test_U4_missing_years_are_skipped_and_a_cell_with_none_gets_0(lags):
    """U4. NaN lags are ignored; all NaN gives 0."""


@to_write
def test_U5_the_seasons_own_year_is_not_used_and_the_first_season_has_no_past():
    """U5. A lag file for the season's own year (or later) changes nothing; season 1981 has no past years: result 0.0."""
