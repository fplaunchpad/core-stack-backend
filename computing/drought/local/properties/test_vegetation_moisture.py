"""Properties of the two satellite indicators: VCI (vegetation.py) and MAI (moisture.py).

VCI says how green a pixel is in a 4-week window compared with the same window in every year since 2000. It is built from
the MODIS NDVI and NDWI of the clearest image in the window, so there are three small steps to get right: telling a clear
image from a cloudy one (the StateQA bits), taking the highest clear value, and scaling it between the lowest and highest
the pixel has ever had. MAI says how much of the water the air could take up (PET) the plants actually used (ET), summed over
the MODIS composites that overlap the window, each counted by the share of its days that fall inside it.

Each function is compared with the one-pixel loops in `reference.py`. The cloud test is also checked on every one of the
65,536 possible StateQA values.
"""
import math

import numpy as np
import pytest
from hypothesis import assume, given, strategies as st
from hypothesis.extra.numpy import arrays

from computing.drought.local import moisture, vegetation
from computing.drought.local.properties import reference as ref

NAN = float("nan")
REFLECTANCE = st.integers(min_value=-100, max_value=16000)                         # MOD09A1's valid range
REFLECTANCE_OR_NODATA = st.one_of(REFLECTANCE, st.just(vegetation.REFLECTANCE_NODATA))


# ----------------------------------------------------------------------------------------------------
# NDVI / NDWI
# ----------------------------------------------------------------------------------------------------

@given(pairs=st.lists(st.tuples(REFLECTANCE_OR_NODATA, REFLECTANCE_OR_NODATA), min_size=1, max_size=10))
def test_the_normalized_difference_matches_the_reference(pairs):
    a, b = (np.array(c, dtype=np.int16) for c in zip(*pairs))
    got = vegetation.normalized_difference(a, b)
    for g, (x, y) in zip(got.tolist(), pairs):
        want = ref.normalized_difference(x, y)
        assert (math.isnan(g) and math.isnan(want)) or g == pytest.approx(want, rel=1e-5, abs=1e-6)


@given(a=st.integers(min_value=0, max_value=16000), b=st.integers(min_value=0, max_value=16000))
def test_for_reflectances_that_are_not_negative_the_index_lies_between_minus_1_and_1(a, b):
    assume(a + b > 0)
    value = float(vegetation.normalized_difference(np.array([a]), np.array([b]))[0])
    assert -1.0 <= value <= 1.0


@given(a=st.integers(min_value=0, max_value=16000), b=st.integers(min_value=0, max_value=16000))
def test_swapping_the_two_bands_flips_the_sign(a, b):
    assume(a + b > 0)
    x, y = np.array([a]), np.array([b])
    assert float(vegetation.normalized_difference(x, y)[0]) == pytest.approx(-float(vegetation.normalized_difference(y, x)[0]), abs=1e-6)


@given(a=st.integers(min_value=1, max_value=4000), b=st.integers(min_value=1, max_value=4000), k=st.integers(min_value=1, max_value=4))
def test_the_index_does_not_depend_on_the_scale_of_the_reflectance(a, b, k):
    assert float(vegetation.normalized_difference(np.array([a * k]), np.array([b * k]))[0]) == pytest.approx(
        float(vegetation.normalized_difference(np.array([a]), np.array([b]))[0]), rel=1e-5, abs=1e-6)


@given(value=st.integers(min_value=-100, max_value=16000))
def test_no_data_in_either_band_gives_no_index(value):
    nodata = np.array([vegetation.REFLECTANCE_NODATA])
    assert math.isnan(float(vegetation.normalized_difference(nodata, np.array([value]))[0]))
    assert math.isnan(float(vegetation.normalized_difference(np.array([value]), nodata)[0]))


def test_bands_that_add_up_to_zero_give_no_index_instead_of_dividing_by_zero():
    assert math.isnan(float(vegetation.normalized_difference(np.array([5]), np.array([-5]))[0]))


# ----------------------------------------------------------------------------------------------------
# Cloud mask
# ----------------------------------------------------------------------------------------------------

def test_the_cloud_mask_agrees_with_the_reference_on_every_possible_state_value():
    states = np.arange(65536, dtype=np.int64)
    got = vegetation.clear_mask(states)
    assert got.tolist() == [ref.is_clear(int(s)) for s in states]


@given(state=st.integers(min_value=0, max_value=65534), bit=st.sampled_from([2, 10]))
def test_a_cloud_shadow_or_an_internal_cloud_flag_makes_the_pixel_not_clear(state, bit):
    flagged = np.array([state | (1 << bit)])
    assert not bool(vegetation.clear_mask(flagged)[0])


def test_the_no_data_state_is_never_clear():
    assert not bool(vegetation.clear_mask(np.array([vegetation.STATE_NODATA]))[0])


# ----------------------------------------------------------------------------------------------------
# The highest clear value of a window
# ----------------------------------------------------------------------------------------------------

