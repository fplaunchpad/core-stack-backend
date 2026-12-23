"""Properties of the plumbing: the MODIS grid (grid.py), the raster store (store.py) and the stage list (pipeline.py).

Mistakes here do not crash anything; they put a correct number on the wrong pixel. So these checks are about geometry:
the longitude and latitude of a pixel and its sinusoidal position are inverses, a point is looked up in the pixel that
contains it, the blocks tile the grid with nothing missed or done twice, and what is written to a GeoTIFF is what is read
back, with the missing-data value turned back into NaN.
"""
import tempfile
from pathlib import Path

import numpy as np
import pytest
from hypothesis import HealthCheck, assume, given, settings, strategies as st
from hypothesis.extra.numpy import arrays
from rasterio.transform import Affine, from_origin
from rasterio.windows import Window

from computing.drought.local import grid as gr, pipeline, store

PIXEL = 463.3127165274959                     # MODIS 500 m pixel, metres
IO = settings(max_examples=25, deadline=None, suppress_health_check=[HealthCheck.too_slow])


def make_grid(col0, row0, width, height, mask=None):
    """A Grid whose top-left pixel is at (col0, row0) of the global MODIS grid."""
    transform = Affine(PIXEL, 0, gr.GRID_X0 + col0 * PIXEL, 0, -PIXEL, gr.GRID_Y0 - row0 * PIXEL)
    mask = np.ones((height, width), dtype=bool) if mask is None else mask
    return gr.Grid(transform, "ESRI:54008", width, height, mask)


# ----------------------------------------------------------------------------------------------------
# Position
# ----------------------------------------------------------------------------------------------------

@given(col0=st.integers(0, 40000), row0=st.integers(8000, 14000), rows=st.lists(st.integers(0, 50), min_size=1, max_size=5),
       cols=st.lists(st.integers(0, 50), min_size=1, max_size=5))
def test_the_lon_lat_of_a_pixel_centre_goes_back_to_the_pixel_centre(col0, row0, rows, cols):
    n = min(len(rows), len(cols))
    r, c = np.array(rows[:n]), np.array(cols[:n])
    grid = make_grid(col0, row0, 60, 60)
    lon, lat = gr.lonlat_at(grid, r, c)
    x, y = gr.sinusoidal_xy(lon, lat)
    assert np.allclose(x, grid.transform.c + (c + 0.5) * PIXEL, atol=1e-3)
    assert np.allclose(y, grid.transform.f - (r + 0.5) * PIXEL, atol=1e-3)


@given(row0=st.integers(8000, 14000), shift=st.integers(1, 20))
def test_further_down_the_grid_is_always_further_south(row0, shift):
    grid = make_grid(30000, row0, 30, 60)
    _, lat = gr.lonlat_at(grid, np.array([0, shift]), np.array([0, 0]))
    assert lat[1] < lat[0]


@given(col0=st.integers(20000, 30000), row0=st.integers(8000, 12000), shift=st.integers(1, 20))
def test_further_right_on_the_grid_is_always_further_east(col0, row0, shift):
    grid = make_grid(col0, row0, 60, 30)
    lon, _ = gr.lonlat_at(grid, np.array([0, 0]), np.array([0, shift]))
    assert lon[1] > lon[0]


@given(lon=st.floats(min_value=-180, max_value=180), lat=st.floats(min_value=-80, max_value=80))
def test_a_point_on_the_equator_keeps_its_longitude_and_the_sinusoidal_x_shrinks_with_latitude(lon, lat):
    x_eq, _ = gr.sinusoidal_xy(lon, 0.0)
    x, y = gr.sinusoidal_xy(lon, lat)
    assert abs(float(x)) <= abs(float(x_eq)) + 1e-6
    assert float(y) == pytest.approx(gr.EARTH_RADIUS * np.radians(lat))


# ----------------------------------------------------------------------------------------------------
# Looking a point up in a lon/lat raster (CHIRPS)
# ----------------------------------------------------------------------------------------------------

CHIRPS = from_origin(60.0, 40.0, 0.05, 0.05)
CHIRPS_SHAPE = (300, 500)


@given(row=st.integers(0, 299), col=st.integers(0, 499), fx=st.floats(0.05, 0.95), fy=st.floats(0.05, 0.95))
def test_a_point_inside_a_cell_is_looked_up_in_that_cell(row, col, fx, fy):
    lon, lat = 60.0 + (col + fx) * 0.05, 40.0 - (row + fy) * 0.05
    r, c = gr.lookup_index(np.array([lon]), np.array([lat]), CHIRPS, CHIRPS_SHAPE)
    assert (int(r[0]), int(c[0])) == (row, col)


