"""The inputs the rule reads: the region table, the stations, the row latitude, the days read."""
import datetime as dt

import numpy as np
import pytest
from hypothesis import given, strategies as st
from rasterio.transform import from_origin

from computing.drought.local import onset
from computing.drought.local.properties.onset import oracle, strategies as S
from computing.drought.local.properties.onset.scaffold import to_write
from computing.drought.local.properties.onset.world import TRANSFORM


@to_write
def test_S1_the_region_table_is_the_one_in_the_primer():
    """S1. onset.REGIONS == oracle.PRIMER_REGIONS, entry by entry (threshold None for Ladakh only)."""


@to_write
@given(codes=S.REGION_GRIDS)
def test_S2_region_settings_follow_the_table_and_unknown_codes_get_neutral_settings(codes):
    """S2. A known code gets its (threshold, speed, margin); code 0 or any unknown gets (NaN, 1.0, 0.0)."""


@to_write
def test_S3_every_state_maps_to_a_region_and_every_region_is_used():
    """S3. set(STATE_REGION.values()) == set(REGIONS)."""


@to_write
def test_S4_only_ladakh_has_no_rain_test_and_all_speeds_are_positive():
    """S4. threshold None only for Ladakh; speed > 0; margin >= 0."""


@to_write
def test_S5_the_kerala_stations_are_the_centres_of_distinct_cells():
    """S5. All 12 (lon, lat) sit at a 0.05-degree cell centre (x * 20 has fractional part .5) and map to 12 distinct cells."""


@to_write
@given(rows=st.integers(1, 30), cols=st.integers(1, 5))
def test_S6_the_latitude_of_a_row_falls_going_down_and_is_the_same_across_it(rows, cols):
    """S6. cell_lat decreases with the row, is constant along a row, and the first row is the top edge minus half a cell."""


@to_write
@given(year=S.YEARS)
def test_S7_the_days_read_run_without_gaps_from_the_first_day_of_week_19_to_31_august(year):
    """S7. onset_days(year)[0] = start of week 19 (7 May), [-1] = 31 August, one day apart, 117 or 118 days."""