@st.composite
def image_sets(draw):
    images = draw(st.integers(min_value=1, max_value=5))
    pixels = draw(st.integers(min_value=1, max_value=4))
    values = draw(arrays(np.float32, (images, pixels), elements=st.one_of(st.floats(min_value=-1, max_value=1, width=32), st.just(np.float32(NAN)))))
    clear = draw(arrays(np.bool_, (images, pixels), elements=st.booleans()))
    return values, clear


@given(case=image_sets())
def test_the_window_maximum_and_its_fallback_flag_match_the_reference(case):
    values, clear = case
    best, fallback = vegetation.window_max(list(values), list(clear))
    for pixel in range(values.shape[1]):
        want, want_fallback = ref.window_max(values[:, pixel].tolist(), clear[:, pixel].tolist())
        assert (math.isnan(float(best[pixel])) and math.isnan(want)) or float(best[pixel]) == pytest.approx(want)
        assert bool(fallback[pixel]) == want_fallback


@given(case=image_sets(), order=st.randoms(use_true_random=False))
def test_the_order_of_the_images_does_not_matter(case, order):
    values, clear = case
    index = list(range(values.shape[0]))
    order.shuffle(index)
    a = vegetation.window_max(list(values), list(clear))
    b = vegetation.window_max([values[i] for i in index], [clear[i] for i in index])
    assert np.array_equal(a[0], b[0], equal_nan=True) and np.array_equal(a[1], b[1])


@given(case=image_sets(), junk=st.floats(min_value=-1, max_value=1, width=32))
def test_a_cloudy_image_cannot_change_the_answer_while_any_image_is_clear(case, junk):
    """The highest CLEAR value is used; images flagged as cloudy only matter for a pixel with no clear image at all."""
    values, clear = case
    changed = np.where(clear, values, np.float32(junk))
    a, _ = vegetation.window_max(list(values), list(clear))
    b, _ = vegetation.window_max(list(changed), list(clear))
    some_clear = (clear & ~np.isnan(values)).any(axis=0)
    assert np.array_equal(a[some_clear], b[some_clear], equal_nan=True)


@given(case=image_sets())
def test_the_fallback_flag_is_set_exactly_when_no_image_is_clear_but_some_image_has_a_value(case):
    values, clear = case
    best, fallback = vegetation.window_max(list(values), list(clear))
    has_value = (~np.isnan(values)).any(axis=0)
    has_clear_value = ((~np.isnan(values)) & clear).any(axis=0)
    assert fallback.tolist() == (has_value & ~has_clear_value).tolist()
    assert (np.isnan(best) == ~has_value).all()


# ----------------------------------------------------------------------------------------------------
# VCI
# ----------------------------------------------------------------------------------------------------

@st.composite
def vci_cases(draw, spread=True):
    years = draw(st.integers(min_value=2, max_value=12))
    pixels = draw(st.integers(min_value=1, max_value=3))
    history = draw(arrays(np.float32, (years, pixels), elements=st.floats(min_value=-0.5, max_value=1.0, width=32)))
    value = draw(arrays(np.float32, (pixels,), elements=st.floats(min_value=-0.625, max_value=1.125, width=32)))
    if spread:
        assume(((history.max(axis=0) - history.min(axis=0)) > 0.05).all())
    return value, history


@given(case=vci_cases())
def test_vci_matches_the_reference(case):
    value, history = case
    got = vegetation.vci(value, history)
    for pixel in range(history.shape[1]):
        want = ref.vci(float(value[pixel]), history[:, pixel].tolist())
        assert float(got[pixel]) == pytest.approx(want, abs=1e-2)


@given(case=vci_cases())
def test_vci_is_a_percentage_between_0_and_100(case):
    value, history = case
    got = vegetation.vci(value, history)
    assert ((got >= 0) & (got <= 100)).all()


@given(case=vci_cases())
def test_the_lowest_value_ever_seen_scores_0_and_the_highest_scores_100(case):
    _, history = case
    assert np.allclose(vegetation.vci(history.min(axis=0), history), 0.0, atol=1e-3)
    assert np.allclose(vegetation.vci(history.max(axis=0), history), 100.0, atol=1e-3)


@given(case=vci_cases(), other=st.floats(min_value=-0.625, max_value=1.125, width=32))
def test_a_greener_value_never_scores_lower(case, other):
    value, history = case
    greener = np.maximum(value, np.float32(other))
    assert (vegetation.vci(greener, history) >= vegetation.vci(value, history) - 1e-4).all()


@given(case=vci_cases(), gain=st.floats(min_value=0.5, max_value=3.0), shift=st.floats(min_value=-1.0, max_value=1.0))
def test_vci_does_not_depend_on_the_scale_or_zero_of_the_index(case, gain, shift):
    """VCI places a value between the pixel's own lowest and highest, so rescaling the index (x -> gain x + shift) must not
    change it."""
    value, history = case
    a = vegetation.vci(value, history)
    b = vegetation.vci(value * np.float32(gain) + np.float32(shift), history * np.float32(gain) + np.float32(shift))
    assert np.allclose(a, b, atol=0.05)


@given(case=vci_cases(), extra=st.integers(min_value=1, max_value=4))
def test_years_with_no_value_are_left_out_of_the_lowest_and_highest(case, extra):
    value, history = case
    padded = np.concatenate([history, np.full((extra, history.shape[1]), np.nan, dtype=np.float32)])
    assert np.allclose(vegetation.vci(value, padded), vegetation.vci(value, history), equal_nan=True)


