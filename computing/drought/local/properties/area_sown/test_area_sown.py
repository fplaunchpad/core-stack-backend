"""Area sown: this season's kharif share as a percent of the normal share (primer 2.7).

cropland.area_sown_pct(kharif, valid, normal_share) = (kharif / valid) / normal x 100 per pixel, where kharif and valid are the
season's counts of kharif cells (classes 8, 10, 11) and valid cells (classes 1-12); NaN (missing) where there are no valid cells
or the normal is not above 0 (a normal of 0, or a missing normal). Exact value here; what is stored is in test_stored_and_fresh.py.
Start from: S.sown_cases() gives (kharif, valid, normal) with kharif <= valid and the normal 0, missing, the pixel's own share, or
positive; oracle.area_sown is the exact restatement (a Fraction, or NaN).
"""
import numpy as np
import pytest
from hypothesis import given, strategies as st

from computing.drought.local import cropland, rules
from computing.drought.local.properties.area_sown import oracle, strategies as S
from computing.drought.local.properties.scaffold import to_write


def sown(case):
    kharif, valid, normal = case
    return cropland.area_sown_pct(kharif.astype(np.float64), valid.astype(np.float64), normal)


# Two written examples, to set the pattern (the first two properties proposed for area sown).
@given(case=S.sown_cases())
def test_AS1_where_the_normal_is_above_zero_there_is_no_area_sown_only_if_no_valid_cell_is_kharif(case):
    """AS1. Normal above 0 and some valid cells: area sown is 0 exactly when the kharif count is 0 (every valid cell is non-kharif);
    one kharif cell is enough to make it positive. (Without valid cells it is missing, not 0: see AS3. On the stored layer a
    tiny positive value is stored as 0, so only 'no kharif -> stored 0' survives: test_stored_and_fresh.py.)"""
    kharif, valid, normal = case
    result = sown(case)
    defined = (valid > 0) & (normal > 0)
    assert ((result[defined] == 0) == (kharif[defined] == 0)).all()
    assert (result[defined & (kharif > 0)] > 0).all()


@given(case=S.sown_cases())
def test_AS2_where_the_normal_is_zero_or_missing_area_sown_is_missing_whatever_this_seasons_kharif_share_is(case):
    """AS2. Normal 0 (never kharif land in 2017-2024) or missing: area sown is NaN, not 0, even with kharif cells this season. Missing
    counts as normal in the rule (decided rule A), so such a pixel is never flagged. (The proposed 'normal 0 -> area sown 0'
    does not hold: the code only divides where the normal is above 0.)"""
    kharif, valid, normal = case
    result = sown(case)
    undefined = ~(normal > 0)
    assert np.isnan(result[undefined]).all()
    assert rules.sown_class(result[undefined]).tolist() == [0] * int(undefined.sum())          # class 0: normal (missing counts as normal)


@to_write
@given(case=S.sown_cases())
def test_AS3_no_valid_cells_means_missing(case):
    """AS3. valid == 0 (no cell of classes 1-12 in the pixel): NaN for any normal; also NaN for a missing normal."""


@to_write
@given(case=S.sown_cases())
def test_AS4_area_sown_matches_the_exact_formula(case):
    """AS4. Per pixel: equals oracle.area_sown (approx 1e-9 relative; NaN exactly where the oracle says NaN)."""


@to_write
@given(kharif=st.integers(1, 1024), valid=st.sampled_from([1024, 2048]))
def test_AS5_a_season_that_matches_the_normal_scores_100(kharif, valid):
    """AS5. normal = kharif / valid (computed the same way): area sown == 100. Only where the share is above 0 (a share of 0 against
    a normal of 0 is missing, AS2)."""


@to_write
@given(case=S.sown_cases(), k=st.integers(2, 4))
def test_AS6_doubling_the_kharif_cells_doubles_area_sown(case, k):
    """AS6. Where defined, with valid and the normal fixed and kharif <= valid / k: area sown(k * kharif) = k * area sown(kharif)."""


@to_write
@given(case=S.sown_cases(), k=st.integers(2, 5))
def test_AS7_counting_every_cell_k_times_does_not_change_area_sown(case, k):
    """AS7. Multiply kharif and valid by k: the same area sown (a share does not depend on how many cells make up the pixel)."""


@to_write
@given(case=S.sown_cases())
def test_AS8_area_sown_is_never_negative_and_is_not_capped_at_100(case):
    """AS8. Defined results are >= 0; a kharif share above the normal gives more than 100; the largest possible is 100 / normal (all
    cells kharif). Nothing clips it to 100 (the stored layer is clipped at 65534: SU2)."""


@to_write
@given(case=S.sown_cases(), more=st.integers(1, 16))
def test_AS9_more_kharif_never_lowers_area_sown_and_a_higher_normal_never_raises_it(case, more):
    """AS9. Add cells to the kharif count (up to valid): area sown does not fall. Raise the normal: it does not rise."""


@to_write
@given(case=S.sown_cases())
def test_AS10_a_pixel_does_not_depend_on_the_pixels_around_it(case):
    """AS10. Reverse (or shuffle) the pixels of all three arrays together: the result is reversed (or shuffled) the same way; the shape is
    kept and nothing is raised for a zero or missing normal or zero valid cells (the division is guarded)."""


@to_write
@given(case=S.sown_cases())
def test_AS11_the_rule_reads_area_sown_with_75_and_85_as_the_limits(case):
    """AS11. rules.sown_class on the result: 75 or less severe, above 75 to below 85 moderate, 85 and above normal, missing normal. Use
    results that are exactly 75 and 85 (kharif share = 3/4 and 17/20 of the normal) to pin the lines (inclusive at 75, exclusive at 85)."""


@to_write
def test_AS12_the_code_does_not_check_that_kharif_is_at_most_valid():
    """AS12. Observation: kharif > valid (which kharif_and_valid can never produce) is not rejected; the share is then above 1. Pin as an
    example only if you want to record that area_sown_pct trusts its inputs."""
