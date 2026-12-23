"""Which pixels belong to an MWS (primer 2.9, "pixels").

mws.mws_pixels(geoms, transform, shape) -> (mws, pixel): for each MWS, the pixels whose CENTRE lies inside its polygon (a pixel is
a flat index into the grid); an MWS with no pixel centre inside takes every pixel it touches. mws.Watersheds then keeps, for a
tile run, only the MWS whose pixels all lie in the tile, and mws.Watersheds.cell_weights counts each MWS's pixels per CHIRPS cell.
Start from: S.layouts() (disjoint rectangles with edges a quarter pixel from the centres), S.overlapping_pair(); oracle.centre_pixels
(which pixels have a centre inside / on the edge), oracle.touched_pixels. The pure tests put the polygons straight on a unit grid (see
`placed`); world.py does the same from lon/lat and the sinusoidal projection (PX10).
"""
import numpy as np
import pytest
from hypothesis import given, settings, strategies as st
from rasterio.transform import Affine
from shapely.geometry import Polygon

from computing.drought.local import mws
from computing.drought.local.properties.mws import oracle, strategies as S
from computing.drought.local.properties.mws.world import CHIRPS_TRANSFORM, REGION, SIZE, cell_counts, mws_world, rect
from computing.drought.local.properties.scaffold import to_write

UNIT = Affine(1, 0, 0, 0, -1, SIZE)          # a grid of 1 x 1 pixels, row 0 at the top


def placed(layout):
    """The layout as shapely polygons on the unit grid, in the layout's order."""
    return [Polygon([(c, SIZE - r) for c, r in corners]) for corners in layout.values()]


def assigned(layout):
    """{index of the MWS: {(column, row) pixels}} from mws.mws_pixels."""
    index, pixel = mws.mws_pixels(placed(layout), UNIT, (SIZE, SIZE))
    out = {i: set() for i in range(len(layout))}
    for i, p in zip(index.tolist(), pixel.tolist()):
        out[i].add((p % SIZE, p // SIZE))
    return out


# Two written examples, the first idea. They hold for watersheds that do not overlap (real MWS do not; see PX7).
@given(layout=S.layouts())
def test_PX1_every_pixel_given_to_an_mws_has_its_centre_inside_the_polygon(layout):
    """PX1. For an MWS with at least one pixel centre inside, each pixel it is given has its centre inside the polygon."""
    got = assigned(layout)
    for i, corners in enumerate(layout.values()):
        inside, _ = oracle.centre_pixels(corners)
        if inside:
            assert all(oracle.position(corners, c + 0.5, r + 0.5) == "inside" for c, r in got[i])


@given(layout=S.layouts())
def test_PX2_a_pixel_that_is_not_given_to_an_mws_has_its_centre_outside_its_polygon(layout):
    """PX2. For an MWS with at least one pixel centre inside, every other pixel of the grid has its centre outside the polygon (so
    nothing whose centre is inside is left out)."""
    got = assigned(layout)
    for i, corners in enumerate(layout.values()):
        if oracle.centre_pixels(corners)[0]:
            for r in range(SIZE):
                for c in range(SIZE):
                    if (c, r) not in got[i]:
                        assert oracle.position(corners, c + 0.5, r + 0.5) == "outside"


@to_write
@given(layout=S.layouts())
def test_PX3_a_pixel_belongs_to_at_most_one_mws_when_the_polygons_do_not_overlap(layout):
    """PX3. No pixel appears under two MWS (and none twice under one)."""


@to_write
@given(layout=S.layouts())
def test_PX4_an_mws_with_no_pixel_centre_inside_takes_every_pixel_it_touches(layout):
    """PX4. If oracle.centre_pixels(polygon) is empty: its pixels are exactly oracle.touched_pixels(polygon), and there is at least one
    (unless the polygon is off the grid). An MWS with a centre inside takes only those and not the touched ones."""


@to_write
@given(layout=S.layouts())
def test_PX5_the_pixels_make_an_exact_block_for_a_rectangle(layout):
    """PX5. A rectangle with edges a quarter pixel from the centres has (number of centres across) x (number down) pixels: floor/ceil of
    its edges. This is the 'area' of the MWS in pixels; area_km2 stays that area in the equal-area grid."""


@to_write
@given(layout=S.layouts(), seed=st.randoms(use_true_random=False))
def test_PX6_the_order_of_the_watersheds_does_not_change_their_pixels(layout, seed):
    """PX6. Shuffle the polygons (disjoint ones): each MWS has the same pixels as before."""


@to_write
@given(pair=S.overlapping_pair())
def test_PX7_where_two_watersheds_overlap_the_later_one_takes_the_shared_pixels(pair):
    """PX7. Finding: the polygons are drawn in order and the later one wins. Checked in a trial (a 9x9 block and a second shifted by 3):
    the first keeps 45 pixels, the second 81, in either order of calling. Where the later polygon swallows all of the earlier one's
    centres (a small one inside a big one), the earlier one gets nothing from the centre rule, falls back to 'every pixel it touches',
    and those pixels are also the later one's: a pixel in two MWS. Pin as a finding, or ask whether MWS can overlap."""


@to_write
def test_PX8_an_empty_polygon_or_one_off_the_grid_gets_no_pixels_and_no_error():
    """PX8. An empty geometry and a polygon outside the grid: no pixels, the other MWS are unaffected, and their indexes stay those of
    the list (the MWS index is the position in geoms)."""


@to_write
@given(layout=S.layouts())
def test_PX9_the_pixels_are_inside_the_grid_and_their_flat_index_is_row_times_width_plus_column(layout):
    """PX9. 0 <= pixel < rows x columns, int64; mws indexes are int32 in 0..n-1."""


@to_write
@settings(max_examples=10, deadline=None)
@given(layout=S.layouts())
def test_PX10_a_polygon_given_in_lon_lat_gets_the_pixels_it_was_drawn_on(layout):
    """PX10. With world.py: put_watersheds(layout) (lon/lat in the file, projected to the sinusoidal grid by build_pixels) gives the same
    pixels as the pure test above (Watersheds.col, .row, .mws). Checks the projection round trip."""


@to_write
def test_PX11_a_tile_run_keeps_only_the_watersheds_whose_pixels_all_lie_in_the_tile():
    """PX11. mws.Watersheds with a region window and paths.region set: an MWS with pixels both in and out of the region is dropped; one
    wholly inside is kept with its pixels' row/col relative to the region; position is -1 for the dropped. (Needs Paths with a region:
    Paths.build(..., region='h25v07'); world.py would need a small extension.)"""


@to_write
@given(layout=S.layouts())
def test_PX12_the_cell_weights_count_each_mws_pixel_in_the_chirps_cell_holding_its_centre(layout):
    """PX12. With world.py: Watersheds.cell_weights(grid, CHIRPS_TRANSFORM, (4, 4)) row i = world.cell_counts(oracle pixels of MWS i);
    each row sums to the MWS's pixels inside the CHIRPS grid; a pixel outside CHIRPS is not counted (and an MWS wholly outside has an
    empty row, so every rain value of it is missing)."""
