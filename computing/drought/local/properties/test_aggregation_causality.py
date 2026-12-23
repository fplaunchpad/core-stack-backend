"""Properties of mws.py: how pixel results become micro-watershed (MWS) results, and the causality summary.

A micro-watershed covers many 500 m pixels and several CHIRPS cells, so its rain, VCI, MAI and area sown are averages over
those, and its class is the same decision rule applied once more to the averaged numbers. The averaging helpers are checked
against plain loops; the pixel lookup is checked on polygons drawn on pixel edges, where the answer is known exactly; and
the drought-causality text (which combination of triggers and impacts caused the most drought windows) is checked for the
properties that make it usable as a label: it encodes every combination exactly once, it does not depend on the order the
windows came in, and it is only filled in for drought years.
"""
import datetime as dt
import json
import math

import numpy as np
import pytest
import scipy.sparse as sp
from hypothesis import assume, given, strategies as st
from hypothesis.extra.numpy import arrays
from rasterio.transform import from_origin
from shapely.geometry import box

from computing.drought.local import classify, mws, rules
from computing.drought.local.properties import reference as ref
from computing.drought.local.rainfall import WINDOW_STARTS
from computing.drought.local.weeks import week_of

NAN = float("nan")
N_WINDOWS = len(WINDOW_STARTS)
VALUES = st.one_of(st.integers(-20, 100).map(float), st.just(NAN))


def same(got, want):
    """Equal lists of floats, NaN equal to NaN, others to within rounding."""
    assert len(got) == len(want)
    for g, w in zip(got, want):
        assert (math.isnan(g) and math.isnan(w)) or g == pytest.approx(w, rel=1e-9, abs=1e-9)


@st.composite
def grouped(draw, with_second=False):
    n = draw(st.integers(min_value=1, max_value=6))
    size = draw(st.integers(min_value=0, max_value=30))
    groups = draw(arrays(np.int64, (size,), elements=st.integers(0, n - 1)))
    first = draw(arrays(np.float64, (size,), elements=VALUES))
    second = draw(arrays(np.float64, (size,), elements=st.one_of(st.integers(-3, 50).map(float), st.just(NAN)))) if with_second else None
    return n, groups, first, second


# ----------------------------------------------------------------------------------------------------
# Averaging helpers
# ----------------------------------------------------------------------------------------------------

@given(case=grouped())
def test_group_mean_matches_the_reference_and_leaves_empty_groups_missing(case):
    n, groups, values, _ = case
    same(mws.group_mean(groups, values, n).tolist(), ref.group_mean(groups.tolist(), values.tolist(), n))


@given(case=grouped(), shift=st.integers(-50, 50))
def test_the_mean_of_shifted_values_is_the_shifted_mean(case, shift):
    n, groups, values, _ = case
    a, b = mws.group_mean(groups, values, n), mws.group_mean(groups, values + shift, n)
    assert np.allclose(a + shift, b, equal_nan=True)


@given(case=grouped(), seed=st.integers(0, 1000))
def test_the_order_of_the_pixels_does_not_change_the_group_mean(case, seed):
    n, groups, values, _ = case
    order = np.random.default_rng(seed).permutation(len(groups))
    assert np.allclose(mws.group_mean(groups, values, n), mws.group_mean(groups[order], values[order], n), equal_nan=True)


@given(case=grouped(with_second=True))
def test_group_ratio_matches_the_reference(case):
    n, groups, num, den = case
    same(mws.group_ratio(groups, num, den, n).tolist(), ref.group_ratio(groups.tolist(), num.tolist(), den.tolist(), n))


@given(case=grouped(with_second=True), k=st.integers(2, 5))
def test_group_ratio_is_a_ratio_of_sums_so_it_is_the_same_when_every_member_is_repeated(case, k):
    n, groups, num, den = case
    a = mws.group_ratio(groups, num, den, n)
    b = mws.group_ratio(np.repeat(groups, k), np.repeat(num, k), np.repeat(den, k), n)
    assert np.allclose(a, b, equal_nan=True)


