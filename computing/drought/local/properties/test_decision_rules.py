"""Properties of rules.py: the drought decision rules of the Manual for Drought Management (updated to December 2020).

These functions are written to classify one pixel or a whole block in the same call, so every property here is checked
element by element against the one-pixel loops of `reference.py`, and then for the structure the rule is meant to have:
more drought evidence never gives a milder class, the order of the three indicators does not matter, and a window with no
rain trigger is never in drought.
"""
import math

import numpy as np
import pytest
from hypothesis import assume, given, strategies as st
from hypothesis.extra.numpy import arrays

from computing.drought.local import rules
from computing.drought.local.properties import reference as ref

NAN = float("nan")


def around(*thresholds):
    """Values just below, at and just above each threshold, plus NaN: where an off-by-one in `<` versus `<=` would show."""
    out = [NAN]
    for t in thresholds:
        out += [np.nextafter(t, -np.inf), t, np.nextafter(t, np.inf)]
    return st.sampled_from(out)


VCI_VALUES = st.one_of(st.floats(min_value=-20, max_value=140), around(40.0, 60.0))
MAI_VALUES = st.one_of(st.floats(min_value=-20, max_value=200), around(50.0, 75.0))
SOWN_VALUES = st.one_of(st.floats(min_value=-20, max_value=300), around(75.0, 85.0))
IMPACTS = st.integers(min_value=0, max_value=2)
WINDOW_CLASSES = st.integers(min_value=0, max_value=3)
LISTS = dict(min_size=1, max_size=12)


# ----------------------------------------------------------------------------------------------------
# The three impact indicators
# ----------------------------------------------------------------------------------------------------

@given(values=st.lists(VCI_VALUES, **LISTS))
def test_vci_class_matches_the_reference_at_and_around_the_thresholds(values):
    assert rules.vci_class(values).tolist() == [ref.vci_impact(v) for v in values]


@given(values=st.lists(MAI_VALUES, **LISTS))
def test_mai_class_matches_the_reference_at_and_around_the_thresholds(values):
    assert rules.mai_class(values).tolist() == [ref.mai_impact(v) for v in values]


@given(values=st.lists(SOWN_VALUES, **LISTS))
def test_sown_class_matches_the_reference_at_and_around_the_thresholds(values):
    assert rules.sown_class(values).tolist() == [ref.sown_impact(v) for v in values]


@pytest.mark.parametrize("classify, worse_when_lower", [(rules.vci_class, True), (rules.mai_class, True), (rules.sown_class, True)])
@given(values=st.lists(st.floats(min_value=-50, max_value=300), min_size=2, max_size=20))
def test_a_lower_value_is_never_a_milder_class(classify, worse_when_lower, values):
    """VCI, MAI and area sown are all 'low is bad': sorted from low to high, the class never goes down."""
    classes = classify(sorted(values))
    assert (np.diff(classes.astype(int)) <= 0).all()


@pytest.mark.parametrize("classify", [rules.vci_class, rules.mai_class, rules.sown_class])
def test_a_missing_value_counts_as_normal(classify):
    """Decided rule A (rules.py): with no data there is no evidence of drought, so the indicator is normal."""
    assert classify([NAN]).tolist() == [rules.NORMAL]


@pytest.mark.parametrize("classify", [rules.vci_class, rules.mai_class, rules.sown_class])
@given(values=st.lists(st.floats(min_value=-50, max_value=300), min_size=1, max_size=6))
def test_an_indicator_class_is_only_ever_normal_moderate_or_severe(classify, values):
    out = classify(values)
    assert out.dtype == np.uint8 and set(out.tolist()) <= {0, 1, 2}


@given(value=st.one_of(st.floats(min_value=-50, max_value=300), st.just(NAN)))
def test_the_classes_work_on_a_single_number_as_well_as_an_array(value):
    assert int(rules.vci_class(value)) == ref.vci_impact(value)
    assert int(rules.mai_class(value)) == ref.mai_impact(value)
    assert int(rules.sown_class(value)) == ref.sown_impact(value)


