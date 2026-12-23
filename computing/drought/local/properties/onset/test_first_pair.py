"""Step 5 (primer 2.3), the rain test: `onset.first_pair(area, first_doy, threshold, earliest)` -> (day, source).

Source 1: a pair of days in a row with area rain >= threshold, the second on or after the earliest day -> onset = the second.
Source 2: no rain test (threshold NaN, Ladakh) -> the earliest day.  Source 3: no pair by the last day -> the earliest day.
Start from: S.pair_cases(); reference.onset_pair is the independent oracle.
"""
import math

import numpy as np
import pytest
from hypothesis import given, strategies as st

from computing.drought.local import onset
from computing.drought.local.properties import reference
from computing.drought.local.properties.onset import strategies as S
from computing.drought.local.properties.onset.scaffold import to_write


@to_write
@given(case=S.pair_cases())
def test_P1_matches_the_oracle(case):
    """P1. (day, source) equal reference.onset_pair for every cell."""


@to_write
@given(case=S.pair_cases(past_the_end=False))
def test_P2_a_rain_onset_is_the_first_qualifying_pair(case):
    """P2. When source is 1: both days reach the threshold and no earlier pair does."""


@to_write
@given(case=S.pair_cases())
def test_P3_the_threshold_is_inclusive(case):
    """P3. Area rain exactly equal to the threshold counts as wet."""


@to_write
@given(case=S.pair_cases())
def test_P4_no_rain_test_gives_source_2_and_the_earliest_day(case):
    """P4. Threshold NaN -> source 2 and day = the (clipped) earliest day, even where a wet pair exists."""


@to_write
@given(case=S.pair_cases())
def test_P5_no_pair_gives_source_3_and_the_earliest_day(case):
    """P5. Threshold set, no wet pair from the start day on -> source 3 and day = the earliest day."""


@to_write
@given(case=S.pair_cases(), lower=st.sampled_from([0.25, 0.5, 1.0]))
def test_P6_a_lower_threshold_never_gives_a_later_onset(case, lower):
    """P6. Lower every (non-NaN) threshold: the onset day is the same or earlier."""


@to_write
@given(case=S.pair_cases(), later=st.integers(1, 10))
def test_P7_a_later_earliest_day_never_gives_an_earlier_onset(case, later):
    """P7. Raise the earliest day: the onset day is the same or later."""


@to_write
@given(case=S.pair_cases())
def test_P8_the_onset_is_within_the_days_read_and_not_before_the_earliest_day_unless_that_is_past_the_end(case):
    """P8. first_doy + 1 <= day <= last day read; day >= ceil(earliest) unless earliest is after the last day, when the
    code clips it to the last day (31 August): onset EARLIER than the earliest day. Unreachable with real Kerala dates."""
