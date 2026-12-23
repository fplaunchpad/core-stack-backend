"""Properties of the rainfall evidence in rainfall.py: window totals, the deviation from normal, the SPI, and dry spells.

For each 4-week window the rainfall stage works out how much rain fell, how far that is from the normal for the same
window (the deviation, %), how unusual it is against a gamma distribution fitted to the same window in earlier years (the
SPI), and whether the window holds a dry spell. These are the three parts of the rain trigger (rules.rain_trigger), so a
small error here moves the onset of drought for every pixel.

The gamma fit and the SPI are compared with `reference.py`, which does the arithmetic one pixel at a time with the standard
library and `scipy.stats`, and then checked for what the definition of the SPI promises: it is a standardised quantile, so
it grows with the rain, does not depend on the unit rain is measured in, and gives back the normal quantile you started from.
"""
import math

import numpy as np
import pytest
from hypothesis import assume, given, strategies as st
from hypothesis.extra.numpy import arrays
from scipy import stats

from computing.drought.local import rainfall as rf
from computing.drought.local.config import rain_normal_years
from computing.drought.local.properties import reference as ref

NAN = float("nan")
RAIN = st.floats(min_value=0.0, max_value=500.0)
TOTALS = st.one_of(st.just(0.0), st.floats(min_value=0.05, max_value=500.0))      # a window total: dry, or measurable
YEARS_OF_TOTALS = st.lists(TOTALS, min_size=3, max_size=40)


def _one(x):
    return np.array([x], dtype=np.float64)


def deviation_pct(total, normal):
    """`rainfall.deviation_pct` on one number, the way the stage calls it (on arrays): it does not accept Python scalars."""
    return float(rf.deviation_pct(_one(total), _one(normal))[0])


def spi_of(total, alpha, beta, zero_share):
    """`rainfall.spi` on one number, wrapped in arrays for the same reason."""
    return float(rf.spi(_one(total), _one(alpha), _one(beta), _one(zero_share))[0])


def has_spread(totals):
    rainy = [t for t in totals if t > 0]
    return len(rainy) < 3 or max(rainy) > min(rainy) * 1.001


# ----------------------------------------------------------------------------------------------------
# Window totals, deviation, normal years
# ----------------------------------------------------------------------------------------------------

@given(weekly=arrays(np.float64, (52, 2), elements=RAIN))
def test_a_window_total_is_the_sum_of_its_four_weeks(weekly):
    totals = rf.window_totals(weekly)
    assert totals.shape == (len(rf.WINDOW_STARTS), 2)
    for i, start in enumerate(rf.WINDOW_STARTS):
        assert totals[i] == pytest.approx(weekly[start - 1:start + 3].sum(axis=0))


@given(weekly=arrays(np.float64, (52, 1), elements=RAIN), scale=st.floats(min_value=0.1, max_value=10))
def test_window_totals_scale_with_the_rain(weekly, scale):
    assert rf.window_totals(weekly * scale) == pytest.approx(rf.window_totals(weekly) * scale)


@given(history=arrays(np.float64, (5, 25, 1), elements=RAIN), start=st.integers(min_value=19, max_value=40))
def test_the_history_window_total_adds_the_same_four_weeks_of_every_past_year(history, start):
    out = rf.history_window_totals(history, start)
    assert out.shape == (5, 1)
    for year in range(5):
        assert out[year] == pytest.approx(history[year, start - 19:start - 19 + 4].sum(axis=0))


@given(normal=st.floats(min_value=0.1, max_value=500), total=st.floats(min_value=0, max_value=1000),
       scale=st.floats(min_value=0.1, max_value=10))
def test_the_deviation_is_the_percent_gap_to_the_normal(normal, total, scale):
    deviation = float(deviation_pct(total, normal))
    assert deviation == pytest.approx((total - normal) / normal * 100)
    assert deviation >= -100                                                    # there is no less rain than none
    assert float(deviation_pct(total * scale, normal * scale)) == pytest.approx(deviation, abs=1e-6)
    assert float(deviation_pct(normal, normal)) == 0.0
    assert float(deviation_pct(0.0, normal)) == -100.0


@given(total=st.floats(min_value=0, max_value=500), normal=st.sampled_from([0.0, -1.0]))
def test_there_is_no_deviation_where_the_normal_rain_is_zero(total, normal):
    assert math.isnan(float(deviation_pct(total, normal)))


@given(total_a=st.floats(min_value=0, max_value=500), total_b=st.floats(min_value=0, max_value=500), normal=st.floats(min_value=0.1, max_value=500))
def test_more_rain_never_gives_a_lower_deviation(total_a, total_b, normal):
    low, high = sorted((total_a, total_b))
    assert float(deviation_pct(low, normal)) <= float(deviation_pct(high, normal))