# ----------------------------------------------------------------------------------------------------
# The rain trigger
# ----------------------------------------------------------------------------------------------------

@given(rows=st.lists(st.tuples(st.booleans(), st.one_of(st.floats(-100, 200), around(-60.0)), st.one_of(st.floats(-5, 5), around(-1.5))),
                     **LISTS))
def test_the_rain_trigger_is_any_of_a_dry_spell_scanty_rain_or_a_low_spi(rows):
    dry_spell, deviation, index = (np.array(c) for c in zip(*rows))
    expected = [ref.rain_trigger(d, v, i) for d, v, i in rows]
    assert rules.rain_trigger(dry_spell, deviation, index).tolist() == expected


@given(deviation=st.floats(min_value=-100, max_value=200), index=st.floats(min_value=-5, max_value=5))
def test_a_dry_spell_alone_is_enough_and_no_other_value_can_take_the_trigger_away(deviation, index):
    assert bool(rules.rain_trigger(True, deviation, index)) is True
    assert bool(rules.rain_trigger(False, deviation, index)) == ref.rain_trigger(False, deviation, index)


def test_missing_rain_numbers_do_not_fire_the_trigger():
    assert bool(rules.rain_trigger(False, NAN, NAN)) is False


# ----------------------------------------------------------------------------------------------------
# The window class
# ----------------------------------------------------------------------------------------------------

@given(rows=st.lists(st.tuples(st.booleans(), IMPACTS, IMPACTS, IMPACTS), **LISTS))
def test_the_window_class_matches_the_reference_rule(rows):
    trigger, v, m, s = (np.array(c) for c in zip(*rows))
    expected = [ref.window_class(t, (a, b, c)) for t, a, b, c in rows]
    assert rules.window_class(trigger, v, m, s).tolist() == expected


@given(impacts=st.tuples(IMPACTS, IMPACTS, IMPACTS))
def test_without_a_rain_trigger_there_is_no_drought_whatever_the_impacts(impacts):
    assert int(rules.window_class(False, *impacts)) == rules.NONE


@given(impacts=st.tuples(IMPACTS, IMPACTS, IMPACTS))
def test_with_a_rain_trigger_there_is_always_at_least_mild_drought(impacts):
    assert int(rules.window_class(True, *impacts)) >= rules.MILD


@given(impacts=st.tuples(IMPACTS, IMPACTS, IMPACTS))
def test_the_order_of_the_three_indicators_does_not_matter(impacts):
    v, m, s = impacts
    expected = int(rules.window_class(True, v, m, s))
    for a, b, c in ((v, s, m), (m, v, s), (m, s, v), (s, v, m), (s, m, v)):
        assert int(rules.window_class(True, a, b, c)) == expected


@given(impacts=st.tuples(IMPACTS, IMPACTS, IMPACTS), which=st.integers(0, 2), trigger=st.booleans())
def test_worse_evidence_never_gives_a_milder_class(impacts, which, trigger):
    """Raise one indicator by one class: the window class stays the same or goes up."""
    assume(impacts[which] < 2)
    worse = list(impacts)
    worse[which] += 1
    assert int(rules.window_class(trigger, *worse)) >= int(rules.window_class(trigger, *impacts))


@given(impacts=st.tuples(IMPACTS, IMPACTS, IMPACTS))
def test_the_rain_trigger_only_ever_adds_drought(impacts):
    assert int(rules.window_class(True, *impacts)) >= int(rules.window_class(False, *impacts))


def test_severe_needs_two_severe_impacts_and_the_third_at_least_moderate():
    """The four cases that set it apart: S S S and S S M are severe; S S N is only moderate (the third indicator is normal);
    S M M is only moderate (just one is severe)."""
    sev, mod, nor = rules.IMPACT_SEVERE, rules.IMPACT_MODERATE, rules.NORMAL
    assert int(rules.window_class(True, sev, sev, sev)) == rules.SEVERE
    assert int(rules.window_class(True, sev, sev, mod)) == rules.SEVERE
    assert int(rules.window_class(True, sev, sev, nor)) == rules.MODERATE
    assert int(rules.window_class(True, sev, mod, mod)) == rules.MODERATE
    assert int(rules.window_class(True, sev, nor, nor)) == rules.MILD
    assert int(rules.window_class(True, nor, nor, nor)) == rules.MILD


