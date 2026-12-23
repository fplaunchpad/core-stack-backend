"""Steps 3 and 4 (primer 2.3): the usual-lag floor and the earliest day, now functions in onset.py.

onset.usual_lag_floor(kerala, usual_lag, margin) = max(kerala + usual_lag - margin, kerala)
onset.earliest_day(limit, floor)                 = ceil(max(limit, floor))
"""
import numpy as np
import pytest
from hypothesis import given, strategies as st

from computing.drought.local import onset
from computing.drought.local.properties.onset import oracle, strategies as S
from computing.drought.local.properties.onset.scaffold import to_write


@to_write
@given(kerala=S.KERALA_DATES, lag=S.USUAL_LAGS, margin=S.MARGINS)
def test_F1_the_floor_matches_the_oracle(kerala, lag, margin):
    """F1. Same as oracle.usual_lag_floor."""


@to_write
@given(kerala=S.KERALA_DATES, lag=S.USUAL_LAGS, margin=S.MARGINS)
def test_F2_the_floor_is_never_before_the_kerala_date(kerala, lag, margin):
    """F2. floor >= Kerala date; equal when usual lag <= margin."""


@to_write
@given(kerala=S.KERALA_DATES, lags=st.tuples(S.USUAL_LAGS, S.USUAL_LAGS), margin=S.MARGINS)
def test_F3_a_longer_usual_lag_never_lowers_the_floor(kerala, lags, margin):
    """F3. Non-decreasing in the usual lag."""


@to_write
@given(kerala=S.KERALA_DATES, lag=S.USUAL_LAGS, margins=st.tuples(S.MARGINS, S.MARGINS))
def test_F4_a_bigger_margin_never_raises_the_floor(kerala, lag, margins):
    """F4. Non-increasing in the margin."""


@to_write
@given(kerala=S.KERALA_DATES, lag=S.USUAL_LAGS, margin=S.MARGINS, shift=st.integers(-20, 20))
def test_F5_the_floor_does_not_depend_on_latitude_and_moves_with_the_kerala_date(kerala, lag, margin, shift):
    """F5. There is no latitude argument; shifting the Kerala date by d shifts the floor by d."""


@to_write
@given(limit=st.floats(140, 260), floor=st.floats(140, 260))
def test_E1_the_earliest_day_is_the_later_of_the_two_rounded_up(limit, floor):
    """E1. max(limit, floor) <= earliest < max(limit, floor) + 1, and it is a whole number. Matches the oracle."""


@to_write
@given(limit=st.floats(140, 260), floor=st.floats(140, 260))
def test_E2_it_is_at_least_both_the_limit_and_the_floor(limit, floor):
    """E2. earliest >= limit and earliest >= floor."""


@to_write
@given(kerala=S.KERALA_DATES, lat=S.LATITUDES, speed=S.SPEEDS, lag=S.USUAL_LAGS, margin=S.MARGINS)
def test_E3_the_earliest_day_is_never_before_the_kerala_date(kerala, lat, speed, lag, margin):
    """E3. Chain latitude_limit, usual_lag_floor, earliest_day."""


@to_write
@given(kerala=S.KERALA_DATES, lats=st.tuples(S.LATITUDES, S.LATITUDES), speed=S.SPEEDS, lag=S.USUAL_LAGS, margin=S.MARGINS)
def test_E4_with_the_other_inputs_fixed_it_does_not_decrease_with_latitude(kerala, lats, speed, lag, margin):
    """E4. Non-decreasing in latitude (flat south of 10 N and wherever the floor is the larger). Across real cells it
    need not rise, because each cell has its own floor."""


@to_write
@given(kerala=S.KERALA_DATES, lat=S.LATITUDES, speed=S.SPEEDS, lag=S.USUAL_LAGS, margin=S.MARGINS, shift=st.integers(-20, 20))
def test_E5_moving_the_kerala_date_by_whole_days_moves_the_earliest_day_by_the_same(kerala, lat, speed, lag, margin, shift):
    """E5. Shift equivariance of the whole chain (whole-day shifts only: the rounding is to whole days)."""
