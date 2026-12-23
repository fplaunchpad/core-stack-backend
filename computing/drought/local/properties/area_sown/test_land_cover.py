"""Which raw land-cover values count as which class, and the kharif and valid counts of a pixel (primer 2.7).

cropland.lulc_classes(values) -> uint8: classes 1-12 as they are, plantation (13) counted as trees (6), everything else (0,
negatives, 14 and above, NaN, 255) as 0; float rasters are rounded first. oracle.lulc_class is the one-value restatement.
cropland.kharif_and_valid(counts) -> (kharif, valid): counts (13, ...) cells of each class (index 0 unused);
kharif = classes 8 + 10 + 11, valid = classes 1..12 (as int64, so the sums cannot overflow the uint16 counts).
Start from: S.RAW_LULC, S.RAW_LULC_FLOAT, S.cell_counts().
"""
import numpy as np
import pytest
from hypothesis import given, strategies as st

from computing.drought.local import cropland
from computing.drought.local.properties.area_sown import oracle, strategies as S
from computing.drought.local.properties.scaffold import to_write


@to_write
@given(values=st.lists(S.RAW_LULC, min_size=1, max_size=20))
def test_LC1_whole_number_values_map_to_the_oracles_class(values):
    """LC1. lulc_classes(np.array(values)) equals [oracle.lulc_class(v) ...] (use an int dtype and a uint8 raster)."""


@to_write
@given(values=st.lists(S.RAW_LULC_FLOAT, min_size=1, max_size=20))
def test_LC2_float_values_are_rounded_first_and_missing_ones_are_class_0(values):
    """LC2. Floats such as 7.4 -> 7, 7.6 -> 8, 12.5 -> 12 (half to even), 13.4 -> 13 -> 6 (tree), NaN -> 0. Equals oracle.lulc_class."""


@to_write
def test_LC3_plantation_counts_as_tree_and_nothing_else_changes():
    """LC3. 13 -> 6, every other value 1-12 is unchanged. (No class of the kharif group is created from another one.)"""


@to_write
@given(values=st.lists(st.integers(-1000, 70000), min_size=1, max_size=20))
def test_LC4_values_outside_1_to_13_are_not_land_cover(values):
    """LC4. 0, negatives, 14-255 and larger numbers all give 0 and never an error; the result is always within 0..12."""


@to_write
@given(values=st.lists(S.RAW_LULC, min_size=1, max_size=20))
def test_LC5_the_result_is_a_uint8_of_the_same_shape_and_applying_it_twice_changes_nothing(values):
    """LC5. dtype uint8, shape kept (try 1-D and 2-D), and lulc_classes(lulc_classes(x)) == lulc_classes(x)."""


@to_write
@given(counts=S.cell_counts())
def test_KV1_valid_cells_are_those_of_classes_1_to_12_and_kharif_those_of_8_10_and_11(counts):
    """KV1. kharif_and_valid(counts) equals oracle.kharif_and_valid of each pixel's counts: valid = sum of rows 1..12, kharif = rows 8+10+11."""


@to_write
@given(counts=S.cell_counts())
def test_KV2_kharif_never_exceeds_valid_and_the_other_classes_make_up_the_rest(counts):
    """KV2. kharif <= valid, and valid - kharif = the sum of the non-kharif classes 1-7, 9, 12."""


@to_write
@given(counts=S.cell_counts(max_cells=60000))
def test_KV3_the_sums_do_not_overflow_the_16_bit_counts(counts):
    """KV3. Counts near 65535 per class: kharif and valid are int64, so they can pass 65535 without wrapping."""


@to_write
@given(counts=S.cell_counts())
def test_KV4_index_0_is_never_counted_even_if_it_is_not_zero(counts):
    """KV4. Put cells in row 0 (the 'unused' class): kharif and valid are unchanged. (count_block never fills it; this pins that
    kharif_and_valid does not depend on it.)"""
