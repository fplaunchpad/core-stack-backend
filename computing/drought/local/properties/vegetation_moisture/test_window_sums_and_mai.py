"""MAI: window ET and PET sums, and their ratio (primer 2.6).

moisture.window_sums(et, pet, weights) -> (ET sum, PET sum) in mm. et, pet: lists, one raw array per composite (None = the
file is missing); weights: each composite's share of its days inside the window. Raw x 0.1 = mm per 8 days.
NaN where any composite is missing, or a value is coded (> 32700) or negative, or the PET sum is not above 0.
moisture.window_mai(et, pet, weights) = ET sum / PET sum x 100, NaN where the sums are NaN.
Start from: S.composite_sets(allow_missing=...) gives (et, pet, weights); oracle.mai is the one-pixel restatement.
"""
import math

import numpy as np
import pytest
from hypothesis import given, strategies as st

from computing.drought.local import moisture
from computing.drought.local.properties.scaffold import to_write
from computing.drought.local.properties.vegetation_moisture import oracle, strategies as S


@to_write
@given(case=S.composite_sets(allow_missing=True))
def test_MS1_the_window_sums_are_the_weighted_sums_in_millimetres_or_missing(case):
    """MS1. Per pixel: ET sum = sum(w * raw_et * 0.1), PET sum likewise, NaN exactly where oracle.mai says NaN."""


@to_write
@given(case=S.composite_sets())
def test_MS2_a_missing_composite_blanks_the_whole_window(case):
    """MS2. Replace one composite by None in both lists: every pixel's sums are NaN."""


@to_write
@given(case=S.composite_sets(), position=st.integers(0, 4), bad=st.sampled_from([32701, 32767, -1]))
def test_MS3_one_coded_or_negative_value_in_any_composite_blanks_that_pixel(case, position, bad):
    """MS3. Set one pixel's raw ET (or PET) in one composite to a coded or negative value: NaN for that pixel only; other
    pixels unchanged."""


@to_write
@given(raw=st.integers(0, 32700))
def test_MS4_32700_is_still_data_and_32701_is_not(raw):
    """MS4. Exactly 32700 is valid; 32701 is a land-cover code. Check ET and PET separately (PET = max(raw, 1) so the sum is > 0)."""


@to_write
@given(et=st.lists(st.integers(0, 600), min_size=1, max_size=4))
def test_MS5_a_pet_sum_of_zero_gives_no_value(et):
    """MS5. PET all 0: both sums NaN (not an infinity and not a MAI of 0)."""


@to_write
@given(case=S.composite_sets(), k=st.integers(2, 5))
def test_MS6_the_sums_are_linear_in_the_raw_values_and_in_the_weights(case, k):
    """MS6. Multiply every raw ET by k: the ET sum is multiplied by k and the PET sum is unchanged (where valid). Multiply
    the weights by k: both sums are multiplied by k."""


@to_write
@given(case=S.composite_sets(), order=st.randoms(use_true_random=False))
def test_MS7_the_order_of_the_composites_does_not_matter(case, order):
    """MS7. Shuffle the three lists together: the same sums (approx)."""


@to_write
def test_MS8_a_window_with_no_composite_at_all_raises_instead_of_giving_nan():
    """MS8. Observation: window_sums([None, None], [None, None], w) raises StopIteration (it takes the array shape from the
    first composite that exists). block_mai avoids it by testing `all(a is None for a in et)` first, but not for PET, so
    this only matters if it is called directly. Pin as an example, or ask the maintainers."""


@to_write
@given(case=S.composite_sets(allow_missing=True))
def test_MI1_mai_is_et_over_pet_times_100(case):
    """MI1. window_mai equals oracle.mai per pixel (NaN where it says NaN), approx."""


@to_write
@given(raws=st.lists(st.integers(1, 600), min_size=1, max_size=5), weights=st.lists(S.SHARES, min_size=5, max_size=5))
def test_MI2_when_the_plants_use_all_the_water_the_air_could_take_up_mai_is_100(raws, weights):
    """MI2. ET == PET in every composite: MAI == 100, whatever the weights."""


@to_write
@given(case=S.composite_sets(), k=st.integers(2, 5))
def test_MI3_doubling_et_doubles_mai_and_doubling_pet_halves_it(case, k):
    """MI3. Where valid: MAI(k * ET) = k * MAI; MAI(k * PET) = MAI / k (keep values below 32700 / k so they stay valid)."""


@to_write
@given(case=S.composite_sets(), k=st.sampled_from([0.5, 2.0, 4.0]))
def test_MI4_scaling_all_the_weights_does_not_change_the_mai(case, k):
    """MI4. MAI is a ratio, so multiplying every weight by k leaves it unchanged (approx) though the sums change."""


@to_write
@given(case=S.composite_sets())
def test_MI5_mai_is_never_negative_and_is_not_capped_at_100(case):
    """MI5. Where valid, MAI >= 0. ET > PET is allowed and gives MAI above 100 (nothing clips it before the rule)."""


@to_write
@given(case=S.composite_sets())
def test_MI6_a_valid_pixel_has_a_valid_mai_and_the_reverse(case):
    """MI6. isnan(MAI) == isnan(ET sum) == isnan(PET sum) for every pixel."""


@to_write
@given(case=S.composite_sets(), seed=st.integers(0, 100))
def test_MI7_each_pixel_is_independent_of_the_others(case, seed):
    """MI7. Shuffle the pixels of every composite the same way: the MAI array is shuffled the same way."""