@given(season=st.integers(min_value=1982, max_value=2100))
def test_a_season_is_compared_with_the_years_before_it_never_with_itself(season):
    first, last = rain_normal_years(season)
    assert (first, last) == (1981, season - 1)
    assert last < season and first <= last


# ----------------------------------------------------------------------------------------------------
# The gamma fit
# ----------------------------------------------------------------------------------------------------

def fit_of(totals):
    return rf.gamma_fit(np.array(totals, dtype=np.float64).reshape(-1, 1))


@given(totals=YEARS_OF_TOTALS)
def test_the_gamma_fit_matches_the_reference(totals):
    assume(has_spread(totals))
    alpha, beta, zero_share = (float(x[0]) for x in fit_of(totals))
    want_alpha, want_beta, want_zero = ref.gamma_fit(totals)
    assert zero_share == pytest.approx(want_zero)
    assert (math.isnan(alpha) and math.isnan(want_alpha)) or alpha == pytest.approx(want_alpha, rel=1e-9)
    assert (math.isnan(beta) and math.isnan(want_beta)) or beta == pytest.approx(want_beta, rel=1e-9)


@given(totals=YEARS_OF_TOTALS)
def test_the_fitted_distribution_has_the_mean_of_the_rainy_years(totals):
    """alpha x beta is the gamma mean; the fit is built so that it equals the mean of the totals above zero."""
    assume(has_spread(totals))
    alpha, beta, _ = (float(x[0]) for x in fit_of(totals))
    rainy = [t for t in totals if t > 0]
    if len(rainy) >= 3:
        assert alpha > 0 and beta > 0
        assert alpha * beta == pytest.approx(sum(rainy) / len(rainy), rel=1e-9)


@given(totals=YEARS_OF_TOTALS, scale=st.floats(min_value=0.1, max_value=20))
def test_measuring_rain_in_another_unit_scales_beta_and_leaves_alpha_and_the_zero_share(totals, scale):
    """A gamma distribution is a 'scale family': multiply every rainfall by k and the shape alpha is unchanged while the
    scale beta is multiplied by k. The share of dry years is a count, so it does not move."""
    assume(has_spread(totals))
    a1, b1, z1 = (float(x[0]) for x in fit_of(totals))
    a2, b2, z2 = (float(x[0]) for x in fit_of([t * scale for t in totals]))
    assert z1 == z2
    if math.isnan(a1):
        assert math.isnan(a2)
    else:
        assert a2 == pytest.approx(a1, rel=1e-6) and b2 == pytest.approx(b1 * scale, rel=1e-6)


@given(rainy=st.lists(st.floats(min_value=0.05, max_value=500), min_size=0, max_size=2), dry=st.integers(min_value=0, max_value=20))
def test_with_fewer_than_three_rainy_years_there_is_no_fit(rainy, dry):
    totals = rainy + [0.0] * (dry + 3 - len(rainy))
    alpha, beta, zero_share = (float(x[0]) for x in fit_of(totals))
    assert math.isnan(alpha) and math.isnan(beta)
    assert zero_share == pytest.approx((len(totals) - len(rainy)) / len(totals))


@given(totals=YEARS_OF_TOTALS)
def test_a_missing_year_in_the_history_means_no_fit(totals):
    gappy = list(totals)
    gappy[0] = NAN
    alpha, beta, _ = (float(x[0]) for x in fit_of(gappy))
    assert math.isnan(alpha) and math.isnan(beta)


@pytest.mark.xfail(
    strict=True,
    reason="gamma_fit decides there is no fit with `~(a > 0)`, where a = log(mean) - mean(log(x)). When every rainy total is "
           "the same number, a is exactly 0 for some values (3.3, 17.0: NaN, as intended) but a tiny positive rounding error for "
           "others (0.1, 7.77, 250.0), which gives alpha ~ 1e15 and beta ~ 1e-16 instead of NaN. A fit this degenerate turns the "
           "SPI into a step at the mean. Needs 3+ rainy years with one identical total, so it is rare in real data.",
)
@pytest.mark.parametrize("value", [0.1, 7.77, 250.0])
def test_a_history_of_identical_rainy_totals_has_no_fit(value):
    alpha, beta, _ = (float(x[0]) for x in fit_of([value] * 10))
    assert math.isnan(alpha) and math.isnan(beta)


# ----------------------------------------------------------------------------------------------------
# The SPI
# ----------------------------------------------------------------------------------------------------

FIT = st.tuples(st.floats(min_value=0.5, max_value=20), st.floats(min_value=0.5, max_value=100),
                st.floats(min_value=0, max_value=0.6))        # alpha, beta, share of dry years
SPI_LIMIT = float(stats.norm.ppf(1 - 1e-6))                    # the probability is kept 1e-6 from 0 and 1


