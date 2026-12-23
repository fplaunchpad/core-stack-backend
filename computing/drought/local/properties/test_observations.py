"""Behaviours that follow from the code as written, pinned so that a change to them is noticed and decided on purpose.

None of these is a failing test or a confirmed bug. Each is a place where what the code does is easy to misread (and where
the primer asks the maintainers a question), so the test states it in an example. If one of these fails after a change, the
change altered how drought is called: check it is meant, then update the test and the primer together.
"""
import datetime as dt

import numpy as np

from computing.drought.local import classify, mws, onset, rules
from computing.drought.local.rainfall import WINDOW_STARTS

NAN = float("nan")


def test_a_missing_indicator_can_stop_a_window_being_severe():
    """Decided rule A: missing counts as normal. Two severe indicators and one missing is therefore moderate, not severe."""
    severe = rules.IMPACT_SEVERE
    missing = int(rules.vci_class(NAN))
    assert missing == rules.NORMAL
    assert int(rules.window_class(True, severe, severe, missing)) == rules.MODERATE


def test_the_kerala_date_only_tests_the_second_day_of_the_pair_against_22_may():
    """So a wet 21 May followed by a wet 22 May qualifies, and the Kerala date is 22 May."""
    year = 2021
    days = onset.onset_days(year)
    rain = np.zeros((len(days), 12))
    first = days.index(dt.date(year, 5, 21))
    rain[first:first + 2, :8] = 20.0
    assert onset.kerala_date(rain, days) == dt.date(year, 5, 22).timetuple().tm_yday


def test_a_cell_with_no_rain_test_is_marked_as_such_even_where_a_pair_would_have_been_found():
    area = np.full((10, 1), 50.0, dtype=np.float32)
    _, source = onset.first_pair(area, 140, np.array([NAN], dtype=np.float32), np.array([141.0]))
    assert int(source[0]) == onset.SOURCE_NO_RAIN_TEST


def test_a_season_whose_onset_is_after_week_40_has_no_drought_whatever_the_evidence():
    """Windows are 4 weeks and the season ends in week 43, so the last window starts in week 40. A cell with onset in week
    41, 42 or 43 has no window at all: its weeks are labelled, and all are 'none'."""
    shape = (N := len(WINDOW_STARTS), 1, 1)
    worst = dict(triggers=np.ones(shape, np.float32), vci=np.zeros(shape, np.float32), mai=np.zeros(shape, np.float32))
    labels, summary = classify.classify_arrays(np.array([[41.0]]), sown=np.array([[0.0]]), crop=np.array([[True]]),
                                               fallback=np.zeros(shape, np.float32), dry_total=np.array([[0.0]]),
                                               dry_longest=np.array([[0.0]]), **worst)
    assert labels[:, 0, 0].tolist() == [255] * (41 - 19) + [rules.NONE] * 3
    names = classify.SUMMARY_NAMES
    assert int(summary[names.index("weeks_none"), 0, 0]) == 3 and int(summary[names.index("weeks_severe"), 0, 0]) == 0


def test_weeks_before_the_onset_are_no_data_in_the_labels_but_not_counted_as_none_in_the_summary():
    shape = (len(WINDOW_STARTS), 1, 1)
    labels, summary = classify.classify_arrays(np.array([[25.0]]), np.zeros(shape, np.float32), np.full(shape, 80, np.float32),
                                               np.full(shape, 100, np.float32), np.array([[100.0]]), np.array([[True]]),
                                               np.zeros(shape, np.float32), np.array([[0.0]]), np.array([[0.0]]))
    assert (labels[:25 - 19, 0, 0] == 255).all() and (labels[25 - 19:, 0, 0] == rules.NONE).all()
    assert int(summary[classify.SUMMARY_NAMES.index("weeks_none"), 0, 0]) == 43 - 25 + 1


def test_the_micro_watershed_layer_never_reports_cloud_fallback_windows():
    n = 2
    rain = {"onset_week": np.full(n, 22.0), "triggers": np.ones((len(WINDOW_STARTS), n), dtype=bool),
            "dry_spell_weeks": np.zeros(n), "longest_dry_spell": np.zeros(n)}
    _, summary = mws.mws_classes(rain, np.zeros((len(WINDOW_STARTS), n)), np.zeros((len(WINDOW_STARTS), n)),
                                 np.full(n, 50.0), np.ones(n, dtype=bool))
    assert (summary[classify.SUMMARY_NAMES.index("windows_cloud_fallback")] == 0).all()
