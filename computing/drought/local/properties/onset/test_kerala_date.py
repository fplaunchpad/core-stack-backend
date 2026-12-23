"""Step 1 (primer 2.3): the Kerala date. `onset.kerala_date(station_rain, days)` -> day of year, or ValueError.

Start from: S.station_rain() gives (year, days, rain); reference.kerala_date is the independent oracle.
"""
import datetime as dt

import numpy as np
import pytest
from hypothesis import given, strategies as st

from computing.drought.local import onset
from computing.drought.local.properties import reference
from computing.drought.local.properties.onset import strategies as S
from computing.drought.local.properties.onset.scaffold import to_write


@to_write
@given(case=S.station_rain())
def test_K1_matches_the_oracle(case):
    """K1. The Kerala date is the same as the oracle's, or both find none."""


@to_write
@given(year=S.YEARS, stations=st.integers(0, 12), amount=st.sampled_from([14.99, 15.0, 15.01]))
def test_K2_the_limits_are_inclusive(year, stations, amount):
    """K2. Two wet days at `stations` stations: exactly 15.0 mm counts, 14.99 does not; exactly 6 stations count, 5 do not."""


@to_write
@given(year=S.YEARS)
def test_K3_only_the_second_day_is_tested_against_22_may(year):
    """K3. A wet 21 May followed by a wet 22 May gives 22 May; wet days that end on 21 May give nothing. (Pinned in
    test_observations.py in the first draft.)"""


@to_write
@given(case=S.station_rain())
def test_K4_it_is_the_first_qualifying_pair(case):
    """K4. No earlier day than the result is the second day of a qualifying pair on or after 22 May."""


@to_write
@given(case=S.station_rain(), extra=st.integers(0, 10_000))
def test_K5_more_rain_at_the_stations_never_moves_the_date_later(case, extra):
    """K5. Make one reading wetter: if there was a Kerala date, there still is one and it is not later."""


@to_write
@given(case=S.station_rain(), order=st.randoms(use_true_random=False))
def test_K6_the_order_of_the_stations_does_not_matter(case, order):
    """K6. Permute the 12 columns: the same date."""


@to_write
@given(case=S.station_rain())
def test_K7_a_missing_reading_counts_as_a_dry_day(case):
    """K7. Replace NaN by 0: the same date."""


@to_write
@given(year=S.YEARS)
def test_K8_no_qualifying_pair_by_31_august_is_an_error(year):
    """K8. All-dry stations raise ValueError (which would stop the whole season: a question for the maintainers)."""