@given(total=st.floats(min_value=0, max_value=2000), fit=FIT)
def test_the_spi_matches_the_reference(total, fit):
    alpha, beta, zero_share = fit
    assert float(spi_of(total, alpha, beta, zero_share)) == pytest.approx(ref.spi(total, alpha, beta, zero_share), abs=1e-7)


@given(totals=st.tuples(st.floats(min_value=0, max_value=2000), st.floats(min_value=0, max_value=2000)), fit=FIT)
def test_more_rain_never_lowers_the_spi(totals, fit):
    low, high = sorted(totals)
    assert float(spi_of(low, *fit)) <= float(spi_of(high, *fit)) + 1e-12


@given(total=st.floats(min_value=0, max_value=1e6), fit=FIT)
def test_the_spi_stays_within_the_limits_of_the_clipped_probability(total, fit):
    assert -SPI_LIMIT - 1e-9 <= float(spi_of(total, *fit)) <= SPI_LIMIT + 1e-9


@given(p=st.floats(min_value=0.001, max_value=0.999), alpha=st.floats(min_value=0.5, max_value=20), beta=st.floats(min_value=0.5, max_value=100))
def test_the_spi_of_the_p_quantile_of_the_fitted_distribution_is_the_normal_p_quantile(p, alpha, beta):
    """With no dry years in the history, the rain that is exceeded as often as the p-quantile of the fitted gamma must score
    exactly the standard normal p-quantile: that is what 'standardised' means."""
    total = float(stats.gamma.ppf(p, a=alpha, scale=beta))
    assume(total > 0)
    assert float(spi_of(total, alpha, beta, 0.0)) == pytest.approx(float(stats.norm.ppf(p)), abs=1e-5)


@given(total=st.floats(min_value=0.05, max_value=500), fit=FIT, scale=st.floats(min_value=0.1, max_value=20))
def test_the_spi_does_not_depend_on_the_unit_rain_is_measured_in(total, fit, scale):
    alpha, beta, zero_share = fit
    assert float(spi_of(total * scale, alpha, beta * scale, zero_share)) == pytest.approx(float(spi_of(total, alpha, beta, zero_share)), abs=1e-6)


@given(fit=FIT)
def test_no_rain_scores_the_probability_of_a_dry_window(fit):
    alpha, beta, zero_share = fit
    assert float(spi_of(0.0, alpha, beta, zero_share)) == pytest.approx(float(stats.norm.ppf(min(max(zero_share, 1e-6), 1 - 1e-6))), abs=1e-9)


@given(total=st.floats(min_value=0, max_value=500))
def test_a_missing_total_or_a_missing_fit_gives_no_spi(total):
    assert math.isnan(float(spi_of(NAN, 2.0, 10.0, 0.1)))
    assert math.isnan(float(spi_of(total, NAN, NAN, 0.1)))


# ----------------------------------------------------------------------------------------------------
# Dry spells over the season
# ----------------------------------------------------------------------------------------------------

@st.composite
def dry_year(draw):
    """(52 weeks x 2 pixels) of dry flags, and each pixel's onset week: 15-45, or none (inf)."""
    dry = draw(arrays(np.bool_, (52, 2), elements=st.booleans()))
    onset = np.array([draw(st.one_of(st.integers(min_value=15, max_value=45), st.just(float("inf")))) for _ in range(2)], dtype=float)
    return dry, onset


@given(case=dry_year())
def test_dry_spells_count_only_weeks_19_to_43_from_the_onset_week_on(case):
    dry, onset = case
    total, longest = rf.season_dry_spells(dry, onset)
    for pixel in range(2):
        season = [bool(dry[w - 1, pixel]) and w >= onset[pixel] for w in range(19, 44)]
        assert int(total[pixel]) == ref.dry_spell_total(season)
        assert int(longest[pixel]) == ref.longest_dry_spell(season)


@given(case=dry_year(), noise=arrays(np.bool_, (52, 2), elements=st.booleans()))
def test_dry_weeks_before_the_onset_or_outside_the_season_change_nothing(case, noise):
    dry, onset = case
    changed = dry.copy()
    for pixel in range(2):
        for week in range(1, 53):
            if week < 19 or week > 43 or week < onset[pixel]:
                changed[week - 1, pixel] = noise[week - 1, pixel]
    assert [x.tolist() for x in rf.season_dry_spells(changed, onset)] == [x.tolist() for x in rf.season_dry_spells(dry, onset)]


@given(dry=arrays(np.bool_, (52, 3), elements=st.booleans()))
def test_a_cell_with_no_onset_has_no_dry_spell(dry):
    total, longest = rf.season_dry_spells(dry, np.full(3, np.inf))
    assert (total == 0).all() and (longest == 0).all()
