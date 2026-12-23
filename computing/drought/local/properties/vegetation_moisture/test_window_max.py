"""The highest clear value of a window (primer 2.5).

vegetation.window_max(values, clear) -> (value, fallback). values: a list of per-image arrays (NaN = no value); clear: matching
booleans. The value is the highest CLEAR value; if no image is clear, the highest of all values with fallback True; no values
at all gives NaN and no fallback. oracle.window_max is the one-pixel restatement.
Start from: S.image_sets() gives (values (images, pixels), clear (images, pixels)); pass list(values), list(clear).
"""
import numpy as np
import pytest
from hypothesis import given, strategies as st

from computing.drought.local import vegetation
from computing.drought.local.properties.scaffold import to_write
from computing.drought.local.properties.vegetation_moisture import oracle, strategies as S


@to_write
@given(case=S.image_sets())
def test_WM1_the_value_and_the_fallback_flag_match_the_oracle(case):
    """WM1. For each pixel's column: (value, fallback) equals oracle.window_max."""


@to_write
@given(case=S.image_sets(), order=st.randoms(use_true_random=False))
def test_WM2_the_order_of_the_images_does_not_matter(case, order):
    """WM2. Shuffle the images (values and clear together): the same value and flag."""


@to_write
@given(case=S.image_sets(), junk=st.integers(-16, 16).map(lambda n: np.float32(n / 16)))
def test_WM3_a_cloudy_image_cannot_change_the_answer_while_any_image_is_clear(case, junk):
    """WM3. Overwrite the values of the not-clear images with anything: pixels with some clear value are unchanged."""


@to_write
@given(case=S.image_sets())
def test_WM4_the_fallback_flag_is_set_exactly_when_nothing_is_clear_but_something_has_a_value(case):
    """WM4. fallback == (some value) and not (some clear value); and the value is NaN exactly when there is no value at all."""


@to_write
@given(case=S.image_sets())
def test_WM5_the_result_is_one_of_the_values_and_the_highest_of_the_group_it_comes_from(case):
    """WM5. The result is one of the input values; with a clear value it is >= every clear value; in fallback it is >= every value."""


@to_write
@given(case=S.image_sets(), extra=st.integers(-16, 16).map(lambda n: np.float32(n / 16)))
def test_WM6_adding_a_clear_image_never_lowers_the_value_and_a_cloudy_one_only_matters_when_none_is_clear(case, extra):
    """WM6. Append a clear image with value `extra`: the result is >= before (unless it was NaN). Append a cloudy one: the
    result changes only for pixels that had no clear value."""


@to_write
@given(case=S.image_sets())
def test_WM7_missing_values_are_ignored(case):
    """WM7. NaN values are left out: a NaN clear image does not make a pixel 'clear', and an all-NaN pixel gives NaN, no fallback."""


@to_write
def test_WM8_the_cloud_fallback_flag_comes_from_the_ndvi_only():
    """WM8. Observation, to pin or ask about: block_window_max takes the fallback flag from the NDVI call and discards the
    one from the NDWI call (`ndwi, _ = window_max(...)`). A pixel whose only clear image has a valid NDWI but no valid NDVI
    would show fallback for NDVI and not for NDWI, and the layer reports the NDVI's."""
