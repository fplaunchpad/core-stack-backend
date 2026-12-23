"""What is stored (primer 2.7, 2.8), and when a file counts as up to date.

cropland._uint16(values, scale) -> uint16: scaled, rounded (half to even), clipped to 0..65534; NaN becomes 65535 (no data). The share
file holds kharif_cells, valid_cells and area_sown_pct (whole percent); the normal file holds the kharif share x 10000. Pixels outside
the India mask are 65535 in every band.
cropland.share_current(paths, year, stamp_of_normal): the share file exists, its "lulc" tag is the year's current land-cover stamp
(file name + modification time) and its "normal_lulc" tag is the normal's stamp. normal_current(paths): the same for the normal file
against all normal years. Use world.py (put_lulc, put_share).
Start from: S.SOWN_VALUES, oracle.stored_uint16.
"""
import os

import numpy as np
import pytest
from hypothesis import given, settings, strategies as st

from computing.drought.local import cropland
from computing.drought.local.properties.area_sown import oracle, strategies as S
from computing.drought.local.properties.area_sown.world import cropland_world
from computing.drought.local.properties.scaffold import to_write


@to_write
@given(value=S.SOWN_VALUES, scale=st.sampled_from([1.0, 10000.0]))
def test_SU1_the_stored_value_is_the_scaled_value_rounded_within_range_and_missing_is_65535(value, scale):
    """SU1. cropland._uint16([value], scale) equals oracle.stored_uint16(value, scale); NaN -> 65535; a real value is never 65535."""


@to_write
def test_SU2_a_very_large_area_sown_is_stored_as_65534_not_wrapped_and_a_negative_one_as_0():
    """SU2. Area sown above 65534 % (kharif share 1 against a normal of 0.0001 gives 1,000,000 %) is stored as 65534; below 0, as 0.
    Nothing wraps round to a small number or onto the no-data code."""


@to_write
def test_SU3_a_tiny_positive_area_sown_is_stored_as_0_so_stored_0_does_not_prove_no_kharif():
    """SU3. Companion to AS1 on the stored layer: no kharif cells -> stored 0; but kharif share 1 in 100,000 cells against a normal of
    0.5 (area sown 0.002 %) is also stored as 0. Only one direction survives."""


@to_write
@pytest.mark.parametrize("exact, stored", [(0.5, 0), (1.5, 2), (2.5, 2), (74.5, 74), (75.5, 76), (84.5, 84)])
def test_SU4_half_values_are_rounded_to_the_even_whole_percent(exact, stored):
    """SU4. Pins the rounding (half to even); with the vegetation_moisture finding SR2-SR4 these are the examples of why a value within
    half a percent of 75 or 85 can change class once stored."""


@to_write
def test_SU5_pixels_outside_the_mask_are_65535_in_all_three_share_bands():
    """SU5. In a share file, kharif_cells, valid_cells and area_sown_pct are all 65535 outside the India mask. Needs cropland.run
    (a grid file and a mask): ask whether to extend world.py to build a tiny run."""


@to_write
def test_FR1_a_share_file_is_current_only_when_both_of_its_tags_match():
    """FR1. With cropland_world(): put_lulc(year), put_share(year, normal_lulc=stamp): share_current True. Change the normal stamp: False.
    Replace the land-cover file (touch it): False. No share file: False."""


@to_write
def test_FR2_a_missing_or_unreadable_tag_means_not_current_never_an_error():
    """FR2. normal_current on a missing file or one without the tag is False (the `_tag` helper swallows the read error). Pin: a
    corrupt normal file also gives False, so the stage rewrites it."""


@to_write
def test_FR3_the_normal_is_current_only_if_every_normal_year_has_the_same_land_cover_as_when_it_was_made():
    """FR3. normal_stamp is the stamps of all of 2017-2024 joined by ';'. Replacing the land-cover file of any one of those years makes
    the normal not current; replacing the file of 2025 does not."""


@to_write
def test_FR4_a_changed_normal_makes_every_season_not_current():
    """FR4. After the normal is rewritten (new stamp), share_current is False for every season written against the old one, even if
    that season's own land cover did not change."""


@to_write
def test_FR5_the_land_cover_stamp_changes_when_the_file_is_replaced_and_not_when_it_is_only_read():
    """FR5. lulc_stamp is '<file name>@<modification time in ns>': same twice in a row; different after the file is rewritten (os.utime or put_lulc)."""
