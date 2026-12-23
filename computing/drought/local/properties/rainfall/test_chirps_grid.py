"""The CHIRPS grid the stage works on (primer 2.4; rainfall.chirps_grid, cell_lonlat; mws and classify use the same grid).

chirps_grid(paths) reads transform, crs and (rows, cols) from the CHIRPS file of 1 January 1981, so the grid of every day is the grid of that file. cell_lonlat(transform, shape) gives the
longitude and latitude (degrees) of each cell's centre as two (rows, cols) arrays.
Use world.py (put_marker, TRANSFORM). Start from: nothing to generate.
"""
import numpy as np
import pytest
from hypothesis import given, strategies as st
from rasterio.transform import from_origin

from computing.drought.local import rainfall as rf
from computing.drought.local.properties.rainfall.world import COLS, CRS, ROWS, TRANSFORM, rain_world
from computing.drought.local.properties.scaffold import to_write


# A written example, to set the pattern: the cell centres are half a cell in from the upper left corner and step by one cell.
@given(rows=st.integers(1, 6), cols=st.integers(1, 6), size=st.sampled_from([0.05, 0.25]))
def test_CG1_the_cell_centres_are_half_a_cell_in_from_the_corner_and_one_cell_apart(rows, cols, size):
    """CG1. lon[r, c] == c0 + (c + .5) size and lat[r, c] == f0 - (r + .5) size for transform from_origin(c0, f0, size, size); shapes (rows, cols); lon is the same down a column, lat along a row."""
    transform = from_origin(70.0, 30.0, size, size)
    lon, lat = rf.cell_lonlat(transform, (rows, cols))
    assert lon.shape == lat.shape == (rows, cols)
    for r in range(rows):
        for c in range(cols):
            assert lon[r, c] == pytest.approx(70.0 + (c + 0.5) * size) and lat[r, c] == pytest.approx(30.0 - (r + 0.5) * size)


@to_write
def test_CG2_the_grid_is_read_from_the_1_january_1981_file_and_nothing_else():
    """CG2. chirps_grid(paths) == (TRANSFORM, CRS, (ROWS, COLS)) with only that file present; with it missing: rasterio error (no fallback to another day)."""


@to_write
def test_CG3_every_other_day_and_every_weekly_file_is_on_that_same_grid():
    """CG3. After put_year_days and ensure_weekly: each file's transform/shape equals chirps_grid(paths) (a day on another grid would be added to the wrong cells in compute_weekly; ask what happens)."""


@to_write
def test_CG4_the_cell_lonlat_arrays_have_latitude_falling_down_the_rows_and_longitude_rising_along_the_columns():
    """CG4. lat[r + 1, c] < lat[r, c]; lon[r, c + 1] > lon[r, c]."""


@to_write
def test_CG5_the_chirps_cell_of_a_500_metre_pixel_is_the_one_whose_box_contains_its_centre_and_mws_uses_the_same_rule():
    """CG5. Plumbing GG4 (lookup_index) and mws PX/RN: the CHIRPS cell index of a 500 m pixel from grid.lookup_index is floor((lon - c0)/size), floor((f0 - lat)/size); the cell_lonlat centre of that cell is within half a cell of the pixel centre."""
