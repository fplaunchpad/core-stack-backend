"""Where every file lives (primer 2.11; config.Paths).

Paths(data_dir, lulc_dir, region): data_dir/base_layers/periodic holds the inputs (rainfall_chirps/daily/<year>/chirps_<yyyy_mm_dd>.tif; <product>/<year>/
<PREFIX>_<yyyy_mm_dd>_<layer>.tif for MOD09A1 and MOD16A2GF; modis_india_mask.tif); data_dir/base_layers/drought is the output folder (status.json, .lock,
<version>/ shared by all regions: rain, mws watersheds; tiles/<tile>/<version>/ for a tile run). Land cover: <lulc_dir>/lulc_<version>_<year>_<year+1>.tif with
temporal_correction_manifest.json beside it (a year is 'final' or 'provisional'). region_key is 'india' or the tile.
Start from: S.SEASONS, S.TILES; world.plumbing_world().paths and .tile_paths().
"""
import datetime as dt

import pytest
from hypothesis import given, strategies as st

from computing.drought.local import config
from computing.drought.local.properties.pipeline import strategies as S
from computing.drought.local.properties.pipeline.world import plumbing_world
from computing.drought.local.properties.scaffold import to_write


@to_write
@given(day=st.dates(min_value=dt.date(1981, 1, 1), max_value=dt.date(2030, 12, 31)))
def test_PA1_a_chirps_day_is_in_its_years_folder_with_the_date_in_the_name(day):
    """PA1. paths.chirps_day(day) = <periodic>/rainfall_chirps/daily/<year>/chirps_<yyyy>_<mm>_<dd>.tif; two days give two paths; the year folder is the day's year."""


@to_write
@given(year=S.SEASONS, product=st.sampled_from(["mod09a1", "mod16a2gf"]), layer=st.sampled_from(["b01", "ET", "state"]))
def test_PA2_a_modis_layer_file_is_in_its_products_year_folder_with_the_prefix_date_and_layer(year, product, layer):
    """PA2. paths.modis_layer(product, start, layer) = <periodic>/<product>/<year>/<MOD09A1|MOD16A2GF>_<yyyy>_<mm>_<dd>_<layer>.tif; an unknown product is a KeyError."""


@to_write
@given(year=st.integers(2000, 2030))
def test_PA3_a_land_cover_file_is_named_by_version_and_the_two_years_it_spans(year):
    """PA3. paths.lulc_file(y) = <lulc_dir>/lulc_<LULC_VERSION>_<y>_<y+1>.tif."""


@to_write
@given(tile=S.TILES)
def test_PA4_a_tile_run_writes_under_tiles_and_shares_the_rain_with_every_region(tile):
    """PA4. tile_paths(tile).root = <base>/tiles/<tile>; version_dir = root/<METHOD_VERSION>; shared_dir = <base>/<METHOD_VERSION> for every region; region_key is
    'india' with no tile and the tile name with one; status_file and lock_file are in <base> whatever the region (one lock for all)."""


@to_write
def test_PA5_the_land_cover_manifest_gives_final_provisional_or_nothing_and_a_missing_or_broken_manifest_gives_nothing():
    """PA5. paths.lulc_status(y): 'final' / 'provisional' from temporal_correction_manifest.json {'years': {'2023': {'status': ...}}}; None for a year not listed, a
    missing file, or invalid JSON (no error)."""


@to_write
def test_PA6_paths_build_without_arguments_uses_the_configured_folders_and_a_lulc_folder_under_the_data_folder_follows_it():
    """PA6. Paths.build(data_dir, lulc_dir=None): lulc_dir is data_dir / the configured LULC folder relative to DATA_DIR when it lies under DATA_DIR, otherwise
    the configured folder as it is. Observation of the fallback."""


@to_write
def test_PA7_the_folders_of_the_inputs_and_outputs_do_not_overlap():
    """PA7. No output path (status, lock, versioned folders) is under periodic/ (the inputs), so clearing outputs can never delete an input."""


@to_write
def test_PA8_the_rain_normal_the_vci_history_and_the_season_span_constants_are_the_ones_the_primer_states():
    """PA8. config.FIRST_SEASON == 2017, RAIN_RECORD_START 1981, SOWN_NORMAL_YEARS (2017, 2024), VCI_HISTORY_START 2000, ONSET_FIRST_WEEK 19, SEASON_LAST_WEEK 43,
    WINDOW_WEEKS 4, METHOD_VERSION 'v1'. A pinned table of the settings (see calendar YR1-YR6)."""
