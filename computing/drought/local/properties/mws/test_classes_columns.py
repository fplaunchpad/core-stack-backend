"""The classes of an MWS, its weekly labels, and the columns written (primer 2.9).

mws.mws_classes(rain, vci, mai, sown, has_crop): the 2020 rule on the MWS's own values, by classify.classify_arrays, as for a pixel:
weekly labels for weeks 19-43 and the summary (weeks of each class, season weeks, dry-spell weeks, ...).
mws.layer_columns: the season's columns (drought_labels, dryspell_length, freq_of_drought at thresholds 0-3, intensity, number_of_weeks_in_*,
kharif_cropped_sqkm, monsoon_onset, percent_of_area_cropped_kharif, total_weeks).
mws.window_columns: per window (the 20 LAYER_WINDOWS, 21 May to 1 October): weekly_label, dryspell, monthly_rainfall_deviation, rfdev_class, spi,
meteorological_drought, vci, et, pet, mai; empty (None) for a window that starts before the MWS's onset week, and for the class/indicator
columns where the MWS has no cropland.
Start from: S.indicator_cases() -> (onset_day, weekly, normal, spi, vci, mai, sown, has_crop) for mws.mws_rain / mws.mws_classes directly;
reference.window_class and reference.weekly_labels (one pixel) as the oracle for the rule.
"""
import math

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from computing.drought.local import mws, rules
from computing.drought.local.properties import reference
from computing.drought.local.properties.mws import oracle, strategies as S
from computing.drought.local.properties.scaffold import to_write

SLOW = settings(max_examples=30, deadline=None, suppress_health_check=list(HealthCheck))
SEASON = 2020


def classes_of(case):
    onset, weekly, normal, spi, vci, mai, sown, has_crop = case
    rain = mws.mws_rain(SEASON, onset, weekly, normal, spi)
    labels, summary = mws.mws_classes(rain, vci, mai, sown, has_crop)
    return rain, labels, summary


@to_write
@SLOW
@given(case=S.indicator_cases())
def test_CC1_the_class_of_each_week_is_the_2020_rule_applied_to_the_mws_values(case):
    """CC1. For each MWS with an onset and cropland: window class = reference.window_class(trigger, (VCI, MAI, area sown impacts)) for each window from
    the onset week; weekly label = reference.weekly_labels of those; missing indicators count as normal (decided rule A). Compare labels[:, j]
    for weeks from the onset week; weeks before it are 255 (no data)."""


@to_write
@SLOW
@given(case=S.indicator_cases())
def test_CC2_the_weeks_of_each_class_add_up_to_the_season_weeks(case):
    """CC2. weeks_none + weeks_mild + weeks_moderate + weeks_severe = season_weeks = weeks from the onset week to week 43 (43 - onset_week + 1);
    dry_spell_weeks and longest_dry_spell in the summary are those of the MWS rain; none of it for an MWS without onset or cropland."""


@to_write
@SLOW
@given(case=S.indicator_cases())
def test_CC3_a_missing_indicator_counts_as_normal_and_cannot_make_a_week_worse(case):
    """CC3. Replace an indicator's NaN by a normal value (VCI 80, MAI 100, area sown 100): the classes do not change. Replace by a severe value: they
    never improve."""


@to_write
def test_CC4_the_drought_labels_text_lists_the_weeks_from_the_onset_week_to_week_43():
    """CC4. drought_labels_<y> is '[c,c,...]' with one class per week from the onset week to 43 (no 255 in it); None without a class (no onset or
    no cropland). Its length equals total_weeks_<y>."""


@to_write
def test_CC5_the_frequency_at_a_threshold_counts_the_weeks_of_that_class_or_worse_and_the_intensity_is_their_mean_class():
    """CC5. freq_of_drought_<y>_at_threshold_k = weeks with class >= k (k = 0 .. 3): threshold 0 = total weeks, and non-increasing in k. Intensity
    at k = the mean class of those weeks, to 3 decimals; 0.0 when there are none (the code writes 0, not missing)."""


@to_write
def test_CC6_the_onset_date_is_written_without_zero_padding_and_matches_the_onset_day():
    """CC6. monsoon_onset_<y> is 'Y-M-D' (2020-6-18), the date of onset day of the year (leap years count 29 Feb); None without onset."""


@to_write
def test_CC7_only_the_twenty_windows_from_21_may_have_columns_and_they_are_named_by_their_start_date():
    """CC7. mws.LAYER_WINDOWS are weeks 21..40; each window column is <name>_<Y-M-D> of the window's first day (mws.window_date); weeks 19 and 20 have
    none; the same 20 dates every year apart from the leap-year shift. window_columns raises ValueError for an MWS with onset before week 21."""


@to_write
def test_CC8_a_window_that_starts_before_the_onset_week_is_empty_and_one_at_or_after_it_is_filled():
    """CC8. mws.counted_windows(onset_week): True from the onset week on, none for an MWS without onset; every window column of a not-counted
    window is None, even the rain ones. Counted-window columns are filled except where the MWS has no cropland (class and indicator columns)."""


@to_write
@pytest.mark.parametrize("deviation, expected", [(-18.99, "Normal rf"), (-19.0, "Normal rf"), (-19.01, "Deficit rf"), (-59.99, "Deficit rf"),
                                                 (-60.0, "Scanty rf"), (-100.0, "Scanty rf"), (0.0, "Normal rf"), (math.nan, None)])
def test_CC9_the_deviation_class_changes_at_minus_19_and_minus_60(deviation, expected):
    """CC9. mws.rfdev_class: -19 or above Normal rf, -60 or worse Scanty rf, between them Deficit rf, None where missing. Also that the scanty
    line is the same one the trigger uses (rules.SCANTY_DEVIATION)."""


@to_write
@SLOW
@given(case=S.indicator_cases())
def test_CC10_the_window_columns_repeat_the_values_the_classes_were_made_from(case):
    """CC10. meteorological_drought_<date> = the trigger, dryspell_<date> = the dry spell of the window, weekly_label_<date> = the label of the week
    starting that day: the columns agree with the numbers the classes used (run layer_columns/window_columns on the result of CC1's inputs)."""


@to_write
def test_CC11_missing_numbers_are_empty_cells_and_counts_are_whole_numbers():
    """CC11. Counts are Python ints, indicators floats, text where text; missing is None (not NaN, not 0) in every column type, including the
    'str' ones (drought_labels, rfdev_class, monsoon_onset)."""
