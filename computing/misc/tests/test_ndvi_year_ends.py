from unittest.mock import DEFAULT, patch

from django.test import SimpleTestCase

from computing.misc import ndvi_time_series


class FakeDictionary(dict):
    def combine(self, other, overwrite=True):
        return FakeDictionary({**self, **other} if overwrite else {**other, **self})


class FakeFeature:
    def __init__(self, source, properties=None):
        self.properties = source.properties if properties is None else properties

    def geometry(self):
        return None

    def get(self, name):
        return self.properties.get(name)

    def toDictionary(self):
        return FakeDictionary(self.properties)


class FakeCollection:
    def __init__(self, features):
        self.features = features

    def map(self, function):
        return FakeCollection([function(f) for f in self.features])

    def filter(self, condition):
        name, value = condition
        return FakeCollection([f for f in self.features if f.get(name) == value])

    def first(self):
        return self.features[0]


def series(**values):
    """Two watersheds with the same values."""
    return FakeCollection(
        [FakeFeature(None, {"uid": uid, **values}) for uid in ("a", "b")]
    )


YEARS = {
    "year_1": series(**{"2021-07-02": 0.3, "2022-07-01": 0.222}),
    "year_2": series(**{"2022-07-01": 0.439, "2023-06-30": 0.2}),
    "year_3": series(**{"2023-06-30": 0.5, "2024-06-28": 0.1}),
}


class NdviYearEndTests(SimpleTestCase):
    def merged(self, years, existing=None):
        """The crop series that is exported for the given years."""
        with patch.multiple(
            ndvi_time_series,
            ee=DEFAULT,
            extract_class_fc=lambda asset, cls_prefix: YEARS[asset],
            is_gee_asset_exists=lambda asset_id: existing is not None,
            export_vector_asset_to_gee=DEFAULT,
            check_task_status=DEFAULT,
        ) as fakes:
            fakes["ee"].Feature = FakeFeature
            fakes["ee"].FeatureCollection = lambda asset_id: existing
            fakes["ee"].Filter.eq = lambda name, value: (name, value)
            ndvi_time_series.build_final_class_asset(years, "asset", "ndvi")
            return fakes["export_vector_asset_to_gee"].call_args_list[0].args[0]

    def test_shared_date_has_the_value_of_the_next_year(self):
        for feature in self.merged(["year_1", "year_2", "year_3"]).features:
            self.assertEqual(feature.get("2022-07-01"), 0.439)
            self.assertEqual(feature.get("2023-06-30"), 0.5)

    def test_shared_date_when_a_series_is_extended(self):
        for feature in self.merged(["year_2"], existing=YEARS["year_1"]).features:
            self.assertEqual(feature.get("2022-07-01"), 0.439)

    def test_other_dates_and_watersheds_are_kept(self):
        first, second = self.merged(["year_1", "year_2"]).features

        self.assertEqual((first.get("uid"), second.get("uid")), ("a", "b"))
        self.assertEqual(first.get("2021-07-02"), 0.3)
        self.assertEqual(first.get("2023-06-30"), 0.2)
