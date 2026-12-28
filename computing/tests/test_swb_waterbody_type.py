from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import geopandas as gpd
from shapely.geometry import LineString, box

from computing.surface_water_bodies.swb3_local import add_waterbody_type_flag


def line_at(metres):
    y = 13.001 + metres / 110_600
    return LineString([(77.0, y), (77.02, y)])


class WaterbodyTypeTests(TestCase):
    def type_of(self, rivers, canals):
        """The type and name of a body, with lines given as (name, number, code, metres away)."""
        with TemporaryDirectory() as folder:
            paths = []
            for stem, columns, lines in (
                ("river", ["rivname", "objectid", "ripcode"], rivers),
                ("canal", ["canname", "cancode", "prjname"], canals),
            ):
                layer = gpd.GeoDataFrame(
                    [dict(zip(columns, line)) for line in lines],
                    columns=columns,
                    geometry=[line_at(line[3]) for line in lines],
                    crs=4326,
                ).astype({column: object for column in columns})
                paths.append(Path(folder) / f"{stem}.gpkg")
                layer.to_file(paths[-1], engine="pyogrio")
            body = gpd.GeoDataFrame(
                {"UID": ["b"]}, geometry=[box(77.01, 13.0, 77.011, 13.001)], crs=4326
            )
            result = add_waterbody_type_flag(body, *paths, buffer_m=500).iloc[0]
        return result["waterbody_type"], result["waterbody_type_name"]

    def test_unnamed_river_does_not_hide_a_named_one(self):
        rivers = [(None, None, "R9", 100), ("Pennar", 1, "R1", 200)]
        self.assertEqual(
            self.type_of(rivers, [("C", "c1", "p", 300)]), ("river", "Pennar")
        )

    def test_unnamed_canal_does_not_hide_a_named_one(self):
        canals = [(None, None, "p", 100), ("C", "c1", "p", 200)]
        self.assertEqual(
            self.type_of([("Pennar", 1, "R1", 900)], canals), ("canal", "C")
        )

    def test_nearest_named_river_is_taken(self):
        rivers = [("Far", 2, "R2", 300), ("Near", 1, "R1", 100)]
        self.assertEqual(
            self.type_of(rivers, [("C", "c1", "p", 50)]), ("river", "Near")
        )

    def test_only_unnamed_lines(self):
        kind, _ = self.type_of([(None, None, "R9", 100)], [(None, None, "p", 100)])
        self.assertEqual(kind, "individual")
