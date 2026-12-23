"""count_block: each 10 m land-cover cell is counted in the 500 m pixel that contains its centre (primer 2.7).

cropland.count_block(lulc_path, transform, window) -> (13, rows, cols) uint16: cells of each class (index 1-12) in each pixel of
the block; plantation (13) counts as tree (6); anything else is not counted. Uses world.py: cropland_world() writes a 60 x 60
raster of 0.0003 degree cells over a 3 x 3 block (world.TRANSFORM, world.WINDOW) with a margin around it, so some cells fall
outside the block; oracle.pixel_counts is the cell-by-cell restatement. Each test writes a file: use settings(max_examples=12,
deadline=None).
"""
import numpy as np
import pytest
from hypothesis import given, settings, strategies as st

from computing.drought.local import cropland
from computing.drought.local.properties.area_sown import oracle, strategies as S
from computing.drought.local.properties.area_sown.world import CELLS, LULC_TRANSFORM, TRANSFORM, WINDOW, cropland_world
from computing.drought.local.properties.scaffold import to_write

FEW = settings(max_examples=12, deadline=None)
CLASSES = st.lists(st.sampled_from([0, 1, 6, 8, 10, 11, 12, 13]), min_size=1, max_size=40)


def counted(classes):
    grid = np.resize(np.array(classes, dtype=np.uint8), (CELLS, CELLS))
    with cropland_world() as w:
        w.put_lulc(2020, grid)
        return grid, cropland.count_block(w.lulc_path(2020), TRANSFORM, WINDOW).astype(np.int64)


@to_write
@FEW
@given(classes=CLASSES)
def test_CB1_the_counts_match_the_cell_by_cell_oracle(classes):
    """CB1. counted(classes) equals oracle.pixel_counts for every class and pixel. (Already run in test_scaffold.py as a check
    on the helper; here it is the property of the code.)"""


@to_write
@FEW
@given(classes=CLASSES)
def test_CB2_every_cell_that_is_land_cover_is_counted_once_and_none_twice(classes):
    """CB2. The sum of all counts over the block = the number of cells with class 1-13 whose centre lies in the block; no more than the
    cells of the raster."""


@to_write
@FEW
@given(cls=st.sampled_from([1, 6, 8, 10, 11, 12]))
def test_CB3_a_raster_of_one_class_puts_all_its_cells_in_that_class_only(cls):
    """CB3. Every other class (and index 0) has count 0 everywhere; each pixel's count of `cls` is the same as the oracle's."""


@to_write
@FEW
@given(classes=CLASSES)
def test_CB4_plantation_is_counted_as_tree_and_values_outside_1_to_13_are_not_counted(classes):
    """CB4. Replace every 6 by 13 in the raster: the counts are identical (13 never appears as an index; it is counted as 6). Cells
    of class 0 (and 14, 255) add to no pixel."""


@to_write
@FEW
@given(classes=CLASSES)
def test_CB5_moving_cells_inside_one_pixel_changes_nothing(classes):
    """CB5. Reverse the order of the cells within a pixel (flip rows within the block's pixels): the counts stay. The position of a cell
    only decides which pixel it is in."""


@to_write
@FEW
@given(classes=CLASSES)
def test_CB6_cells_outside_the_block_are_not_counted_and_a_block_with_no_land_cover_gives_zeros(classes):
    """CB6. Count with a window of the same size placed where the raster does not reach: all zeros, no error (the early return
    in count_block). Dtype uint16."""
