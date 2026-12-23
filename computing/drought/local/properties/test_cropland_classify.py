"""Properties of cropland.py (what counts as cropland, and how much was sown) and classify.py (the pixel's drought weeks).

Cropland comes from the LULC v4 class shares in each 500 m pixel: a pixel is cropland if kharif crops (classes 8, 10, 11) are
its largest land use in the normal years, and the area sown in a season is the kharif share compared with that normal. Then
`classify_arrays` brings the rain trigger, the three indicators, the onset and the cropland flag together into one label per
week and a summary of counts. Its properties are the ones that make the output trustworthy as a map: the counts always add
up to the season length, nothing outside cropland or outside the season is ever called drought, and worse evidence never
produces a milder map.
"""
import math

import numpy as np
import pytest
from hypothesis import assume, given, strategies as st
from hypothesis.extra.numpy import arrays

from computing.drought.local import classify, cropland, rules
from computing.drought.local.rainfall import WINDOW_STARTS

NAN = float("nan")
N_WINDOWS = len(WINDOW_STARTS)


# ----------------------------------------------------------------------------------------------------
# Land use classes
# ----------------------------------------------------------------------------------------------------

@given(values=arrays(np.int64, st.integers(1, 30), elements=st.integers(-5, 40)))
def test_land_use_numbers_1_to_12_are_kept_plantation_becomes_tree_and_all_else_is_zero(values):
    got = cropland.lulc_classes(values)
    for g, v in zip(got.tolist(), values.tolist()):
        want = 6 if v == 13 else (v if 1 <= v <= 12 else 0)
        assert g == want
    assert got.dtype == np.uint8


@given(values=arrays(np.float64, st.integers(1, 20), elements=st.one_of(st.floats(min_value=-3, max_value=20), st.just(NAN))))
def test_a_float_raster_is_rounded_first_and_missing_becomes_zero(values):
    got = cropland.lulc_classes(values)
    expected = cropland.lulc_classes(np.where(np.isnan(values), 0, np.rint(values)).astype(np.int64))
    assert got.tolist() == expected.tolist()
    assert (got[np.isnan(values)] == 0).all()


# ----------------------------------------------------------------------------------------------------
# Kharif share and the normal
# ----------------------------------------------------------------------------------------------------

@st.composite
def class_counts(draw):
    """(13, pixels): pixel counts per class (row 0 is 'no data', not a class)."""
    pixels = draw(st.integers(min_value=1, max_value=4))
    return draw(arrays(np.int64, (cropland.N_CLASSES + 1, pixels), elements=st.integers(min_value=0, max_value=100)))


@given(counts=class_counts())
def test_kharif_and_valid_count_the_kharif_classes_and_all_real_classes(counts):
    kharif, valid = cropland.kharif_and_valid(counts)
    assert kharif.tolist() == counts[[8, 10, 11]].sum(axis=0).tolist()
    assert valid.tolist() == counts[1:].sum(axis=0).tolist()          # class 0 (no data) is left out
    assert (kharif <= valid).all()


@st.composite
def mean_shares(draw):
    pixels = draw(st.integers(min_value=1, max_value=4))
    raw = draw(arrays(np.float64, (cropland.N_CLASSES + 1, pixels), elements=st.integers(min_value=0, max_value=20).map(float)))
    total = raw[1:].sum(axis=0)
    assume((total > 0).all())
    shares = raw / total
    shares[0] = 0
    return shares


@given(shares=mean_shares())
def test_a_pixel_is_cropland_when_kharif_is_positive_and_not_beaten_by_any_other_class(shares):
    kharif, crop, top_class, top_share = cropland.normal_from_mean_shares(shares)
    for pixel in range(shares.shape[1]):
        k = sum(shares[c, pixel] for c in cropland.KHARIF_CLASSES)
        others = {c: shares[c, pixel] for c in cropland.OTHER_CLASSES}
        best = max(others.values())
        assert float(kharif[pixel]) == pytest.approx(k)
        assert float(top_share[pixel]) == pytest.approx(best)
        assert others[int(top_class[pixel])] == pytest.approx(best)
        assert bool(crop[pixel]) == (k > 0 and k >= best)


