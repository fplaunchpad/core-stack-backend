"""Tests for the mean of a raster over a farm.

Run from the repo root:
    python -m unittest computing.farm_boundaries.test_et_intersection -v
"""

import os
import tempfile
import unittest

import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from computing.farm_boundaries import et_intersection as et

PIXEL = 0.00025
WEST, NORTH = 78.0, 13.0


def around(first_col, first_row, last_col, last_row):
    """The box between lines of the raster grid; fractions lie within a pixel."""
    return (WEST + first_col * PIXEL, NORTH - last_row * PIXEL,
            WEST + last_col * PIXEL, NORTH - first_row * PIXEL)


class FarmMean(unittest.TestCase):
    def mean(self, values, farm, bbox):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "aet.tif")
            with rasterio.open(
                path, "w", driver="GTiff", width=20, height=20, count=1,
                dtype="float32", crs="EPSG:4326", nodata=np.nan,
                transform=from_origin(WEST, NORTH, PIXEL, PIXEL),
            ) as dst:
                dst.write(values[None].astype("float32"))
            data, transform = et._read_raster_clipped(path, bbox)
        window = et._farm_pixel_window(farm, transform, *data.shape[1:])
        weights = et._farm_pixel_weights(farm, transform, *window)
        return et._weighted_band_means(data, weights, 1)[0]

    def test_does_not_depend_on_the_corner_of_the_box(self):
        east, south = np.zeros((20, 20)), np.zeros((20, 20))
        east[:, 10:] = 4
        south[10:, :] = 4
        farm = box(*around(10, 10, 12, 12))
        for part in (0, 0.25, 0.4, 0.5, 0.6, 0.75):
            bbox = around(5 + part, 5 + part, 15, 15)
            with self.subTest(part=part):
                self.assertAlmostEqual(self.mean(east, farm, bbox), 4, places=5)
                self.assertAlmostEqual(self.mean(south, farm, bbox), 4, places=5)


if __name__ == "__main__":
    unittest.main()