@given(case=grouped(with_second=True))
def test_a_pixel_missing_either_number_is_left_out_of_the_ratio_altogether(case):
    n, groups, num, den = case
    keep = ~np.isnan(num) & ~np.isnan(den)
    assert np.allclose(mws.group_ratio(groups, num, den, n), mws.group_ratio(groups[keep], num[keep], den[keep], n), equal_nan=True)


@given(case=grouped(with_second=True))
def test_the_weighted_median_matches_the_reference(case):
    n, groups, values, weights = case
    weights = np.where(np.isnan(weights), 1.0, np.abs(weights)) + 1.0                      # positive weights
    same(mws.weighted_median(groups, values, weights, n).tolist(), ref.weighted_median(groups.tolist(), values.tolist(), weights.tolist(), n))


@given(case=grouped(with_second=True))
def test_the_weighted_median_is_one_of_the_values_and_inside_their_range(case):
    n, groups, values, weights = case
    weights = np.where(np.isnan(weights), 1.0, np.abs(weights)) + 1.0
    median = mws.weighted_median(groups, values, weights, n)
    for g in range(n):
        members = values[(groups == g) & ~np.isnan(values)]
        if len(members):
            assert median[g] in members
        else:
            assert math.isnan(median[g])


@given(case=grouped(with_second=True), k=st.integers(min_value=2, max_value=20))
def test_scaling_every_weight_does_not_move_the_weighted_median(case, k):
    """The weights are pixel counts (whole numbers) in the stage, so they are whole numbers here. With fractional weights a
    group split exactly in half can round to just under half after the running total is taken across groups, and then the
    median is the upper value instead of the lower; see TESTS.README, Observations."""
    n, groups, values, weights = case
    weights = np.floor(np.where(np.isnan(weights), 1.0, np.abs(weights))) + 1.0
    a = mws.weighted_median(groups, values, weights, n)
    b = mws.weighted_median(groups, values, weights * k, n)
    assert np.allclose(a, b, equal_nan=True)


