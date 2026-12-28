import geopandas as gpd
from django.test import SimpleTestCase
from shapely.geometry import box

from computing.local_compute_helper import (
    filter_large_watersheds,
    get_watershed_areas_in_hectares,
)


def watersheds(**columns):
    """Three watersheds of about 1,080 ha."""
    outlines = [box(78 + i * 0.05, 13, 78.03 + i * 0.05, 13.03) for i in range(3)]
    return gpd.GeoDataFrame(
        {"uid": ["a", "b", "c"], **columns}, geometry=outlines, crs="EPSG:4326"
    )


class WatershedAreaTests(SimpleTestCase):
    def test_blank_area_is_that_of_the_outline(self):
        areas = get_watershed_areas_in_hectares(
            watersheds(area_in_ha=[500, None, "1,080"])
        )

        self.assertEqual(areas[0], 500)
        self.assertAlmostEqual(areas[1], 1080, delta=5)
        self.assertAlmostEqual(areas[2], 1080, delta=5)

    def test_large_watershed_with_a_blank_area_is_kept(self):
        kept = filter_large_watersheds(watersheds(area_in_ha=[500, None, 300]))

        self.assertEqual(kept["uid"].tolist(), ["a", "b"])
        self.assertAlmostEqual(kept["area"][1], 1080e4, delta=5e4)

    def test_stored_areas_are_used_when_all_are_there(self):
        areas = get_watershed_areas_in_hectares(watersheds(area_in_ha=[500, 600, 700]))

        self.assertEqual(areas.tolist(), [500, 600, 700])

    def test_outlines_are_used_without_the_column(self):
        for area in get_watershed_areas_in_hectares(watersheds()):
            self.assertAlmostEqual(area, 1080, delta=5)
