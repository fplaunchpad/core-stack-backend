"""The building blocks of the aggregation (primer 2.9): group_mean, group_ratio, weighted_median, cell_mean.

mws.group_mean(groups, values, n): the mean of the values of each group 0..n-1, NaN skipped; NaN for a group with no value.
mws.group_ratio(groups, num, den, n): sum of num / sum of den per group over the members that have both; NaN where the sum of den is 0.
mws.weighted_median(groups, values, weights, n): per group the lowest value with at least half of the group's weight at or below it.
mws.cell_mean(weights, values): the mean over each MWS's pixels of values on the CHIRPS grid (bands, rows, cols); weights a sparse
(MWS, cells) matrix of pixels per cell; NaN skipped.
Start from: S.grouped_values() -> (groups, values with NaN, whole-number weights, n); oracle.group_mean / group_ratio / weighted_median
(plain-Python, from reference.py), oracle.cell_mean.
"""
import math

import numpy as np
import pytest
from hypothesis import given, strategies as st
from scipy import sparse

from computing.drought.local import mws
from computing.drought.local.properties.mws import oracle, strategies as S
from computing.drought.local.properties.scaffold import to_write


def same(got, want):
    got, want = np.asarray(got, dtype=float), np.asarray(want, dtype=float)
    return got.shape == want.shape and (np.isnan(got) == np.isnan(want)).all() and np.allclose(got[~np.isnan(got)], want[~np.isnan(want)])


# A written example, the third idea (the calculation over the MWS is the right one), at its smallest.
@given(case=S.grouped_values())
def test_AG1_the_mean_of_a_group_is_the_mean_of_its_values_with_missing_ones_skipped(case):
    """AG1. group_mean equals oracle.group_mean per group; NaN for a group with no value (or no member)."""
    groups, values, _, n = case
    assert same(mws.group_mean(groups, values, n), oracle.group_mean(groups.tolist(), values.tolist(), n))


@to_write
@given(case=S.grouped_values())
def test_AG2_a_groups_mean_lies_between_its_lowest_and_highest_value_and_ignores_other_groups(case):
    """AG2. min <= mean <= max of the group's non-NaN values; changing a value of another group never changes this group's mean."""


@to_write
@given(case=S.grouped_values())
def test_AG3_the_ratio_is_the_sum_of_the_numerators_over_the_sum_of_the_denominators_of_the_members_that_have_both(case):
    """AG3. group_ratio(groups, num, den, n) equals oracle.group_ratio; a member with only one of the two is left out of both sums; NaN where
    the denominators add to 0. Use num = values, den = values shifted (S.grouped_values twice, or weights as den)."""


@to_write
@given(case=S.grouped_values())
def test_AG4_a_ratio_of_sums_is_not_a_mean_of_ratios(case):
    """AG4. Pin the difference with an example: num [1, 9], den [1, 3] in one group: ratio of sums 10/4 = 2.5; mean of ratios (1 + 3)/2 = 2.
    group_ratio gives 2.5 (this is why the MWS's MAI and area sown are ratios of sums)."""


@to_write
@given(case=S.grouped_values())
def test_AG5_the_weighted_median_matches_the_oracle(case):
    """AG5. weighted_median equals oracle.weighted_median per group (whole-number weights; the first draft found a disagreement for fractional
    weights on exact ties, see test_aggregation_causality.py in the folder above)."""


@to_write
@given(case=S.grouped_values())
def test_AG6_the_weighted_median_is_one_of_the_values_and_does_not_depend_on_the_order(case):
    """AG6. The result is a value of the group (never an average of two); shuffling the items (groups, values, weights together) gives the same."""


@to_write
@given(case=S.grouped_values(), k=st.integers(2, 5))
def test_AG7_multiplying_all_the_weights_by_a_whole_number_does_not_change_the_median(case, k):
    """AG7. weighted_median(groups, values, k * weights, n) == weighted_median(groups, values, weights, n); equal weights give the lower median."""


@to_write
@given(case=S.grouped_values())
def test_AG8_a_group_of_equal_values_has_that_value_as_mean_and_median(case):
    """AG8. Replace a group's values by one number: mean = median = that number; a ratio of the same number over itself is 1."""


@to_write
@given(fields=S.cell_fields(), counts=st.lists(st.integers(0, 6), min_size=16, max_size=16))
def test_AG9_cell_mean_is_the_pixel_weighted_mean_of_the_cells_and_skips_missing_cells(fields, counts):
    """AG9. cell_mean(csr_matrix([counts]), field[None]) equals oracle.cell_mean(counts, field.ravel()); a cell of weight 0 has no
    influence; NaN cells are left out of the numerator and of the denominator; NaN where no cell has both a weight and a value."""