@given(lon=st.floats(min_value=-50, max_value=200), lat=st.floats(min_value=-50, max_value=90))
def test_a_point_outside_the_raster_is_minus_1_and_one_inside_is_in_range(lon, lat):
    r, c = gr.lookup_index(np.array([lon]), np.array([lat]), CHIRPS, CHIRPS_SHAPE)
    inside = 60.0 <= lon < 60.0 + 500 * 0.05 and 40.0 - 300 * 0.05 < lat <= 40.0
    if inside:
        assert 0 <= r[0] < 300 and 0 <= c[0] < 500
    else:
        assert (int(r[0]), int(c[0])) == (-1, -1)


def test_a_rotated_raster_is_refused():
    with pytest.raises(ValueError):
        gr.lookup_index(np.array([1.0]), np.array([1.0]), Affine(0.05, 0.01, 0, 0.01, -0.05, 10), (10, 10))


# ----------------------------------------------------------------------------------------------------
# Tiles and blocks
# ----------------------------------------------------------------------------------------------------

@given(h=st.integers(20, 28), v=st.integers(4, 10), shift_c=st.integers(0, 2400), shift_r=st.integers(0, 2400))
def test_a_tile_window_lies_inside_the_grid_and_inside_that_tile(h, v, shift_c, shift_r):
    grid = make_grid(h * 2400 - shift_c, v * 2400 - shift_r, 4000, 4000)
    window = gr.tile_window(grid, f"h{h:02d}v{v:02d}")
    assert window.col_off >= 0 and window.row_off >= 0
    assert window.col_off + window.width <= grid.width and window.row_off + window.height <= grid.height
    assert window.width <= 2400 and window.height <= 2400
    first_col, first_row = window.col_off + grid.col0, window.row_off + grid.row0
    assert h * 2400 <= first_col and first_col + window.width <= (h + 1) * 2400
    assert v * 2400 <= first_row and first_row + window.height <= (v + 1) * 2400


@given(h=st.integers(20, 28), v=st.integers(4, 10))
def test_a_grid_that_is_exactly_the_tile_gives_the_whole_grid_as_the_window(h, v):
    grid = make_grid(h * 2400, v * 2400, 2400, 2400)
    window = gr.tile_window(grid, f"h{h:02d}v{v:02d}")
    assert (window.col_off, window.row_off, window.width, window.height) == (0, 0, 2400, 2400)


@pytest.mark.parametrize("name", ["h25", "25v07", "H25V07", "h25v7", "", None, "h25v07x"])
def test_a_tile_name_that_is_not_hNNvNN_is_refused(name):
    with pytest.raises(ValueError):
        gr.tile_window(make_grid(0, 0, 10, 10), name)


def test_a_tile_outside_the_grid_is_refused():
    with pytest.raises(ValueError):
        gr.tile_window(make_grid(25 * 2400, 7 * 2400, 100, 100), "h10v02")


@given(width=st.integers(1, 40), height=st.integers(1, 40), size=st.integers(1, 17), data=st.data())
def test_the_blocks_cover_every_india_pixel_exactly_once_and_never_leave_the_grid(width, height, size, data):
    mask = data.draw(arrays(np.bool_, (height, width), elements=st.booleans()))
    grid = make_grid(30000, 10000, width, height, mask)
    seen = np.zeros((height, width), dtype=int)
    for block in gr.blocks(grid, size=size):
        assert 1 <= block.width <= size and 1 <= block.height <= size
        assert block.col_off + block.width <= width and block.row_off + block.height <= height
        assert mask[block.row_off:block.row_off + block.height, block.col_off:block.col_off + block.width].any()
        seen[block.row_off:block.row_off + block.height, block.col_off:block.col_off + block.width] += 1
    assert (seen <= 1).all()                              # no pixel is in two blocks
    assert (seen[mask] == 1).all()                        # every India pixel is in a block


@given(width=st.integers(4, 40), height=st.integers(4, 40), size=st.integers(1, 9), data=st.data())
def test_blocks_of_a_region_stay_inside_the_region(width, height, size, data):
    grid = make_grid(30000, 10000, width, height)
    region = Window(data.draw(st.integers(0, width - 2)), data.draw(st.integers(0, height - 2)), 2, 3)
    region = Window(region.col_off, region.row_off, min(region.width, width - region.col_off), min(region.height, height - region.row_off))
    covered = 0
    for block in gr.blocks(grid, region, size):
        assert region.col_off <= block.col_off and block.col_off + block.width <= region.col_off + region.width
        assert region.row_off <= block.row_off and block.row_off + block.height <= region.row_off + region.height
        covered += block.width * block.height
    assert covered == region.width * region.height


# ----------------------------------------------------------------------------------------------------
# Storing numbers
# ----------------------------------------------------------------------------------------------------

