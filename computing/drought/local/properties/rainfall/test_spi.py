"""The SPI of a window total against its fit (primer 2.4; rainfall.spi).

spi(total, alpha, beta, zero_share) = the standard normal quantile of the probability of a total: zero_share for a total of 0, else zero_share + (1 - zero_share) x the gamma
cdf; the probability is held between 1e-6 and 1 - 1e-6, so the SPI lies between about -4.75 and +4.75. NaN where alpha is NaN (no fit) or the total is NaN. The stage
stores SPI x 100 (to_int16 with scale 100); the rain trigger fires below -1.5.
Start from: S.FITS (alpha, beta, zero share), S.TOTALS; oracle.spi, oracle.normal_quantile.
"""
import math

import numpy as np
import pytest
from hypothesis import given, settings, strategies as st
from scipy import stats

from computing.drought.local import rainfall as rf
from computing.drought.local.properties.rainfall import oracle, strategies as S
from computing.drought.local.properties.scaffold import to_write


# A written example, to set the pattern: the code agrees with the plain restatement.
@given(fit=S.FITS, total=S.TOTALS)
def test_SP1_the_spi_matches_the_plain_restatement(fit, total):
    """SP1. rf.spi(total, alpha, beta, zero) == oracle.spi(...) to 1e-9, including total 0 (zero share only) and probabilities clipped at 1e-6."""
    alpha, beta, zero = fit
    got = float(rf.spi(np.array([total]), np.array([alpha]), np.array([beta]), np.array([zero]))[0])
    assert got == pytest.approx(oracle.spi(total, alpha, beta, zero), abs=1e-9)


@to_write
@given(fit=S.FITS, a=S.TOTALS, b=S.TOTALS)
def test_SP2_more_rain_never_lowers_the_spi(fit, a, b):
    """SP2. a <= b implies spi(a) <= spi(b) (same fit)."""


@to_write
@given(fit=S.FITS, total=S.TOTALS, factor=st.sampled_from([0.1, 2.0, 25.4]))
def test_SP3_measuring_rain_in_other_units_does_not_change_the_spi(fit, total, factor):
    """SP3. spi(total x f, alpha, beta x f, zero) == spi(total, alpha, beta, zero) (the fit moves with the units)."""


@to_write
@given(fit=S.FITS, total=S.TOTALS)
def test_SP4_the_spi_stays_within_the_limits_of_the_clipped_probability(fit, total):
    """SP4. -4.7534 <= spi <= 4.7534 (ndtri(1e-6) and ndtri(1 - 1e-6)) wherever it is defined; a huge total gives the upper limit, a total of 0 with a zero share of 0 the lower."""


@to_write
@given(alpha=st.floats(0.3, 12.0), beta=st.floats(1.0, 120.0), p=st.sampled_from([0.01, 0.1, 0.25, 0.5, 0.9, 0.99]))
def test_SP5_with_no_dry_years_the_spi_of_the_p_quantile_of_the_fitted_distribution_is_the_normal_p_quantile(alpha, beta, p):
    """SP5. total = gamma.ppf(p, alpha, scale=beta), zero share 0: spi == norm.ppf(p) to 1e-6."""


@to_write
@given(alpha=st.floats(0.3, 12.0), beta=st.floats(1.0, 120.0), zero=st.sampled_from([0.1, 0.3, 0.5]))
def test_SP6_no_rain_scores_the_probability_of_a_dry_window_and_any_rain_scores_above_it(alpha, beta, zero):
    """SP6. spi(0) == norm.ppf(zero) (clipped); spi(tiny positive total) >= spi(0) (the point mass at zero sits below every positive total)."""


@to_write
@given(fit=S.FITS)
def test_SP7_a_missing_total_or_a_missing_fit_gives_no_spi_and_a_missing_spi_is_never_a_trigger(fit):
    """SP7. spi(NaN, ...) is NaN; spi(total, NaN, NaN, z) is NaN; rules.rain_trigger with that SPI (no dry spell, deviation fine) is False."""


@to_write
@given(fit=S.FITS, total=S.TOTALS)
def test_SP8_the_stored_value_is_the_spi_times_100_rounded_and_the_trigger_uses_the_unrounded_one():
    """SP8. [finding with the rounded storage, primer 2.8] to_int16(spi, 100) is stored; the trigger inside season_rain is computed from the unrounded SPI: an SPI of -1.5004 fires the
    trigger and is stored as -150, one of -1.4996 does not and is stored as -150 too: the same stored number, two trigger values. Pin it with two totals found by search."""


@to_write
def test_SP9_the_gamma_cdf_inside_spi_is_the_regularised_lower_incomplete_gamma_and_agrees_with_scipy_stats_gamma():
    """SP9. gammainc(alpha, total / beta) == stats.gamma.cdf(total, alpha, scale=beta) for a grid of values (the code uses scipy.special; the oracle uses scipy.stats)."""