@given(shares=mean_shares(), which=st.sampled_from(cropland.KHARIF_CLASSES), extra=st.floats(min_value=0.0, max_value=0.5))
def test_more_kharif_never_makes_a_cropland_pixel_stop_being_cropland(shares, which, extra):
    """Move some share from the biggest other class to a kharif class: if the pixel was cropland, it still is."""
    _, crop, top_class, top_share = cropland.normal_from_mean_shares(shares)
    moved = shares.copy()
    for pixel in range(shares.shape[1]):
        amount = min(extra, float(top_share[pixel]))
        moved[int(top_class[pixel]), pixel] -= amount
        moved[which, pixel] += amount
    _, crop_after, _, _ = cropland.normal_from_mean_shares(moved)
    assert (crop_after | ~crop).all()


@given(shares=mean_shares())
def test_a_pixel_with_no_kharif_is_never_cropland(shares):
    shares = shares.copy()
    shares[list(cropland.KHARIF_CLASSES)] = 0
    _, crop, _, _ = cropland.normal_from_mean_shares(shares)
    assert not crop.any()


# ----------------------------------------------------------------------------------------------------
# Area sown
# ----------------------------------------------------------------------------------------------------

@given(kharif=st.integers(0, 1000), valid=st.integers(0, 1000), normal=st.floats(min_value=0, max_value=1))
def test_area_sown_is_the_kharif_share_as_a_percent_of_the_normal_share(kharif, valid, normal):
    assume(kharif <= valid)
    got = float(cropland.area_sown_pct(np.array([kharif]), np.array([valid]), np.array([normal]))[0])
    if valid == 0 or normal <= 0:
        assert math.isnan(got)
    else:
        assert got == pytest.approx(kharif / valid / normal * 100)


@given(valid=st.integers(1, 1000), normal=st.floats(min_value=0.01, max_value=1))
def test_a_season_sown_exactly_as_much_as_the_normal_scores_100_and_nothing_sown_scores_0(valid, normal):
    share = np.array([normal])
    assert float(cropland.area_sown_pct(np.array([normal * valid]), np.array([valid]), share)[0]) == pytest.approx(100.0)
    assert float(cropland.area_sown_pct(np.array([0]), np.array([valid]), share)[0]) == 0.0


@given(valid=st.integers(1, 1000), kharif=st.tuples(st.integers(0, 1000), st.integers(0, 1000)), normal=st.floats(min_value=0.01, max_value=1))
def test_more_kharif_area_never_lowers_the_area_sown(valid, kharif, normal):
    low, high = sorted(min(k, valid) for k in kharif)
    a = cropland.area_sown_pct(np.array([low]), np.array([valid]), np.array([normal]))
    b = cropland.area_sown_pct(np.array([high]), np.array([valid]), np.array([normal]))
    assert float(a[0]) <= float(b[0])


@given(values=arrays(np.float64, st.integers(1, 10), elements=st.one_of(st.floats(min_value=-100, max_value=100000), st.just(NAN))),
       scale=st.sampled_from([1.0, 0.5, 10.0]))
def test_the_uint16_storage_clips_rounds_and_keeps_65535_for_missing(values, scale):
    got = cropland._uint16(values, scale)
    for g, v in zip(got.tolist(), values.tolist()):
        if math.isnan(v):
            assert g == 65535
        else:
            assert g == int(min(max(round(v * scale), 0), 65534)) or abs(g - min(max(v * scale, 0), 65534)) <= 0.5 + 1e-9
    assert got.dtype == np.uint16


def test_a_real_value_is_never_stored_as_the_missing_code():
    assert int(cropland._uint16([1e12])[0]) == 65534


# ----------------------------------------------------------------------------------------------------
# window_classes
# ----------------------------------------------------------------------------------------------------