@given(values=arrays(np.float64, st.integers(1, 20), elements=st.one_of(st.floats(min_value=-1e6, max_value=1e6), st.just(float("nan")))),
       scale=st.sampled_from([1.0, 10.0, 100.0]))
def test_int16_storage_rounds_clips_and_keeps_minus_32768_for_missing(values, scale):
    got = store.to_int16(values, scale)
    assert got.dtype == np.int16
    assert (got[np.isnan(values)] == store.INT16_NODATA).all()
    real = got[~np.isnan(values)]
    assert ((real >= -32767) & (real <= 32767)).all()                # a real value is never the missing code


@given(values=arrays(np.float64, st.integers(1, 20), elements=st.floats(min_value=-300, max_value=300)), scale=st.sampled_from([1.0, 10.0, 100.0]))
def test_a_value_in_range_comes_back_within_half_a_step(values, scale):
    stored = store.to_int16(values, scale).astype(np.float64) / scale
    assert np.abs(stored - values).max() <= 0.5 / scale + 1e-9


@given(values=arrays(np.float64, st.integers(2, 20), elements=st.floats(min_value=-300, max_value=300)))
def test_a_bigger_number_is_never_stored_as_a_smaller_one(values):
    order = np.argsort(values)
    assert (np.diff(store.to_int16(values[order], 10.0).astype(int)) >= 0).all()


@IO
@given(data=arrays(np.float32, st.tuples(st.integers(1, 3), st.integers(1, 20), st.integers(1, 20)),
                   elements=st.one_of(st.integers(-1000, 1000).map(float), st.just(-9999.0))))
def test_a_stack_written_and_read_back_is_the_same_with_the_nodata_value_turned_into_nan(data):
    bands = data.shape[0]
    names = [f"band_{i}" for i in range(bands)]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "sub" / "stack.tif"
        store.write_stack(path, data, from_origin(70.0, 30.0, 0.05, 0.05), "EPSG:4326", names, -9999.0, tags={"season": 2020})
        back = store.read_bands(path)
        assert store.band_names(path) == names
        assert back.shape == data.shape
        assert np.array_equal(np.isnan(back), data == -9999.0)
        assert np.array_equal(back[~np.isnan(back)], data[data != -9999.0])
        tags = store.read_tags(path)
        assert tags["season"] == "2020" and tags["method_version"]
        assert not list(path.parent.glob("*.tmp"))                    # the temporary file is gone after the write


@IO
@given(data=arrays(np.float32, (3, 6, 7), elements=st.integers(0, 100).map(float)), pick=st.lists(st.integers(0, 2), min_size=1, max_size=3, unique=True))
def test_reading_bands_by_name_gives_those_bands_in_the_order_asked(data, pick):
    names = ["a", "b", "c"]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "stack.tif"
        store.write_stack(path, data, from_origin(70.0, 30.0, 0.05, 0.05), "EPSG:4326", names, -9999.0)
        ask = [names[i] for i in pick]
        assert np.array_equal(store.read_bands(path, ask), data[pick])


def test_a_stack_with_the_wrong_number_of_names_is_refused():
    with tempfile.TemporaryDirectory() as folder, pytest.raises(ValueError):
        store.write_stack(Path(folder) / "x.tif", np.zeros((2, 3, 3), dtype=np.float32), from_origin(0, 0, 1, 1), "EPSG:4326", ["only one"], -1)


# ----------------------------------------------------------------------------------------------------
# Stages
# ----------------------------------------------------------------------------------------------------

@given(chosen=st.lists(st.sampled_from(pipeline.STAGES), min_size=0, max_size=10), as_text=st.booleans(), loud=st.booleans())
def test_the_stages_come_back_once_each_in_run_order_whatever_order_or_form_they_were_given(chosen, as_text, loud):
    value = ",".join((s.upper() if loud else s) + " " for s in chosen) if as_text else [s.upper() if loud else s for s in chosen]
    got = pipeline.stage_list(value)
    assert got == [s for s in pipeline.STAGES if s in chosen]
    assert len(got) == len(set(got))


@given(name=st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=12))
def test_a_stage_name_that_does_not_exist_is_refused(name):
    assume(name not in pipeline.STAGES)
    with pytest.raises(ValueError, match="unknown stage"):
        pipeline.stage_list([name])


def test_the_stages_run_in_the_order_each_needs_the_one_before():
    """classify needs rain, cropland, vegetation and moisture; the MWS layer needs classify."""
    order = {s: i for i, s in enumerate(pipeline.STAGES)}
    assert order["rain"] < order["classify"] and order["cropland"] < order["classify"]
    assert order["vegetation"] < order["classify"] and order["mai"] < order["classify"]
    assert order["classify"] < order["mws"]
