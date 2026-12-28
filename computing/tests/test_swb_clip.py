from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import geopandas as gpd
from shapely.geometry import box

from computing.surface_water_bodies.clip_swb_local import _clip_gdf


class ClipSwbTests(TestCase):
    def test_body_that_only_touches_the_roi_is_left_out(self):
        bodies = {
            "side": box(76.99, 13.0, 77.0, 13.001),
            "corner": box(76.999, 12.999, 77.0, 13.0),
            "partly": box(76.999, 13.002, 77.001, 13.003),
            "inside": box(77.001, 13.001, 77.002, 13.002),
        }
        with TemporaryDirectory() as folder:
            path = Path(folder) / "swb.gpkg"
            gpd.GeoDataFrame(
                {"UID": list(bodies)}, geometry=list(bodies.values()), crs=4326
            ).to_file(path, engine="pyogrio")
            clipped = _clip_gdf(str(path), box(77.0, 13.0, 77.01, 13.01))
        self.assertEqual(sorted(clipped["UID"]), ["inside", "partly"])
        self.assertEqual(set(clipped.geom_type), {"Polygon"})