@st.composite
def season_stacks(draw, pixels=3):
    """A season's evidence for a few pixels, exactly as classify_arrays receives it (shape (windows, 1, pixels))."""
    shape = (N_WINDOWS, 1, pixels)
    onset = draw(arrays(np.float64, (1, pixels), elements=st.one_of(st.integers(15, 45).map(float), st.just(NAN))))
    triggers = draw(arrays(np.float32, shape, elements=st.sampled_from([0.0, 1.0, np.float32(NAN)])))
    vci = draw(arrays(np.float32, shape, elements=st.sampled_from([0.0, 39.0, 40.0, 59.0, 60.0, 100.0, np.float32(NAN)])))
    mai = draw(arrays(np.float32, shape, elements=st.sampled_from([0.0, 50.0, 60.0, 75.0, 76.0, 150.0, np.float32(NAN)])))
    fallback = draw(arrays(np.float32, shape, elements=st.sampled_from([0.0, 1.0, np.float32(NAN)])))
    sown = draw(arrays(np.float64, (1, pixels), elements=st.sampled_from([0.0, 75.0, 80.0, 85.0, 100.0, NAN])))
    crop = draw(arrays(np.bool_, (1, pixels)))
    dry_total = draw(arrays(np.float32, (1, pixels), elements=st.sampled_from([0.0, 4.0, 8.0, np.float32(NAN)])))
    dry_longest = draw(arrays(np.float32, (1, pixels), elements=st.sampled_from([0.0, 4.0, 5.0, np.float32(NAN)])))
    return onset, triggers, vci, mai, sown, crop, fallback, dry_total, dry_longest


@given(stack=season_stacks())
def test_a_window_before_the_onset_week_is_never_in_drought(stack):
    onset, triggers, vci, mai, sown, *_ = stack
    classes = classify.window_classes(onset, triggers, vci, mai, sown)
    assert classes.shape == (N_WINDOWS, 1, onset.shape[1])
    for i, start in enumerate(WINDOW_STARTS):
        before = ~(start >= np.where(np.isnan(onset), np.inf, onset))
        assert (classes[i][before] == rules.NONE).all()


@given(stack=season_stacks())
def test_a_window_class_is_the_decision_rule_applied_to_the_windows_evidence(stack):
    onset, triggers, vci, mai, sown, *_ = stack
    classes = classify.window_classes(onset, triggers, vci, mai, sown)
    for i, start in enumerate(WINDOW_STARTS):
        for p in range(onset.shape[1]):
            started = (not math.isnan(onset[0, p])) and start >= onset[0, p]
            fired = started and float(np.nan_to_num(triggers[i, 0, p])) == 1
            want = int(rules.window_class(fired, rules.vci_class(float(vci[i, 0, p])), rules.mai_class(float(mai[i, 0, p])),
                                          rules.sown_class(float(sown[0, p]))))
            assert int(classes[i, 0, p]) == want


# ----------------------------------------------------------------------------------------------------
# classify_arrays
# ----------------------------------------------------------------------------------------------------

NAMES = {name: i for i, name in enumerate(classify.SUMMARY_NAMES)}
N_SEASON_WEEKS = len(classify.SEASON_WEEKS)


@given(stack=season_stacks())
def test_labels_cover_weeks_19_to_43_and_the_summary_has_one_band_per_name(stack):
    labels, summary = classify.classify_arrays(*stack)
    assert labels.shape == (N_SEASON_WEEKS, 1, stack[0].shape[1]) and summary.shape[0] == len(classify.SUMMARY_NAMES)
    assert labels.dtype == np.uint8 and summary.dtype == np.uint8
    assert N_SEASON_WEEKS == N_WINDOWS + 3


@given(stack=season_stacks())
def test_nothing_outside_cropland_or_outside_the_season_is_called_drought(stack):
    onset, _, _, _, _, crop, *_ = stack
    labels, _ = classify.classify_arrays(*stack)
    land = ~np.isnan(onset)
    for w, week in enumerate(classify.SEASON_WEEKS):
        in_season = land & (week >= np.where(land, onset, np.inf))
        assert (labels[w][~(in_season & crop)] == classify.UINT8_NODATA).all()
        assert (labels[w][in_season & crop] <= rules.SEVERE).all()


