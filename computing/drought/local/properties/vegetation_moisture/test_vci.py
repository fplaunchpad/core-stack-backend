"""VCI: a value placed between the lowest and highest of its own history (primer 2.5).

vegetation.vci(value, history) = (value - lowest) / (highest - lowest) x 100 over history (years, ...), NaN-aware, clipped to
0..100, NaN where there is no spread or the value is missing. The history is 2000 .. the season, INCLUDING the season itself.
vegetation.season_vci(paths, season, region) runs it for NDVI and NDWI and keeps the lower of the two (file based: world.py).
Start from: S.vci_cases() gives (value (pixels,), history (years, pixels)) with the season as the last row; oracle.vci,
oracle.season_vci.
"""
import math

import numpy as np
import pytest
from hypothesis import given, strategies as st

from computing.drought.local import vegetation
from computing.drought.local.properties.scaffold import to_write
from computing.drought.local.properties.vegetation_moisture import oracle, strategies as S
from computing.drought.local.properties.vegetation_moisture.world import COLS, ROWS, WINDOW, modis_world


@to_write
@given(case=S.vci_cases())
def test_VC1_vci_matches_the_oracle(case):
    """VC1. Per pixel: vegetation.vci(value, history) equals oracle.vci (approx 1e-3: float32)."""


@to_write
@given(case=S.vci_cases())
def test_VC2_vci_is_a_percentage_between_0_and_100(case):
    """VC2. Every non-NaN result is in [0, 100], even for a value outside its history's range."""


@to_write
@given(case=S.vci_cases())
def test_VC3_the_lowest_value_ever_seen_scores_0_and_the_highest_scores_100(case):
    """VC3. vci(history.min(0), history) == 0 and vci(history.max(0), history) == 100."""


@to_write
@given(case=S.vci_cases(), other=st.integers(-10, 18).map(lambda n: np.float32(n / 16)))
def test_VC4_a_greener_value_never_scores_lower(case, other):
    """VC4. vci(max(value, other), history) >= vci(value, history)."""


@to_write
@given(case=S.vci_cases(), gain=st.sampled_from([0.5, 2.0, 4.0]), shift=st.sampled_from([-0.5, 0.25, 1.0]))
def test_VC5_vci_does_not_depend_on_the_scale_or_zero_of_the_index(case, gain, shift):
    """VC5. Replace value and history by gain * x + shift: the same VCI (approx). VCI is about where a value sits in the
    pixel's own range."""


@to_write
@given(case=S.vci_cases(), extra=st.integers(1, 4))
def test_VC6_years_with_no_value_are_left_out_of_the_lowest_and_highest(case, extra):
    """VC6. Append `extra` all-NaN years to the history: the same VCI."""


@to_write
@given(level=st.integers(-8, 16).map(lambda n: np.float32(n / 16)), years=st.integers(2, 10))
def test_VC7_a_pixel_whose_history_never_changed_has_no_vci(level, years):
    """VC7. A history of one repeated value gives NaN (not 0, not 100, not a division error)."""


@to_write
@given(case=S.vci_cases())
def test_VC8_a_missing_value_has_no_vci(case):
    """VC8. NaN value gives NaN for every pixel; a pixel whose whole history is NaN gives NaN."""


@to_write
@given(case=S.vci_cases())
def test_VC9_the_seasons_own_value_is_in_its_history_so_the_clip_never_acts(case):
    """VC9. vci(history[-1], history) equals the unclipped formula: the season is part of 2000..season, so it can never fall
    outside the range. (This is unlike the rain normal, which leaves the season out.)"""


@to_write
@given(season=st.integers(2001, 2005))
def test_SV1_the_season_vci_is_the_lower_of_the_ndvi_vci_and_the_ndwi_vci(season):
    """SV1. With modis_world(): put_mask(), then put_window_max(year, ndvi=..., ndwi=...) for every year 2000..season, run
    vegetation.season_vci(paths, season, WINDOW) and read vci_w19 with store.read_bands. Equals oracle.season_vci per pixel."""


@to_write
def test_SV2_it_is_missing_only_when_both_are_missing():
    """SV2. If one of NDVI/NDWI has no value (the -32768 code) for the season, the other one's VCI is kept (np.fmin)."""


@to_write
def test_SV3_the_history_runs_from_2000_up_to_and_including_the_season():
    """SV3. weeks.vci_history_years(season); a value in the season's own file moves the highest/lowest, so the VCI of an
    all-time-high season is 100 and a later season does not change an earlier season's VCI."""


@to_write
def test_SV4_the_stored_layer_is_whole_numbers_with_the_cloud_fallback_of_the_seasons_own_file():
    """SV4. vci_wNN is stored as an int16 whole number (NaN -> -32768); cloud_fallback_wNN is the season's flag, missing as 0."""


@to_write
def test_SV5_every_year_from_2000_must_have_a_window_max_file():
    """SV5. Observation: a missing year file makes season_vci raise (rasterio error), not skip the year. ensure_window_max
    writes the files first, so this only matters if it is called alone."""