@given(values=st.lists(st.integers(-20, 100).map(float), min_size=1, max_size=15))
def test_with_equal_weights_the_weighted_median_is_the_lower_median(values):
    got = float(mws.weighted_median(np.zeros(len(values), dtype=np.int64), np.array(values), np.ones(len(values)), 1)[0])
    assert got == sorted(values)[(len(values) + 1) // 2 - 1]


# ----------------------------------------------------------------------------------------------------
# Mean over CHIRPS cells
# ----------------------------------------------------------------------------------------------------

@st.composite
def cell_cases(draw):
    bands = draw(st.integers(1, 3))
    rows, cols = draw(st.integers(1, 4)), draw(st.integers(1, 4))
    n_mws = draw(st.integers(1, 4))
    values = draw(arrays(np.float64, (bands, rows, cols), elements=VALUES))
    counts = draw(arrays(np.int64, (n_mws, rows * cols), elements=st.integers(0, 5)))
    return values, counts


@given(case=cell_cases())
def test_the_mws_mean_over_cells_is_the_pixel_count_weighted_mean_of_the_cells_that_have_a_value(case):
    values, counts = case
    got = mws.cell_mean(sp.csr_matrix(counts.astype(np.float64)), values)
    assert got.shape == (values.shape[0], counts.shape[0])
    flat = values.reshape(values.shape[0], -1)
    for b in range(flat.shape[0]):
        for m in range(counts.shape[0]):
            ok = ~np.isnan(flat[b])
            weight = counts[m][ok].sum()
            want = (counts[m][ok] * flat[b][ok]).sum() / weight if weight > 0 else NAN
            same([float(got[b, m])], [want])


# ----------------------------------------------------------------------------------------------------
# Which pixels belong to a micro-watershed
# ----------------------------------------------------------------------------------------------------

GRID = from_origin(0.0, 20.0, 1.0, 1.0)         # 1-unit pixels, 20 x 20, origin top left
SHAPE = (20, 20)


@given(r0=st.integers(0, 17), c0=st.integers(0, 17), h=st.integers(1, 3), w=st.integers(1, 3))
def test_a_polygon_on_pixel_edges_gets_exactly_the_pixels_inside_it(r0, c0, h, w):
    polygon = box(c0, 20 - (r0 + h), c0 + w, 20 - r0)
    indexes_mws, pixels = mws.mws_pixels([polygon], GRID, SHAPE)
    expected = sorted(r * SHAPE[1] + c for r in range(r0, r0 + h) for c in range(c0, c0 + w))
    assert sorted(pixels.tolist()) == expected
    assert (indexes_mws == 0).all()


@given(r=st.integers(0, 19), c=st.integers(0, 19), dx=st.sampled_from([0.1, 0.9]), dy=st.sampled_from([0.1, 0.2, 0.8]))
def test_a_polygon_smaller_than_a_pixel_that_misses_every_pixel_centre_gets_the_pixel_it_touches(r, c, dx, dy):
    """No pixel centre lies inside it, so it falls back to 'every pixel it touches': here, only the one it sits in."""
    x, y = c + dx, (20 - r - 1) + dy
    polygon = box(x - 0.05, y - 0.05, x + 0.05, y + 0.05)
    _, pixels = mws.mws_pixels([polygon], GRID, SHAPE)
    assert pixels.tolist() == [r * SHAPE[1] + c]


@given(boxes=st.lists(st.tuples(st.integers(0, 9), st.integers(0, 9)), min_size=1, max_size=5, unique=True))
def test_separate_polygons_each_get_their_own_pixels_and_no_pixel_is_in_two(boxes):
    polygons = [box(2 * c, 20 - 2 * r - 2, 2 * c + 2, 20 - 2 * r) for r, c in boxes]            # 2 x 2 pixel squares, disjoint
    indexes_mws, pixels = mws.mws_pixels(polygons, GRID, SHAPE)
    assert len(set(pixels.tolist())) == len(pixels) == 4 * len(boxes)
    assert (np.bincount(indexes_mws, minlength=len(boxes)) == 4).all()


def test_an_empty_polygon_or_one_outside_the_grid_gets_no_pixels():
    from shapely.geometry import Polygon
    _, pixels = mws.mws_pixels([Polygon(), box(100, 100, 101, 101)], GRID, SHAPE)
    assert len(pixels) == 0


# ----------------------------------------------------------------------------------------------------
# MWS rain
# ----------------------------------------------------------------------------------------------------

@st.composite
def mws_rain_cases(draw):
    n = draw(st.integers(1, 3))
    season = draw(st.integers(2017, 2030))
    onset_day = draw(arrays(np.float64, (n,), elements=st.one_of(st.integers(140, 200).map(float), st.just(NAN))))
    weekly = draw(arrays(np.float64, (52, n), elements=st.integers(0, 120).map(float)))
    normal = draw(arrays(np.float64, (52, n), elements=st.integers(0, 120).map(float)))
    spi = draw(arrays(np.float64, (N_WINDOWS, n), elements=st.one_of(st.floats(-4, 4), st.just(NAN))))
    return season, onset_day, weekly, normal, spi


@given(case=mws_rain_cases())
def test_the_onset_week_is_the_week_that_contains_the_onset_day(case):
    season, onset_day, weekly, normal, spi = case
    rain = mws.mws_rain(season, onset_day, weekly, normal, spi)
    for i, day in enumerate(onset_day.tolist()):
        if math.isnan(day):
            assert math.isnan(rain["onset_week"][i])
        else:
            assert rain["onset_week"][i] == week_of(dt.date(season, 1, 1) + dt.timedelta(days=int(day) - 1))


@given(case=mws_rain_cases())
def test_the_rain_trigger_is_exactly_the_three_parts_of_window_triggers_put_together(case):
    """`window_triggers` splits the trigger into its dry spell, scanty rain and SPI parts for the causality text: together
    they must say what `rain['triggers']` says, or the text would explain a trigger that did not fire."""
    rain = mws.mws_rain(*case)
    parts = mws.window_triggers(rain)
    assert parts.shape == (3, N_WINDOWS, rain["spi"].shape[1])
    assert (parts.any(axis=0) == rain["triggers"].astype(bool)).all()


@given(case=mws_rain_cases())
def test_mws_classes_gives_the_classification_the_raster_code_would_give_the_same_numbers(case):
    season, onset_day, weekly, normal, spi = case
    rain = mws.mws_rain(season, onset_day, weekly, normal, spi)
    n = len(onset_day)
    vci = np.full((N_WINDOWS, n), 30.0)
    mai = np.full((N_WINDOWS, n), 40.0)
    sown = np.full(n, 70.0)
    crop = np.ones(n, dtype=bool)
    labels, summary = mws.mws_classes(rain, vci, mai, sown, crop)
    want_labels, want_summary = classify.classify_arrays(
        rain["onset_week"][None], rain["triggers"][:, None], vci[:, None], mai[:, None], sown[None], crop[None],
        np.zeros_like(vci)[:, None], rain["dry_spell_weeks"][None], rain["longest_dry_spell"][None])
    assert labels.tolist() == want_labels[:, 0].tolist() and summary.tolist() == want_summary[:, 0].tolist()


# ----------------------------------------------------------------------------------------------------
# Rainfall deviation class, counted windows, window date
# ----------------------------------------------------------------------------------------------------

DEVIATIONS = st.one_of(st.floats(-100, 200), st.sampled_from([-60.0, -59.999, -60.001, -19.0, -18.999, -19.001, NAN]))


@given(deviation=st.lists(DEVIATIONS, min_size=1, max_size=12))
def test_the_deviation_class_follows_the_cut_offs_at_minus_19_and_minus_60(deviation):
    got = mws.rfdev_class(deviation).tolist()
    for g, d in zip(got, deviation):
        if math.isnan(d):
            assert g is None
        elif d <= -60:
            assert g == "Scanty rf"
        elif d >= -19:
            assert g == "Normal rf"
        else:
            assert g == "Deficit rf"


@given(deviation=st.floats(-100, 200))
def test_the_scanty_class_is_exactly_the_scanty_rain_trigger(deviation):
    """The class text and the trigger must agree: scanty rain <=> the deviation trigger of rules.rain_trigger."""
    scanty = mws.rfdev_class([deviation])[0] == "Scanty rf"
    assert scanty == bool(rules.rain_trigger(False, deviation, 0.0))


@given(onset=st.lists(st.one_of(st.integers(15, 45).map(float), st.just(NAN)), min_size=1, max_size=6))
def test_a_window_is_counted_when_it_starts_in_or_after_the_onset_week_and_never_without_an_onset(onset):
    counted = mws.counted_windows(np.array(onset))
    for j, week in enumerate(onset):
        for i, start in enumerate(WINDOW_STARTS):
            assert bool(counted[i, j]) == ((not math.isnan(week)) and start >= week)


@given(season=st.integers(2017, 2050), week=st.integers(10, 52))
def test_a_window_is_dated_by_the_first_day_of_its_first_week_without_leading_zeros(season, week):
    text = mws.window_date(season, week)
    year, month, day = (int(x) for x in text.split("-"))
    assert dt.date(year, month, day).isocalendar()[0] in (season, season - 1, season + 1) and year == season
    assert text == f"{year}-{month}-{day}"


# ----------------------------------------------------------------------------------------------------
# Causality
# ----------------------------------------------------------------------------------------------------

def encode(cls, bits, vci, mai, sown):
    code = cls * 8 + bits
    for impact in (vci, mai, sown):
        code = code * 3 + impact
    return code


CODES = st.tuples(st.integers(1, 3), st.integers(0, 7), st.integers(0, 2), st.integers(0, 2), st.integers(0, 2))


@given(parts=CODES)
def test_a_combination_code_gives_back_its_class_its_triggers_and_its_three_impacts(parts):
    cls, bits, vci, mai, sown = parts
    code = encode(*parts)
    assert mws.combination_class(code) == cls
    text = mws.combination_text(code)
    assert text.startswith(f"{mws.CLASS_NAMES[cls]}: ")
    for k, name in enumerate(mws.TRIGGER_NAMES):
        assert (name in text.split(";")[0]) == bool(bits & (1 << k))
    tail = text.split("; ")[1]
    assert tail == f"VCI {mws.IMPACT_CLASS_NAMES[vci]}, MAI {mws.IMPACT_CLASS_NAMES[mai]}, area sown {mws.IMPACT_CLASS_NAMES[sown]}"


def test_different_combinations_never_share_a_code_or_a_text():
    seen = {}
    for cls in (1, 2, 3):
        for bits in range(8):
            for v in range(3):
                for m in range(3):
                    for s in range(3):
                        code = encode(cls, bits, v, m, s)
                        assert 0 <= code < mws._CODES
                        assert code not in seen
                        seen[code] = mws.combination_text(code)
    assert len(set(seen.values())) == len(seen)


@given(entries=st.lists(st.tuples(CODES.map(lambda p: encode(*p)), st.integers(1, 30)), min_size=0, max_size=12, unique_by=lambda e: e[0]),
       seed=st.integers(0, 1000))
def test_the_top_combinations_do_not_depend_on_the_order_they_come_in_and_there_are_at_most_three(entries, seed):
    shuffled = list(entries)
    np.random.default_rng(seed).shuffle(shuffled)
    top = mws._top(entries)
    assert list(mws._top(shuffled).items()) == list(top.items())
    assert len(top) <= mws.CAUSALITY_TOP == 3
    counts = list(top.values())
    assert counts == sorted(counts, reverse=True)
    if entries:
        assert counts[0] == max(n for _, n in entries)
        assert sum(counts) <= sum(n for _, n in entries)


@given(entries=st.lists(st.tuples(CODES.map(lambda p: encode(*p)), st.integers(1, 30)), min_size=4, max_size=12, unique_by=lambda e: e[0]))
def test_nothing_left_out_of_the_top_three_is_more_frequent_than_something_kept(entries):
    top = mws._top(entries)
    kept = sorted(top.values())
    rest = sorted((n for c, n in entries if mws.combination_text(c) not in top), reverse=True)
    assert not rest or rest[0] <= kept[0]


@st.composite
def causality_inputs(draw):
    n = 3
    season = draw(st.integers(2017, 2030))
    onset_week = np.array([draw(st.integers(19, 25)) for _ in range(n)], dtype=float)
    deviation = draw(arrays(np.float64, (N_WINDOWS, n), elements=st.sampled_from([-80.0, -60.0, -30.0, 0.0, 20.0])))
    spi = draw(arrays(np.float64, (N_WINDOWS, n), elements=st.sampled_from([-2.0, -1.5, -1.0, 0.5])))
    dry_spell = draw(arrays(np.bool_, (N_WINDOWS, n)))
    triggers = rules.rain_trigger(dry_spell, deviation, spi)
    rain = {"onset_week": onset_week, "deviation": deviation, "spi": spi, "dry_spell": dry_spell, "triggers": triggers,
            "dry_spell_weeks": np.zeros(n), "longest_dry_spell": np.zeros(n)}
    vci = draw(arrays(np.float64, (N_WINDOWS, n), elements=st.sampled_from([10.0, 50.0, 90.0])))
    mai = draw(arrays(np.float64, (N_WINDOWS, n), elements=st.sampled_from([30.0, 70.0, 100.0])))
    sown = draw(arrays(np.float64, (n,), elements=st.sampled_from([60.0, 80.0, 100.0])))
    crop = np.ones(n, dtype=bool)
    return season, rain, vci, mai, sown, crop


@given(case=causality_inputs())
def test_causality_is_only_filled_in_for_drought_years_and_is_valid_json_of_at_most_three_entries(case):
    season, rain, vci, mai, sown, crop = case
    _, summary = mws.mws_classes(rain, vci, mai, sown, crop)
    columns = mws.causality_columns(season, rain, vci, mai, sown, summary)
    assert [c[0] for c in columns] == [f"severe_moderate_drought_causality_{season}", f"mild_drought_causality_{season}"]
    names = classify.SUMMARY_NAMES
    weeks = summary[names.index("weeks_moderate")].astype(int) + summary[names.index("weeks_severe")].astype(int)
    for _, kind, values in columns:
        assert kind == "str"
        for j, value in enumerate(values):
            if weeks[j] > mws.DROUGHT_YEAR_WEEKS:
                parsed = json.loads(value)
                assert len(parsed) <= 3 and all(isinstance(v, int) and v > 0 for v in parsed.values())
            else:
                assert value is None


@given(case=causality_inputs())
def test_the_counts_in_the_causality_text_never_exceed_the_windows_of_that_class(case):
    season, rain, vci, mai, sown, crop = case
    _, summary = mws.mws_classes(rain, vci, mai, sown, crop)
    classes = classify.window_classes(rain["onset_week"], rain["triggers"], vci, mai, sown)
    severe_moderate, mild = (c[2] for c in mws.causality_columns(season, rain, vci, mai, sown, summary))
    for j in range(classes.shape[1]):
        if severe_moderate[j] is not None:
            assert sum(json.loads(severe_moderate[j]).values()) <= int((classes[:, j] >= rules.MODERATE).sum())
            assert sum(json.loads(mild[j]).values()) <= int((classes[:, j] == rules.MILD).sum())
            for text in json.loads(severe_moderate[j]):
                assert text.split(":")[0] in ("moderate", "severe")
            for text in json.loads(mild[j]):
                assert text.split(":")[0] == "mild"


@pytest.mark.xfail(
    strict=True,
    reason="weighted_median takes a running total over all groups and subtracts the total before each group, so with "
           "fractional weights a group split exactly in half can come out a rounding error under half, and the upper value "
           "is chosen instead of the lower. The stage passes pixel counts (whole numbers), which are exact, so its results "
           "are not affected; this documents the limit of the function if it is ever given fractional weights.",
)
def test_fractional_weights_do_not_change_which_value_is_the_median():
    """Group 1 is two equal weights, so its lower value is the median, whatever the weights are. Group 0 before it only
    needs weights that are not exact in binary."""
    groups = np.array([0, 0, 1, 1])
    values = np.array([5.0, 6.0, 0.0, 1.0])
    assert mws.weighted_median(groups, values, np.array([3.3, 3.3, 0.1, 0.1]), 2).tolist() == [5.0, 0.0]


@given(parts=st.lists(CODES, min_size=4, max_size=10, unique=True), count=st.integers(1, 20))
def test_when_combinations_are_equally_frequent_the_worse_classes_are_the_ones_kept(parts, count):
    """Ties go to the worse class: if four combinations occur equally often and only three fit, a mild one is dropped
    before a moderate or a severe one."""
    entries = [(encode(*p), count) for p in parts]
    kept = mws._top(entries)
    kept_classes = sorted((mws.combination_class(c) for c, _ in entries if mws.combination_text(c) in kept), reverse=True)
    all_classes = sorted((mws.combination_class(c) for c, _ in entries), reverse=True)
    assert kept_classes == all_classes[:3]