@given(stack=season_stacks())
def test_on_cropland_the_class_counts_add_up_to_the_season_length_from_the_onset_week(stack):
    onset, _, _, _, _, crop, *_ = stack
    _, summary = classify.classify_arrays(*stack)
    land = ~np.isnan(onset)
    first_week = np.where(land, onset, np.inf)
    season_len = np.array([(np.array(classify.SEASON_WEEKS) >= f).sum() if np.isfinite(f) else 0 for f in first_week.ravel()]).reshape(onset.shape)
    on_crop = crop & land
    parts = sum(summary[NAMES[n]].astype(int) for n in ("weeks_none", "weeks_mild", "weeks_moderate", "weeks_severe"))
    assert (parts[on_crop] == season_len[on_crop]).all()
    assert (summary[NAMES["season_weeks"]][land] == season_len[land]).all()


@given(stack=season_stacks())
def test_drought_weeks_are_only_given_on_cropland_and_nothing_is_given_outside_land(stack):
    onset, _, _, _, _, crop, *_ = stack
    _, summary = classify.classify_arrays(*stack)
    land = ~np.isnan(onset)
    for name in ("weeks_none", "weeks_mild", "weeks_moderate", "weeks_severe"):
        assert (summary[NAMES[name]][~crop] == classify.UINT8_NODATA).all()
    assert (summary[:, ~land] == classify.UINT8_NODATA).all()


@given(stack=season_stacks())
def test_with_no_rain_trigger_anywhere_the_whole_season_is_free_of_drought(stack):
    onset, triggers, vci, mai, sown, crop, fallback, dry_total, dry_longest = stack
    labels, summary = classify.classify_arrays(onset, np.zeros_like(triggers), vci, mai, sown, crop, fallback, dry_total, dry_longest)
    assert ((labels == rules.NONE) | (labels == classify.UINT8_NODATA)).all()
    land = ~np.isnan(onset)
    on_crop = crop & land
    assert (summary[NAMES["weeks_mild"]][on_crop] == 0).all() and (summary[NAMES["weeks_severe"]][on_crop] == 0).all()


@given(stack=season_stacks(), window=st.integers(0, N_WINDOWS - 1), pixel=st.integers(0, 2))
def test_a_worse_vegetation_or_moisture_reading_never_lowers_a_weeks_class(stack, window, pixel):
    onset, triggers, vci, mai, sown, crop, fallback, dry_total, dry_longest = stack
    worse_vci, worse_mai = vci.copy(), mai.copy()
    worse_vci[window, 0, pixel] = 0.0
    worse_mai[window, 0, pixel] = 0.0
    a, _ = classify.classify_arrays(onset, triggers, vci, mai, sown, crop, fallback, dry_total, dry_longest)
    b, _ = classify.classify_arrays(onset, triggers, worse_vci, worse_mai, sown, crop, fallback, dry_total, dry_longest)
    kept = a != classify.UINT8_NODATA
    assert (b[kept] >= a[kept]).all()


@given(stack=season_stacks())
def test_the_summary_carries_the_onset_the_dry_spells_the_cropland_flag_and_the_fallback_count(stack):
    onset, triggers, _, _, _, crop, fallback, dry_total, dry_longest = stack
    _, summary = classify.classify_arrays(*stack)
    land = ~np.isnan(onset)
    assert (summary[NAMES["dry_spell_weeks"]][land] == np.clip(np.nan_to_num(dry_total), 0, 255)[land]).all()
    assert (summary[NAMES["longest_dry_spell_weeks"]][land] == np.clip(np.nan_to_num(dry_longest), 0, 255)[land]).all()
    assert (summary[NAMES["onset_week"]][land] == onset[land]).all()
    assert (summary[NAMES["cropland"]][land] == crop[land]).all()
    used = np.zeros(onset.shape, int)
    for i, start in enumerate(WINDOW_STARTS):
        used += ((start >= np.where(land, onset, np.inf)) & (np.nan_to_num(fallback[i]) == 1))
    assert (summary[NAMES["windows_cloud_fallback"]][land & crop] == used[land & crop]).all()
