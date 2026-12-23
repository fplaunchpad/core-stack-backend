"""The whole season layer on a tiny world: rows, columns, freshness, regions (primer 2.9; mws.season_layer, write_layer, is_current, run).

Use world.py: mws_world(season) -> w; w.put_watersheds(layout); w.put_inputs(rain=..., cropland_=..., indicators=...); w.run_season();
w.read_layer() -> {uid: properties}; w.watersheds() for the pixels. Each test writes small files: use settings(max_examples=10, deadline=None).
"""
import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from computing.drought.local import mws
from computing.drought.local.properties.mws import oracle, strategies as S
from computing.drought.local.properties.mws.world import column, mws_world, rect
from computing.drought.local.properties.scaffold import to_write

SLOW = settings(max_examples=10, deadline=None, suppress_health_check=list(HealthCheck))


@to_write
@SLOW
@given(layout=S.layouts())
def test_LF1_the_layer_has_one_row_per_kept_watershed_with_its_attributes_and_geometry_unchanged(layout):
    """LF1. read_layer has exactly the uids of the layout (none missing, none twice), in the file's order, each with uid, area_in_ha, bacode, sbcode,
    wsconc as in watersheds.gpkg and the same geometry."""


@to_write
def test_LF2_the_columns_are_exactly_the_documented_ones_for_the_season():
    """LF2. The names are mws.COLUMNS (with <y> and <k> filled) + the 10 WINDOW_COLUMNS x 20 dates + the 2 causality columns; nothing else;
    mws.geoserver_column is True for the season columns and monthly_rainfall_deviation_<date> and false for the rest; causality_column for the 2."""


@to_write
def test_LF3_a_layer_is_current_only_while_its_inputs_and_layout_are_those_it_was_made_from():
    """LF3. mws.is_current True after run_season; False after any input file is rewritten (inputs_written_at changes), after the watersheds are
    rebuilt (built_at), when the layout tag differs from mws.LAYOUT, and when the file is missing."""


@to_write
def test_LF4_the_layer_records_what_it_was_made_from():
    """LF4. Tags: method_version, manual, season, layout (mws.LAYOUT), region ('india' or the tile), rain_normal_years '1981-<season-1>',
    classes '0 none, 1 mild, 2 moderate, 3 severe', inputs_written_at (the inputs' written_at tags + the watersheds' built_at)."""


@to_write
def test_LF5_the_stage_runs_only_when_every_earlier_input_exists():
    """LF5. mws.inputs_ready needs the season's rain/cropland/vegetation/moisture files, the weekly rain of every year from 1981 to the year before,
    and moisture.is_current (window ET and PET present); leave one out: not ready."""


@to_write
@SLOW
@given(layout=S.layouts())
def test_LF6_the_same_inputs_give_the_same_layer_when_run_twice(layout):
    """LF6. run_season twice on the same world: identical values for every column (written_at and the file time differ)."""


@to_write
def test_LF7_a_tile_run_keeps_only_watersheds_wholly_inside_the_tile_and_the_others_are_left_to_a_larger_run():
    """LF7. With a region on Paths: layer rows are the MWS whose pixels are all in the tile; an MWS cut by the tile edge has no row and no partial values
    (the same as PX11, seen in the layer)."""


@to_write
def test_LF8_building_the_watershed_file_keeps_the_first_copy_of_each_uid_repairs_bad_polygons_and_drops_empty_ones():
    """LF8. mws.build_watersheds (needs the hydrology tehsil files and geopandas): two files with the same uid: the first copy is kept; a
    self-intersecting polygon is repaired (buffer(0)); an empty geometry after repair is dropped; a file not in EPSG:4326 raises ValueError.
    Needs a small hydrology folder in the world: ask whether to extend world.py."""


@to_write
@SLOW
@given(layout=S.layouts())
def test_LF9_every_watershed_gets_values_even_with_no_pixel_centre_inside_it(layout):
    """LF9. A watershed thinner than a pixel still has a row, with the values of the pixels it touches (PX4), not empty columns."""
