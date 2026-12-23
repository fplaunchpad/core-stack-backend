"""Step 5 (primer 2.3), the area rain: `onset.area_rain(daily, india)` -> (days, rows, cols).

The mean daily rain of the India cells in the 21 x 21-cell box around each cell. NaN where the box has no India cell.
Start from: S.rain_fields() gives (daily, india); oracle.area_rain_cell is the one-cell restatement.
"""
import numpy as np
import pytest
from hypothesis import given, strategies as st

from computing.drought.local import onset
from computing.drought.local.properties.onset import oracle, strategies as S
from computing.drought.local.properties.onset.scaffold import to_write


@to_write
@given(field=S.rain_fields())
def test_A1_matches_the_oracle_cell_by_cell(field):
    """A1. Same as oracle.area_rain_cell, NaN where the oracle says NaN (use a small tolerance: it is float32)."""


@to_write
@given(field=S.rain_fields(), junk=st.floats(0, 500, width=32))
def test_A2_rain_on_cells_outside_india_is_ignored(field, junk):
    """A2. Overwrite the rain outside India: no change."""


@to_write
@given(field=S.rain_fields())
def test_A3_it_stays_within_the_range_of_the_rain_it_averages(field):
    """A3. min <= area rain <= max of the India cells' rain (NaN counted as 0)."""


@to_write
@given(field=S.rain_fields(), value=st.floats(0, 100, width=32))
def test_A4_a_field_of_one_value_gives_that_value(field, value):
    """A4. Constant rain everywhere gives that value wherever the box has an India cell, and NaN elsewhere."""


@to_write
@given(field=S.rain_fields())
def test_A5_missing_rain_counts_as_zero(field):
    """A5. Replace NaN by 0: the same area rain."""


@to_write
@given(field=S.rain_fields())
def test_A6_a_cell_with_no_india_cell_in_its_box_is_missing(field):
    """A6. All-False india mask gives all NaN."""
