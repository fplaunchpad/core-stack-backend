"""The 500 m grid: pixels, longitude/latitude, CHIRPS cells, tiles and blocks (primer 2.11; grid.py).

The grid is the MODIS sinusoidal 500 m grid of periodic/modis_india_mask.tif. grid.lonlat_at(grid, rows, cols) gives the longitude/latitude of pixel
centres; grid.sinusoidal_xy(lon, lat) is its inverse (to metres of the sinusoidal grid); grid.lookup_index(lon, lat, transform, shape) gives the row and
column of the cell of a lon/lat raster (CHIRPS) under each point, nearest neighbour, -1 outside (a rotated raster is refused); grid.tile_window(grid,
'h25v07') the part of the grid covered by a MODIS tile (ValueError for a bad name or a tile outside); grid.blocks(grid, region, size) windows of up to size x
size pixels covering the region, skipping blocks with no pixel inside India; grid.load_grid(paths) reads the mask (FileNotFoundError naming the download
script if it is missing).
Use world.py: make_grid(inside) is a 40 x 40 grid near 78E, 20N placed so that tile h25v07's window is (10, 10, 30, 30); put_mask() writes it as a file.
Start from: S.PIXEL_ROWS, S.PIXEL_COLS, S.LONGITUDES, S.LATITUDES, S.masks(), S.BLOCK_SIZES, S.TILES, S.BAD_TILES; oracle.sinusoidal_xy / lonlat / block_origins.
"""
import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st
from rasterio.transform import Affine

from computing.drought.local import grid as G
from computing.drought.local.properties.pipeline import oracle, strategies as S
from computing.drought.local.properties.pipeline.world import MARGIN, PIXEL, SIZE, TILE, grid_transform, make_grid, plumbing_world
from computing.drought.local.properties.scaffold import to_write


# A written example, to set the pattern: a pixel centre's longitude/latitude goes back to the pixel centre.
@given(row=S.PIXEL_ROWS, col=S.PIXEL_COLS)
def test_GG1_the_longitude_and_latitude_of_a_pixel_centre_go_back_to_the_pixel_centre(row, col):
    """GG1. grid.lonlat_at(grid, row, col) equals oracle.lonlat of the centre (transform.c + (col + .5) a, transform.f + (row + .5) e), and grid.sinusoidal_xy of
    that longitude/latitude returns the centre's x, y (to a millimetre)."""
    grid = make_grid()
    t = grid.transform
    x, y = t.c + (col + 0.5) * t.a, t.f + (row + 0.5) * t.e
    lon, lat = G.lonlat_at(grid, row, col)
    assert (float(lon), float(lat)) == pytest.approx(oracle.lonlat(x, y), abs=1e-9)
    assert tuple(float(v) for v in G.sinusoidal_xy(lon, lat)) == pytest.approx((x, y), abs=1e-3)


@to_write
@given(row=st.integers(0, 38), col=st.integers(0, 38))
def test_GG2_further_down_is_further_south_and_further_right_is_further_east(row, col):
    """GG2. lat(row + 1, col) < lat(row, col); lon(row, col + 1) > lon(row, col)."""


@to_write
@given(lon=S.LONGITUDES, lat=S.LATITUDES)
def test_GG3_the_sinusoidal_x_shrinks_with_latitude_and_a_point_on_the_equator_keeps_its_longitude(lon, lat):
    """GG3. sinusoidal_xy(lon, lat) equals oracle.sinusoidal_xy; x at the equator is EARTH_RADIUS x radians(lon); |x| at latitude L is that times cos(L)."""


@to_write
@given(lon=st.floats(77.9, 78.1), lat=st.floats(19.9, 20.1))
def test_GG4_a_point_is_looked_up_in_the_chirps_cell_that_contains_it_and_the_outside_is_minus_one(lon, lat):
    """GG4. With a 0.05 degree lon/lat raster (transform from_origin(77.95, 20.15, 0.05, 0.05), shape (4, 4)): lookup_index gives the cell whose box
    contains the point (floor division), and -1, -1 for a point outside the raster."""


@to_write
def test_GG5_a_rotated_raster_is_refused():
    """GG5. lookup_index with a transform that has a shear (b or d not 0) raises ValueError('rotated rasters are not supported')."""


@to_write
@given(tile=S.TILES)
def test_GG6_a_tile_window_lies_inside_both_the_grid_and_the_tile_and_this_grid_has_its_expected_window(tile):
    """GG6. tile_window(make_grid(), 'h25v07') == Window(10, 10, 30, 30); any window returned lies within the grid and within the tile's 2400 x 2400 pixels;
    a grid that is exactly one tile gives the whole grid."""


@to_write
@given(tile=S.BAD_TILES)
def test_GG7_a_tile_name_that_is_not_hNNvNN_is_refused_and_a_tile_outside_the_grid_is_refused(tile):
    """GG7. ValueError('tile must look like h25v07') for the bad names (including lower/upper case: 'H25V07', and one digit 'h25v7'); ValueError('tile
    h99v99 is outside the India grid') for a valid name outside."""


@to_write
@given(mask=S.masks(), size=S.BLOCK_SIZES)
def test_GG8_the_blocks_cover_every_india_pixel_exactly_once_stay_inside_the_region_and_skip_empty_ones(mask, size):
    """GG8. Make a Grid of the mask; the union of grid.blocks(grid, size=size) covers every True pixel once and no pixel twice; every block lies inside the
    grid and is at most size x size; a block with no True pixel is not yielded; the corners of the blocks of a full mask are oracle.block_origins."""


@to_write
@given(size=S.BLOCK_SIZES)
def test_GG9_blocks_of_a_region_stay_inside_the_region(size):
    """GG9. grid.blocks(grid, region=tile_window(grid, 'h25v07'), size=size): every block inside the (10, 10, 30, 30) window; the union covers the region's India pixels."""


@to_write
def test_GG10_a_missing_mask_file_is_reported_with_its_name_and_the_script_that_makes_it():
    """GG10. load_grid on a data folder without modis_india_mask.tif raises FileNotFoundError naming the file and 'download_drought_inputs.py'; with the file
    it returns a Grid with the file's transform, size and the mask as booleans."""


@to_write
@given(row=st.integers(0, 39), col=st.integers(0, 39))
def test_GG11_the_grid_origin_is_a_whole_number_of_pixels_from_the_modis_corner(row, col):
    """GG11. grid.col0 and grid.row0 (the pixel offsets from the sinusoidal grid's corner GRID_X0, GRID_Y0) are whole numbers for the world's grid (59990 and
    16790); window col_off + grid.col0 is the global pixel column; tile h25v07 starts at global column 60000."""
