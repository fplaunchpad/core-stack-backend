"""The normal: the average kharif share of 2017-2024, and the cropland mask (primer 2.7).

cropland.normal_from_mean_shares(mean_shares) -> (kharif share, cropland, top other class, its share). mean_shares (13, ...):
each class's share of the valid cells, averaged over the normal years. kharif share = classes 8 + 10 + 11; the largest of the other
classes (1-7, 9, 12) gives top class and top share (the first, lowest class on a tie); cropland where kharif is above 0 and at
least the top share.
The averaging itself (share_sum / share_years over SOWN_NORMAL_YEARS) is inside cropland.run, which needs the whole stage: the
NM6-NM8 stubs say what to check and the world to build for it.
Start from: S.mean_shares(), oracle.cropland_normal.
"""
import numpy as np
import pytest
from hypothesis import given, strategies as st

from computing.drought.local import cropland
from computing.drought.local.properties.area_sown import oracle, strategies as S
from computing.drought.local.properties.scaffold import to_write


@to_write
@given(shares=S.mean_shares())
def test_NM1_the_normal_matches_the_oracle_pixel_by_pixel(shares):
    """NM1. For each pixel: (kharif, cropland, top class, top share) equals oracle.cropland_normal of {class: share}."""


@to_write
@given(shares=S.mean_shares())
def test_NM2_the_kharif_share_is_the_sum_of_classes_8_10_and_11_and_is_never_negative(shares):
    """NM2. kharif share >= each of the three; equal to their sum; 0 if all three are 0."""


@to_write
@given(shares=S.mean_shares())
def test_NM3_cropland_is_where_kharif_is_above_zero_and_at_least_the_largest_other_class(shares):
    """NM3. cropland == (kharif > 0) and (kharif >= top share). A tie with the top class counts as cropland. A pixel with no kharif
    land is never cropland, even if every other class is 0 too."""


@to_write
@given(shares=S.mean_shares())
def test_NM4_the_top_other_class_is_never_a_kharif_class_and_is_the_lowest_number_on_a_tie(shares):
    """NM4. top class in {1..7, 9, 12}; its share is the maximum of those classes' shares; among equal maxima it is the lowest class
    number (argmax takes the first). With no other land at all it is class 1, share 0: do not read it as 'land cover 1'."""


@to_write
@given(shares=S.mean_shares(), bump=st.sampled_from([8, 10, 11]), more=st.integers(1, 4))
def test_NM5_more_kharif_never_turns_cropland_off_and_more_of_another_class_never_turns_it_on(shares, bump, more):
    """NM5. Raise one kharif class's share: cropland does not go from True to False. Raise a non-kharif class's share: it does not go
    from False to True."""


@to_write
def test_NM6_the_normal_is_the_plain_average_of_the_yearly_shares_over_the_years_that_have_valid_cells():
    """NM6. Needs cropland.run on a small world with land-cover files for 2017-2024 (world.put_lulc each year). Each year's share
    counts once (not weighted by cells); a year with no valid cells adds nothing and is not counted; only the years of
    SOWN_NORMAL_YEARS are used (2016 or 2025 files do not change it); a pixel with no valid cell in any normal year is no data."""


@to_write
def test_NM7_the_normal_is_stored_in_ten_thousandths_and_later_read_back_from_the_file():
    """NM7. Observation: normal_file holds share x 10000 rounded; when it exists, area sown is computed against the READ-BACK
    value (raw / 10000), not the exact average. So a normal below 0.00005 is stored as 0 and read back as 0, and area sown there is
    missing (AS2); a normal of 0.0001 is known to only +-50 %, so area sown near it is coarse. Pin, or ask the maintainers."""


@to_write
def test_NM8_the_normal_does_not_depend_on_the_season_being_scored():
    """NM8. Every season is scored against the same normal file. Seasons inside 2017-2024 are scored against an average that contains
    them, so a land-cover change in 2023 moves both the 2023 share and the normal it is compared with. Pin the dependence (a season
    inside the normal years is partly compared with itself), or ask the maintainers whether that is intended."""