# ----------------------------------------------------------------------------------------------------
# Weekly labels
# ----------------------------------------------------------------------------------------------------

@st.composite
def window_class_stacks(draw):
    """(windows, pixels) classes 0-3: up to 22 windows (a whole season) for a few pixels."""
    windows = draw(st.integers(min_value=1, max_value=22))
    pixels = draw(st.integers(min_value=1, max_value=4))
    return draw(arrays(np.uint8, (windows, pixels), elements=WINDOW_CLASSES))


@given(classes=window_class_stacks())
def test_each_week_takes_the_worst_class_of_the_windows_that_contain_it(classes):
    labels = rules.weekly_labels(classes)
    for pixel in range(classes.shape[1]):
        assert labels[:, pixel].tolist() == ref.weekly_labels(classes[:, pixel].tolist())


@given(classes=window_class_stacks())
def test_n_windows_label_n_plus_3_weeks_and_never_invent_a_class(classes):
    labels = rules.weekly_labels(classes)
    assert labels.shape == (classes.shape[0] + 3, classes.shape[1])
    assert (labels.max(axis=0) == classes.max(axis=0)).all()          # the worst week is as bad as the worst window
    assert (labels.min(axis=0) >= 0).all()


@given(classes=window_class_stacks())
def test_a_week_is_never_milder_than_any_window_that_contains_it(classes):
    labels = rules.weekly_labels(classes)
    for start in range(classes.shape[0]):
        assert (labels[start:start + 4] >= classes[start]).all()


@given(classes=window_class_stacks(), bump=st.integers(min_value=0, max_value=21))
def test_a_worse_window_never_makes_a_week_milder(classes, bump):
    start = bump % classes.shape[0]
    worse = classes.copy()
    worse[start] = np.minimum(worse[start] + 1, 3)
    assert (rules.weekly_labels(worse) >= rules.weekly_labels(classes)).all()


@given(windows=st.integers(min_value=1, max_value=22), cls=WINDOW_CLASSES)
def test_if_every_window_has_the_same_class_so_does_every_week(windows, cls):
    labels = rules.weekly_labels(np.full((windows, 1), cls, dtype=np.uint8))
    assert (labels == cls).all()


# ----------------------------------------------------------------------------------------------------
# Dry weeks and dry spells
# ----------------------------------------------------------------------------------------------------

WEEK_RAIN = st.one_of(st.floats(min_value=0, max_value=300), st.just(NAN))


@given(rows=st.lists(st.tuples(WEEK_RAIN, WEEK_RAIN), **LISTS))
def test_a_week_is_dry_when_its_rain_is_below_half_the_normal(rows):
    rain, normal = (np.array(c) for c in zip(*rows))
    assert rules.dry_weeks(rain, normal).tolist() == [ref.is_dry_week(r, n) for r, n in rows]


@given(half=st.integers(min_value=1, max_value=5000))
def test_exactly_half_the_normal_is_not_dry_but_anything_below_it_is(half):
    """On whole numbers, where 'half the normal' is exact: 50% is not 'less than 50%', a hair below it is. (For arbitrary
    float64 numbers the code's `normal * 50 / 100` can sit one rounding step above `normal / 2`, so rain exactly equal to
    half the normal is then counted dry. The weekly rasters are float32, where this was not seen in 200,000 random
    values, and it needs rain equal to half the normal to the last bit; see TESTS.README, Observations.)"""
    normal = 2.0 * half
    assert bool(rules.dry_weeks(float(half), normal)) is False
    assert bool(rules.dry_weeks(np.nextafter(float(half), 0), normal)) is True


