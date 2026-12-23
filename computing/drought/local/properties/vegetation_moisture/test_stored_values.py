"""What changes because the layers are stored as whole numbers.

The vegetation and moisture stages write VCI and MAI as 16-bit whole percents (store.to_int16, rounded), NDVI and NDWI x 10000,
and window ET and PET in 0.1 mm. classify and mws read the STORED values (store.read_bands), so the thresholds of the rule
(VCI < 40 / < 60; MAI <= 50 / <= 75) are applied to rounded numbers. Checked in a trial (rules.vci_class / rules.mai_class):

    exact  stored   VCI class (exact -> stored)     MAI class (exact -> stored)
    59.6   60       moderate -> normal              moderate -> moderate
    39.6   40       severe   -> moderate            severe   -> severe
    50.4   50       moderate -> moderate            moderate -> SEVERE
    75.4   75       normal   -> normal              normal   -> MODERATE

(classes: 0 normal, 1 moderate, 2 severe.) So within half a percent of a threshold, the class can come out one step different
from the unrounded value, in either direction. Decide, for each of these, whether to pin it as an example, write it as a
strict-xfail finding, or leave it as a question for the maintainers (the primer 2.8 states the thresholds as exact).
Start from: store.to_int16, rules.vci_class, rules.mai_class, oracle.stored_whole_number.
"""
import numpy as np
import pytest
from hypothesis import given, strategies as st

from computing.drought.local import rules
from computing.drought.local.properties.scaffold import to_write
from computing.drought.local.properties.vegetation_moisture import oracle, strategies as S
from computing.drought.local.store import INT16_NODATA, to_int16


@to_write
@given(value=st.floats(-50, 150), scale=st.sampled_from([1.0, 10.0, 10000.0]))
def test_SR1_the_stored_whole_number_is_the_value_rounded_within_range_and_missing_is_minus_32768(value, scale):
    """SR1. to_int16(value, scale) equals oracle.stored_whole_number(value, scale); NaN -> -32768; a real value is never -32768."""


@to_write
@given(value=st.floats(0, 100))
def test_SR2_a_vci_class_from_the_stored_percent_differs_from_the_exact_class_only_within_half_a_percent_of_a_threshold(value):
    """SR2. rules.vci_class(to_int16(value)) == rules.vci_class(value), unless value is within 0.5 of 40 or 60."""


@to_write
@given(value=st.floats(0, 150))
def test_SR3_the_same_for_mai_at_50_and_75(value):
    """SR3. rules.mai_class(to_int16(value)) == rules.mai_class(value), unless value is within 0.5 of 50 or 75."""


@to_write
@pytest.mark.parametrize("exact", [39.6, 59.6, 50.4, 75.4])
def test_SR4_pin_the_four_examples_in_the_table_above(exact):
    """SR4. Assert the (exact class, stored class) pairs in the module docstring, as pinned behaviour or as strict xfail
    findings (the exact class is what the primer's table says)."""


@to_write
@given(ndvi=st.integers(-16, 16).map(lambda n: n / 16))
def test_SR5_ndvi_and_ndwi_stored_times_10000_come_back_within_half_of_one_ten_thousandth(ndvi):
    """SR5. to_int16(x, 10000) / 10000 differs from x by at most 0.00005; and window ET/PET stored in 0.1 mm come back within
    0.05 mm unless they are above 3276.7 mm (the int16 limit), which a 28-day window does not reach."""
