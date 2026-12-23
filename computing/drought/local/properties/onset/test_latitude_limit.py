"""Step 2 (primer 2.3): the latitude limit. `onset.latitude_limit(kerala, lat, speed)`.

limit = Kerala date + max(0, latitude - 10) / speed
"""
import numpy as np
import pytest
from hypothesis import given, strategies as st

from computing.drought.local import onset
from computing.drought.local.properties.onset import oracle, strategies as S
from computing.drought.local.properties.onset.scaffold import to_write


# A written example, to set the pattern: compare with the oracle, and state the identity the formula implies.
@given(kerala=S.KERALA_DATES, lat=S.LATITUDES, speed=S.SPEEDS)
def test_L1_the_limit_is_the_kerala_date_plus_the_travel_time(kerala, lat, speed):
    """L1. limit - Kerala date = max(0, latitude - 10) / speed exactly; so it is zero at or south of 10 N."""
    got = float(onset.latitude_limit(kerala, np.float64(lat), np.float64(speed)))
    assert got == pytest.approx(oracle.latitude_limit(kerala, lat, speed))
    assert got >= kerala
    if lat <= 10:
        assert got == kerala


@to_write
@given(kerala=S.KERALA_DATES, lat=S.LATITUDES, speeds=st.tuples(S.SPEEDS, S.SPEEDS))
def test_L2_a_slower_front_never_gives_an_earlier_limit(kerala, lat, speeds):
    """L2. At one latitude, more travel time (a lower speed) gives a later or equal limit; equal at or south of 10 N."""


@to_write
@given(kerala=S.KERALA_DATES, lats=st.tuples(S.LATITUDES, S.LATITUDES), speed=S.SPEEDS)
def test_L3_a_cell_further_north_never_has_an_earlier_limit(kerala, lats, speed):
    """L3. At one speed, the limit does not decrease with latitude."""


@to_write
@given(kerala=S.KERALA_DATES, lat=S.LATITUDES, speed=S.SPEEDS, shift=st.integers(-20, 20))
def test_L4_moving_the_kerala_date_moves_the_limit_by_the_same_amount(kerala, lat, speed, shift):
    """L4. limit(kerala + d) = limit(kerala) + d."""


@to_write
@given(year=S.YEARS)
def test_L5_the_limit_is_never_before_22_may(year):
    """L5. Compose kerala_date and latitude_limit: the limit is on or after 22 May as a DATE (day 142 or 143, by year)."""