@given(level=st.floats(min_value=-0.5, max_value=1.0, width=32), years=st.integers(min_value=2, max_value=10))
def test_a_pixel_that_never_changed_has_no_vci(level, years):
    history = np.full((years, 1), level, dtype=np.float32)
    assert math.isnan(float(vegetation.vci(np.array([level], dtype=np.float32), history)[0]))


@given(case=vci_cases())
def test_a_missing_value_has_no_vci(case):
    _, history = case
    assert np.isnan(vegetation.vci(np.full(history.shape[1], np.nan, dtype=np.float32), history)).all()


# ----------------------------------------------------------------------------------------------------
# MAI
# ----------------------------------------------------------------------------------------------------

RAW_FLUX = st.one_of(st.integers(min_value=0, max_value=600), st.sampled_from([0, 32700, 32701, 32761, 32767, -1]))


@st.composite
def composite_sets(draw):
    composites = draw(st.integers(min_value=1, max_value=5))
    pixels = draw(st.integers(min_value=1, max_value=4))
    et = [draw(arrays(np.int32, (pixels,), elements=RAW_FLUX)) for _ in range(composites)]
    pet = [draw(arrays(np.int32, (pixels,), elements=RAW_FLUX)) for _ in range(composites)]
    weights = [draw(st.floats(min_value=0.125, max_value=1.0)) for _ in range(composites)]
    return et, pet, weights


def mai_by_hand(et, pet, weights, pixel):
    return ref.mai([int(e[pixel]) for e in et], [int(p[pixel]) for p in pet], weights)


@given(case=composite_sets())
def test_mai_matches_the_reference(case):
    et, pet, weights = case
    got = moisture.window_mai(et, pet, weights)
    for pixel in range(len(got)):
        want = mai_by_hand(et, pet, weights, pixel)
        assert (math.isnan(float(got[pixel])) and math.isnan(want)) or float(got[pixel]) == pytest.approx(want, rel=1e-9)


@given(case=composite_sets())
def test_the_window_et_and_pet_are_the_weighted_sums_in_millimetres(case):
    et, pet, weights = case
    et_sum, pet_sum = moisture.window_sums(et, pet, weights)
    for pixel in range(len(et_sum)):
        valid = not math.isnan(mai_by_hand(et, pet, weights, pixel))
        assert math.isnan(float(et_sum[pixel])) == (not valid) and math.isnan(float(pet_sum[pixel])) == (not valid)
        if valid:
            assert float(et_sum[pixel]) == pytest.approx(sum(w * int(e[pixel]) * 0.1 for e, w in zip(et, weights)))
            assert float(pet_sum[pixel]) == pytest.approx(sum(w * int(p[pixel]) * 0.1 for p, w in zip(pet, weights)))


@given(raw=st.integers(min_value=1, max_value=600), weights=st.lists(st.floats(min_value=0.125, max_value=1.0), min_size=1, max_size=5))
def test_when_the_plants_use_all_the_water_the_air_could_take_up_mai_is_100(raw, weights):
    et = [np.array([raw], dtype=np.int32) for _ in weights]
    assert float(moisture.window_mai(et, list(et), weights)[0]) == pytest.approx(100.0)


@given(case=composite_sets(), k=st.integers(min_value=2, max_value=5))
def test_mai_is_the_same_whichever_way_the_composites_are_ordered_and_doubling_et_doubles_it(case, k):
    et, pet, weights = case
    order = list(reversed(range(len(et))))
    a = moisture.window_mai(et, pet, weights)
    b = moisture.window_mai([et[i] for i in order], [pet[i] for i in order], [weights[i] for i in order])
    assert np.allclose(a, b, equal_nan=True)
    doubled = moisture.window_mai([e * 2 for e in et], pet, weights)
    ok = ~np.isnan(a) & ~np.isnan(doubled)
    assert np.allclose(doubled[ok], 2 * a[ok])


@given(pixels=st.integers(min_value=1, max_value=4), position=st.integers(min_value=0, max_value=2))
def test_one_missing_composite_gives_no_mai_for_the_whole_window(pixels, position):
    et = [np.full(pixels, 40, dtype=np.int32) for _ in range(3)]
    pet = [np.full(pixels, 80, dtype=np.int32) for _ in range(3)]
    et[position] = pet[position] = None
    assert np.isnan(moisture.window_mai(et, pet, [0.5, 1.0, 1.0])).all()


@given(raw=st.integers(min_value=0, max_value=32700))
def test_a_value_up_to_32700_is_data_and_anything_above_is_a_land_cover_code(raw):
    ok = moisture.window_mai([np.array([raw], dtype=np.int32)], [np.array([max(raw, 1)], dtype=np.int32)], [1.0])
    assert not np.isnan(ok).any()
    coded = moisture.window_mai([np.array([32701], dtype=np.int32)], [np.array([100], dtype=np.int32)], [1.0])
    assert np.isnan(coded).all()
