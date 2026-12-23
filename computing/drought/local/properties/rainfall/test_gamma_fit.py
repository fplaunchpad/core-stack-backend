"""The gamma fit behind the SPI (primer 2.4; rainfall.gamma_fit).

gamma_fit(totals) fits, per pixel, the years of window totals (years, ...) with Thom's maximum-likelihood approximation: a = ln(mean) - mean(ln x) over the years with rain,
alpha = (1 + sqrt(1 + 4a/3)) / (4a), beta = mean / alpha; the zero share is the share of years with no rain. No fit (alpha and beta NaN, zero share still given) when
fewer than 3 years have rain, a year is missing (NaN), or the rainy years have no spread (a = 0).
Start from: S.window_totals_by_year(), S.gamma_samples(); oracle.gamma_fit (a plain restatement, one pixel at a time).
"""
import math

import numpy as np
import pytest
from hypothesis import given, settings, strategies as st

from computing.drought.local import rainfall as rf
from computing.drought.local.properties.rainfall import oracle, strategies as S
from computing.drought.local.properties.scaffold import to_write


# A written example, to set the pattern: the code and the plain restatement agree for every pixel.
@given(totals=S.window_totals_by_year())
def test_GF1_the_fit_matches_the_plain_restatement_for_every_pixel(totals):
    """GF1. For each pixel column of totals: rf.gamma_fit agrees with oracle.gamma_fit on alpha, beta (relative 1e-9, NaN where the oracle has NaN) and the zero share."""
    alpha, beta, zero = rf.gamma_fit(totals)
    for i in range(totals.shape[1]):
        a, b, z = oracle.gamma_fit(totals[:, i])
        assert float(zero[i]) == pytest.approx(z)
        if math.isnan(a):
            assert math.isnan(float(alpha[i])) and math.isnan(float(beta[i]))
        else:
            assert float(alpha[i]) == pytest.approx(a, rel=1e-9) and float(beta[i]) == pytest.approx(b, rel=1e-9)


@to_write
@given(totals=S.window_totals_by_year(with_zero=False))
def test_GF2_the_fitted_distribution_has_the_mean_of_the_rainy_years(totals):
    """GF2. alpha x beta == mean of the totals above 0 (the fit keeps the mean), where there is a fit."""


@to_write
@given(totals=S.window_totals_by_year(), factor=st.sampled_from([0.1, 2.0, 25.4]))
def test_GF3_measuring_rain_in_other_units_rescales_beta_and_leaves_alpha_and_the_zero_share(totals, factor):
    """GF3. gamma_fit(totals x factor): alpha unchanged, beta x factor, zero share unchanged (relative 1e-9)."""


@to_write
@given(totals=S.window_totals_by_year())
def test_GF4_fewer_than_three_years_with_rain_means_no_fit_and_the_zero_share_is_still_given(totals):
    """GF4. Keep only two nonzero years in a pixel: alpha and beta NaN, zero share == (years - 2) / years."""


@to_write
@given(totals=S.window_totals_by_year())
def test_GF5_a_missing_year_means_no_fit_for_that_pixel_and_no_other(totals):
    """GF5. Put NaN in one year of pixel 0: that pixel's alpha and beta are NaN; pixels 1.. are exactly as without it."""


@to_write
@given(sample=S.gamma_samples())
def test_GF6_a_large_sample_from_a_gamma_gives_back_nearly_its_parameters(sample):
    """GF6. With 30 years drawn from gamma(alpha, beta) (seeded) the fit is within the sampling error: |alpha_hat / alpha - 1| < 0.6 and |alpha_hat x beta_hat / (alpha x beta) - 1| < 0.4."""


@to_write
@given(totals=S.window_totals_by_year())
def test_GF7_the_years_can_be_put_in_any_order_and_pixels_do_not_depend_on_each_other(totals):
    """GF7. gamma_fit(totals[permutation]) == gamma_fit(totals); gamma_fit on one column alone gives the same numbers as in the stack."""


@to_write
def test_GF8_a_pixel_with_no_rain_at_all_has_no_fit_and_a_zero_share_of_one_without_a_warning():
    """GF8. All-zero totals: alpha, beta NaN, zero share 1.0; no RuntimeWarning leaks (the function silences them)."""


@to_write
def test_GF9_FINDING_a_history_of_nearly_identical_rainy_totals_gives_an_absurd_fit_instead_of_no_fit():
    """GF9. [first draft R8, a strict xfail there] rainy totals 0.1, 250.0, 250.0 ... or all equal to within rounding: a is tiny but positive, alpha ~ 1e15 and
    beta ~ 1e-13 instead of 'no fit'. State it as a strict xfail: alpha must be NaN (or below a sane bound, say 1e3) when the spread of ln(total) is below 1e-6."""
