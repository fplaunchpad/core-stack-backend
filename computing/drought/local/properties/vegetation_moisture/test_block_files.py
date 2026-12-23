"""The file-reading blocks, on the tiny MODIS world (world.py).

vegetation.block_window_max(paths, year, window) -> (66, rows, cols) int16: for each of the 22 windows, NDVI x 10000, NDWI x
10000 and the cloud-fallback flag (in that order), or -32768 / -32768 / 0 where the window has no composite.
moisture.block_mai(paths, season, window) -> (66, rows, cols) int16: the 22 MAI bands (%), then the 22 window ET bands, then
the 22 window PET bands (0.1 mm); -32768 where the window is missing.
Build a world with modis_world(); put the composites a window needs (weeks.vci_composites / weeks.mai_weights of
weeks.window_dates(year, week)); a composite you do not put is a missing file. Neighbouring windows OVERLAP, so they share
composites. Each test writes small files: use settings(max_examples=15, deadline=None).
"""
import numpy as np
import pytest
from hypothesis import given, settings, strategies as st

from computing.drought.local import moisture, vegetation, weeks
from computing.drought.local.properties.scaffold import to_write
from computing.drought.local.properties.vegetation_moisture import oracle, strategies as S
from computing.drought.local.properties.vegetation_moisture.world import COLS, ROWS, WINDOW, modis_world

FEW = settings(max_examples=15, deadline=None)


@to_write
@FEW
@given(year=S.SEASON_YEARS, week=S.WINDOW_WEEKS, red=st.integers(100, 3000), nir=st.integers(100, 6000), swir=st.integers(100, 6000))
def test_BW1_ndvi_uses_nir_and_red_and_ndwi_uses_nir_and_swir(year, week, red, nir, swir):
    """BW1. One clear composite set: the NDVI band = (nir - red) / (nir + red) x 10000 and the NDWI band = (nir - swir) / (nir + swir)
    x 10000, rounded (a swapped band would flip the sign)."""


@to_write
@FEW
@given(year=S.SEASON_YEARS, week=S.WINDOW_WEEKS)
def test_BW2_only_composites_with_at_least_four_days_inside_the_window_are_used(year, week):
    """BW2. Put a very high NDVI on a composite with 3 days inside the window (not in weeks.vci_composites): the window's
    NDVI is unchanged. Put it on one with 4 days: the window takes it."""


@to_write
@FEW
@given(year=S.SEASON_YEARS, week=S.WINDOW_WEEKS)
def test_BW3_a_composite_with_a_band_missing_is_skipped_and_the_window_uses_the_rest(year, week):
    """BW3. Delete one of b01/b02/b06/state for one composite: that composite is ignored, the others still give a value.
    Compare MAI (BM4), where one missing composite blanks the whole window."""


@to_write
@FEW
@given(year=S.SEASON_YEARS, week=S.WINDOW_WEEKS)
def test_BW4_a_window_with_no_composite_is_no_data_with_no_fallback_flag(year, week):
    """BW4. No files for a window's composites: NDVI and NDWI bands are -32768 and the fallback band is 0."""


@to_write
@FEW
@given(year=S.SEASON_YEARS, week=S.WINDOW_WEEKS, state=st.sampled_from([0, 3, 1, 2, 4, 1024]))
def test_BW5_the_fallback_band_is_1_exactly_when_no_composite_of_the_window_is_clear(year, week, state):
    """BW5. All composites with the same state: fallback 1 if that state is not clear (1, 2, 4, 1024), 0 if clear (0, 3).
    The value is then the highest of all images instead of the highest clear one."""


@to_write
@FEW
@given(season=S.SEASON_YEARS, week=S.WINDOW_WEEKS, et=st.integers(1, 600), pet=st.integers(1, 600))
def test_BM1_the_mai_band_of_a_window_is_the_weighted_ratio_of_its_composites(season, week, et, pet):
    """BM1. Put every composite of the window (weeks.mai_weights) with ET and PET: the MAI band = round(100 * et / pet)."""


@to_write
@FEW
@given(season=S.SEASON_YEARS, week=S.WINDOW_WEEKS, et=st.integers(1, 600), pet=st.integers(1, 600))
def test_BM2_the_three_groups_of_bands_are_mai_then_window_et_then_window_pet_in_tenths_of_a_millimetre(season, week, et, pet):
    """BM2. Band i = MAI, band 22 + i = window ET x 10 (0.1 mm), band 44 + i = window PET x 10, for window index i."""


@to_write
@FEW
@given(season=S.SEASON_YEARS, week=S.WINDOW_WEEKS)
def test_BM3_a_window_whose_composites_are_all_missing_is_no_data_in_all_three_bands(season, week):
    """BM3. No ET files for the window: -32768 in its MAI, ET and PET bands."""


@to_write
@FEW
@given(season=S.SEASON_YEARS, week=S.WINDOW_WEEKS)
def test_BM4_one_missing_composite_blanks_the_whole_window_unlike_ndvi(season, week):
    """BM4. Leave out one composite of a window that has the others: its three bands are -32768 (NaN stored). A neighbouring
    window that shares the other composites but not the missing one is unaffected."""


@to_write
@FEW
@given(season=S.SEASON_YEARS, week=S.WINDOW_WEEKS, et=st.integers(1, 600))
def test_BM5_a_composite_that_only_partly_overlaps_counts_by_its_share_of_days(season, week, et):
    """BM5. Give the composites different ET: the window ET equals sum(share * et_i * 0.1) with shares from weeks.mai_weights."""