@given(rain=st.floats(min_value=0, max_value=300), normal=st.floats(min_value=0, max_value=300), scale=st.floats(min_value=0.1, max_value=10))
def test_dryness_does_not_depend_on_the_unit_of_rain(rain, normal, scale):
    """Measuring rain and normal in other units (both times a positive number) leaves 'dry' as it was, up to the rounding
    of the multiplication; skip the cases that sit within a rounding error of the 50% line."""
    assume(abs(rain - normal * 0.5) > 1e-9 * max(normal, 1.0))
    assert bool(rules.dry_weeks(rain * scale, normal * scale)) == bool(rules.dry_weeks(rain, normal))


def test_a_week_with_no_normal_rain_is_never_dry():
    assert bool(rules.dry_weeks(0.0, 0.0)) is False


@given(dry=arrays(np.bool_, (4, 3)))
def test_a_window_is_a_dry_spell_only_when_all_four_of_its_weeks_are_dry(dry):
    assert rules.dry_spell_in_window(dry).tolist() == dry.all(axis=0).tolist()


@st.composite
def dry_sequences(draw):
    """(weeks, pixels) booleans: up to a season's 25 weeks, for a few pixels."""
    weeks = draw(st.integers(min_value=1, max_value=25))
    pixels = draw(st.integers(min_value=1, max_value=4))
    return draw(arrays(np.bool_, (weeks, pixels), elements=st.booleans()))


@given(dry=dry_sequences())
def test_weeks_in_dry_spells_and_the_longest_spell_match_the_reference(dry):
    total, longest = rules.dry_spell_weeks(dry), rules.longest_dry_spell(dry)
    for pixel in range(dry.shape[1]):
        column = dry[:, pixel].tolist()
        assert int(total[pixel]) == ref.dry_spell_total(column)
        assert int(longest[pixel]) == ref.longest_dry_spell(column)


@given(dry=dry_sequences())
def test_the_longest_spell_is_part_of_the_total_and_the_total_part_of_the_dry_weeks(dry):
    total, longest = rules.dry_spell_weeks(dry).astype(int), rules.longest_dry_spell(dry).astype(int)
    assert (longest <= total).all() and (total <= dry.sum(axis=0)).all()
    assert ((longest == 0) | (longest >= 4)).all()                    # a 'spell' is at least 4 weeks
    assert ((total == 0) == (longest == 0)).all()                     # a spell exists or it does not


@given(dry=dry_sequences())
def test_the_dry_spell_numbers_do_not_change_when_time_runs_backwards(dry):
    assert rules.dry_spell_weeks(dry[::-1]).tolist() == rules.dry_spell_weeks(dry).tolist()
    assert rules.longest_dry_spell(dry[::-1]).tolist() == rules.longest_dry_spell(dry).tolist()


@given(dry=dry_sequences())
def test_a_dry_week_that_ends_a_dry_spell_can_only_add_to_it(dry):
    """Make the first week of the season dry: a pixel's weeks in dry spells and its longest spell do not shrink."""
    wetter = dry.copy()
    wetter[0] = False
    assert (rules.dry_spell_weeks(dry).astype(int) >= rules.dry_spell_weeks(wetter).astype(int)).all()
    assert (rules.longest_dry_spell(dry).astype(int) >= rules.longest_dry_spell(wetter).astype(int)).all()


@given(length=st.integers(min_value=0, max_value=25))
def test_a_run_of_dry_weeks_is_a_spell_exactly_when_it_is_at_least_four_long(length):
    dry = np.zeros((25, 1), dtype=bool)
    dry[:length] = True
    assert int(rules.longest_dry_spell(dry)[0]) == (length if length >= 4 else 0)
    assert int(rules.dry_spell_weeks(dry)[0]) == (length if length >= 4 else 0)


# ----------------------------------------------------------------------------------------------------
# Season counts
# ----------------------------------------------------------------------------------------------------

@given(labels=arrays(np.uint8, st.tuples(st.integers(1, 25), st.integers(1, 3)), elements=WINDOW_CLASSES))
def test_the_weeks_of_each_class_add_up_to_the_weeks_of_the_season(labels):
    none, mild, moderate, severe = rules.season_counts(labels)
    assert (none.astype(int) + mild + moderate + severe == labels.shape[0]).all()
    assert (severe == (labels == 3).sum(axis=0)).all()
