"""NDVI/NDWI and the cloud mask (primer 2.5).

vegetation.normalized_difference(a, b) = (a - b) / (a + b) of scaled reflectance; NaN where either is no-data (-28672) or the
sum is 0. NDVI = nd(NIR b02, red b01); NDWI = nd(NIR b02, SWIR b06).
vegetation.clear_mask(state): clear when the cloud state (bits 0-1) is 0 or 3, no shadow (bit 2), no internal cloud flag
(bit 10), and the state is not 65535 (no data).
Start from: S.REFLECTANCE, S.REFLECTANCE_OR_NODATA, S.STATE; oracle.normalized_difference, oracle.is_clear.
"""
import numpy as np
import pytest
from hypothesis import assume, given, strategies as st

from computing.drought.local import vegetation
from computing.drought.local.properties.scaffold import to_write
from computing.drought.local.properties.vegetation_moisture import oracle, strategies as S


# A written example, to set the pattern: exhaustive instead of random, since there are only 65,536 possible states.
def test_CM1_the_cloud_mask_agrees_with_the_bit_rules_on_every_possible_state():
    """CM1. All 65,536 StateQA values: clear_mask equals oracle.is_clear."""
    states = np.arange(65536, dtype=np.int64)
    assert vegetation.clear_mask(states).tolist() == [oracle.is_clear(int(s)) for s in states]


@to_write
@given(state=st.integers(0, 65534), bit=S.CLOUD_BITS)
def test_CM2_a_shadow_or_an_internal_cloud_flag_makes_a_pixel_not_clear(state, bit):
    """CM2. Set bit 2 (shadow) or bit 10 (internal cloud flag) on any state: not clear."""


@to_write
@given(state=st.integers(0, 65534), other=st.integers(0, 65535))
def test_CM3_only_four_bits_decide_it(state, other):
    """CM3. Except for 65535, flipping any bit other than 0, 1, 2 and 10 never changes the answer."""


@to_write
@given(high=st.integers(0, 63).map(lambda n: n << 2))
def test_CM4_cloud_states_0_and_3_are_clear_and_1_and_2_are_not(high):
    """CM4. With no shadow/internal flags set: cloud state 0 (clear) and 3 (not set) are clear; 1 (cloudy) and 2 (mixed) are not."""


@to_write
def test_CM5_the_no_data_state_is_never_clear_and_the_mask_keeps_the_shape():
    """CM5. 65535 is not clear (note: its own bit 2 is set, so the explicit no-data test is redundant). Any array shape
    and integer dtype comes back as a boolean array of the same shape."""


@to_write
@given(pairs=st.lists(st.tuples(S.REFLECTANCE_OR_NODATA, S.REFLECTANCE_OR_NODATA), min_size=1, max_size=10))
def test_ND1_the_index_matches_the_formula(pairs):
    """ND1. normalized_difference equals oracle.normalized_difference element by element (approx, float32)."""


@to_write
@given(value=S.REFLECTANCE)
def test_ND2_no_data_in_either_band_or_a_zero_sum_gives_no_index(value):
    """ND2. -28672 in either position: NaN. a + b == 0 (for example 5 and -5): NaN, not an infinity."""


@to_write
@given(a=st.integers(0, 16000), b=st.integers(0, 16000))
def test_ND3_swapping_the_two_bands_flips_the_sign(a, b):
    """ND3. nd(a, b) = -nd(b, a) where a + b > 0."""


@to_write
@given(a=st.integers(0, 16000), b=st.integers(0, 16000))
def test_ND4_for_reflectances_that_are_not_negative_the_index_lies_between_minus_1_and_1(a, b):
    """ND4. Where a + b > 0: -1 <= nd <= 1."""


@to_write
@given(a=st.integers(1, 4000), b=st.integers(1, 4000), k=st.integers(1, 4))
def test_ND5_the_index_does_not_depend_on_the_scale_of_the_reflectance(a, b, k):
    """ND5. nd(k * a, k * b) = nd(a, b) (approx)."""


@to_write
@given(nir=st.integers(0, 8000), more=st.integers(1, 4000), other=st.integers(1, 8000))
def test_ND6_more_near_infrared_never_lowers_the_index_and_more_red_or_swir_never_raises_it(nir, more, other):
    """ND6. nd(nir + more, other) >= nd(nir, other) and nd(nir, other + more) <= nd(nir, other): greener is higher. This is
    the direction NDVI and NDWI are meant to have (NIR first, in both)."""
