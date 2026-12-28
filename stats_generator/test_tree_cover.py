import io

import pandas as pd
from django.test import SimpleTestCase

from stats_generator.utils import (
    create_excel_for_forest_fringe,
    create_excel_for_overall_tree_change,
)


def _sheet(create, sheet_name, tree_cover):
    """The sheet for one watershed; `tree_cover` is its area in 2017, 2018, ..."""
    lulc = {"UID": ["1_1"]}
    for year, area in enumerate(tree_cover, start=2017):
        lulc[f"tree_forest_area_in_ha_{year}"] = [area]
    file = io.BytesIO()
    with pd.ExcelWriter(file, engine="openpyxl") as writer:
        pd.DataFrame(lulc).to_excel(writer, sheet_name="lulc_vector", index=False)
        create(writer)
    file.seek(0)
    return pd.read_excel(file, sheet_name=sheet_name).iloc[0]


def _tree_change(tree_cover, degradation=5):
    properties = {
        "uid": "1_1",
        "area_in_ha": 500,
        "Afforestation": 0,
        "Deforestation": 0,
        "Degradation": degradation,
        "Improvement": 0,
        "Missing Data": 0,
        "No_Change": 0,
        "Partially_Degraded": 0,
    }
    data = {"features": [{"properties": properties}]}
    return _sheet(
        lambda w: create_excel_for_overall_tree_change(data, None, w),
        "overall_tree_change",
        tree_cover,
    )


class TreeCoverTests(SimpleTestCase):
    def test_all_years_known(self):
        row = _tree_change([30, 60, 90])
        self.assertEqual(row["area_under_tree_cover_in_ha"], 60)
        self.assertEqual(row["degradation_in_percent"], 8.33)

    def test_blank_year_is_left_out(self):
        for tree_cover in ([30, None, 90], [30, 90]):
            with self.subTest(tree_cover=tree_cover):
                row = _tree_change(tree_cover)
                self.assertEqual(row["area_under_tree_cover_in_ha"], 60)
                self.assertEqual(row["degradation_in_percent"], 8.33)

    def test_zero_is_a_known_year(self):
        self.assertEqual(_tree_change([0, 30, 60])["area_under_tree_cover_in_ha"], 30)

    def test_share_of_no_trees_is_blank(self):
        for tree_cover in ([0, 0, 0], [None, None, None], []):
            with self.subTest(tree_cover=tree_cover):
                self.assertTrue(pd.isna(_tree_change(tree_cover)["degradation_in_percent"]))

    def test_forest_fringe(self):
        data = {"features": [{"properties": {"uid": "1_1", "mws_area_in_ha": 500}}]}
        for tree_cover, mean in (([30, None, 90], 60), ([None, None, None], -9999)):
            with self.subTest(tree_cover=tree_cover):
                row = _sheet(
                    lambda w: create_excel_for_forest_fringe(data, w),
                    "forest_fringes",
                    tree_cover,
                )
                self.assertEqual(row["area_under_tree_cover"], mean)
