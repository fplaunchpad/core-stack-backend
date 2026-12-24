import ee
from computing.utils import (
    sync_layer_to_geoserver,
    sync_fc_to_geoserver,
    save_layer_info_to_db,
    update_layer_sync_status,
    get_existing_end_year,
    get_layer_object,
)
from utilities.constants import GEE_PATHS, PAN_INDIA_RIVER_BASIN_LULC_V3_BASE_PATH
from utilities.gee_utils import (
    ee_initialize,
    check_task_status,
    valid_gee_text,
    get_gee_dir_path,
    is_gee_asset_exists,
    make_asset_public,
    export_vector_asset_to_gee,
    merge_fc_into_existing_fc,
)
from nrm_app.celery import app
from utilities.geoserver_utils import Geoserver
from dataclasses import dataclass
from typing import Optional

geo = Geoserver()

# The croppable area is the area cropped in any year from this one on
INITIAL_YEAR = 2017


def _pan_india_lulc_asset_id(year):
    return f"{PAN_INDIA_RIVER_BASIN_LULC_V3_BASE_PATH}_{year}_{year + 1}"


@app.task(bind=True)
def generate_cropping_intensity(
    self,
    state=None,
    district=None,
    block=None,
    roi_path=None,
    asset_suffix=None,
    asset_folder_list=None,
    app_type="MWS",
    start_year=None,
    end_year=None,
    gee_account_id=None,
    zoi_ci_asset=None,
):
    """
    It will generate croppingintensity layer for given location(tehsil level) or region of intrest.
    """
    ee_initialize(gee_account_id)
    if state and district and block:
        asset_suffix = (
            valid_gee_text(district.lower()) + "_" + valid_gee_text(block.lower())
        )
        asset_folder_list = [state, district, block]

        if not zoi_ci_asset:  # ZOI runs on the caller's ZOI rings, not the MWS
            roi_path = (
                get_gee_dir_path(
                    asset_folder_list, asset_path=GEE_PATHS[app_type]["GEE_ASSET_PATH"]
                )
                + f"filtered_mws_{valid_gee_text(district.lower())}_{valid_gee_text(block.lower())}_uid"
            )

    if zoi_ci_asset:
        description = "cropping_intensity_zoi_" + asset_suffix
        layer_name = f"{asset_suffix}_intensity_ZOI"
    else:
        description = "cropping_intensity_" + asset_suffix
        layer_name = f"{asset_suffix}_intensity"
    print(f"{description=}")

    asset_id = (
        get_gee_dir_path(
            asset_folder_list, asset_path=GEE_PATHS[app_type]["GEE_ASSET_PATH"]
        )
        + description
    )

    print(f"{asset_id=}")

    roi = ee.FeatureCollection(roi_path)

    if is_gee_asset_exists(asset_id):
        layer_obj = None
        try:
            layer_obj = get_layer_object(
                state,
                district,
                block,
                layer_name=layer_name,
                dataset_name="Cropping Intensity",
            )
        except Exception as e:
            print("DB layer not found for cropping intensity.")

        existing_end_year = get_last_date(asset_id, layer_obj)

        if existing_end_year < end_year:
            new_start_year = existing_end_year
            new_asset_id = f"{asset_id}_{new_start_year}_{end_year}"
            new_description = f"{description}_{new_start_year}_{end_year}"

            if not is_gee_asset_exists(new_asset_id):
                print(f"{new_asset_id} doesn't exist")
                new_task_id, new_asset_id = generate_gee_asset(
                    roi,
                    new_asset_id,
                    new_description,
                    asset_suffix,
                    asset_folder_list,
                    app_type,
                    new_start_year,
                    end_year,
                    zoi=zoi_ci_asset,
                )
                if new_task_id:
                    check_task_status([new_task_id])
                    print("Cropping Intensity new year data generated.")

            # Check if data for new year is generated, if yes then merge it in existing asset
            if is_gee_asset_exists(new_asset_id):
                # The croppable area grows with the new years, so the intensity of
                # the years in the existing asset is computed from the new area.
                years = get_area_years(asset_id)
                last_year = max(years + [end_year])
                merge_fc_into_existing_fc(
                    asset_id,
                    description,
                    new_asset_id,
                    transform=lambda f: set_cropping_intensity(f, years, last_year),
                )

    else:
        task_id, asset_id = generate_gee_asset(
            roi,
            asset_id,
            description,
            asset_suffix,
            asset_folder_list,
            app_type,
            start_year,
            end_year,
            zoi=zoi_ci_asset,
        )
        if task_id:
            task_id_list = check_task_status([task_id])
            print("Cropping intensity task completed - task_id_list:", task_id_list)

    layer_at_geoserver = save_to_db_and_sync_to_geoserver(
        layer_name=layer_name,
        asset_id=asset_id,
        start_year=start_year,
        end_year=end_year,
        asset_suffix=asset_suffix,
        state=state,
        district=district,
        block=block,
    )
    return layer_at_geoserver


def set_cropping_intensity(feature, years, last_year):
    """Set the intensity of the years from their areas and the croppable area up to last_year."""
    total = ee.Number(
        feature.get(f"total_cropable_area_ever_hydroyear_{INITIAL_YEAR}_{last_year}")
    )
    for year in years:
        single = ee.Number(feature.get(f"single_cropped_area_{year}"))
        double = ee.Number(feature.get(f"doubly_cropped_area_{year}"))
        triple = ee.Number(feature.get(f"triply_cropped_area_{year}"))
        intensity = (
            single.divide(total)
            .add(double.divide(total).multiply(2))
            .add(triple.divide(total).multiply(3))
        )
        feature = feature.set(f"cropping_intensity_{year}", intensity)
    return feature


def get_area_years(asset_id):
    """Years with crop areas in the asset."""
    col_names = ee.FeatureCollection(asset_id).first().propertyNames().getInfo()
    prefix = "doubly_cropped_area_"
    return sorted(int(col[len(prefix) :]) for col in col_names if col.startswith(prefix))


def generate_gee_asset(
    roi,
    asset_id,
    description,
    asset_suffix,
    asset_folder_list,
    app_type,
    start_year,
    end_year,
    zoi=None,
):
    print("inside generate_gee_asset function ")
    print(f"zoi ci {zoi}")

    print(f"final asset id {asset_id}")
    if is_gee_asset_exists(asset_id):
        return None, asset_id

    lulc_scale = 10
    lulc_band_name = ["predicted_label"]
    lulc_js_list = []
    initial_year = INITIAL_YEAR
    s_year = initial_year  # start_year  # START_YEAR
    while s_year <= end_year:
        if zoi:
            lulc_asset_id = _pan_india_lulc_asset_id(s_year)
        else:
            lulc_asset_id = (
                get_gee_dir_path(
                    asset_folder_list,
                    asset_path=GEE_PATHS[app_type]["GEE_ASSET_PATH"],
                )
                + asset_suffix
                + "_"
                + str(s_year)
                + "-07-01_"
                + str(s_year + 1)
                + "-06-30_LULCmap_10m"
            )
        lulc_js_list.append(ee.Image(lulc_asset_id))
        s_year += 1
    lulc = ee.List(lulc_js_list)
    # Label New
    # 0 - Background
    # 1 - Built-up
    # 2 - Water in Kharif
    # 3 - Water in Kharif+Rabi
    # 4 - Water in Kharif+Rabi+Zaid
    # 6 - Tree/Forests
    # 7 - Barren lands
    # 8 - Single cropping cropland
    # 9 - Single Non-Kharif cropping cropland
    # 10 - Double cropping cropland
    # 11 - Triple cropping cropland
    # 12 - Shrub_Scrub
    SINGLE_KHARIF = 8
    SINGLE_NON_KHARIF = 9
    DOUBLE = 10
    TRIPLE = 11
    args = [
        {"label": SINGLE_KHARIF, "txt": "single_kharif_cropped_area_"},
        {"label": SINGLE_NON_KHARIF, "txt": "single_non_kharif_cropped_area_"},
        {"label": DOUBLE, "txt": "doubly_cropped_area_"},
        {"label": TRIPLE, "txt": "triply_cropped_area_"},
    ]

    def get_class_area(feature):
        value = feature.get("sum")
        value = ee.Number(value).multiply(0.0001)
        return feature.set(arg["txt"] + str(sy), value)

    for arg in args:
        s_year = start_year
        while s_year <= end_year:
            sy = s_year
            image = ee.Image(lulc.get(sy - initial_year)).select(lulc_band_name)
            mask = image.eq(ee.Number(arg["label"]))
            pixel_area = ee.Image.pixelArea()
            forestArea = pixel_area.updateMask(mask)
            roi = forestArea.reduceRegions(
                roi, ee.Reducer.sum(), lulc_scale, image.projection()
            )
            s_year += 1
            roi = roi.map(get_class_area)
    # single cropped area
    s_year = start_year

    def get_single_cropped_area(feature):
        single_kharif = ee.Number(feature.get("single_kharif_cropped_area_" + str(sy)))
        single_non_kharif = ee.Number(
            feature.get("single_non_kharif_cropped_area_" + str(sy))
        )
        return feature.set(
            "single_cropped_area_" + str(sy),
            single_kharif.add(single_non_kharif),
        )

    while s_year <= end_year:
        sy = s_year
        s_year += 1
        roi = roi.map(get_single_cropped_area)

    # croppable area
    single_kharif_all_years = ee.Image.constant(0)
    single_non_kharif_all_years = ee.Image.constant(0)
    triple_all_years = ee.Image.constant(0)
    double_all_years = ee.Image.constant(0)

    s_year = initial_year  # start_year

    while s_year <= end_year:
        sy = s_year
        s_year += 1
        image = ee.Image(lulc.get(sy - initial_year)).select(lulc_band_name)
        single_kharif_all_years = single_kharif_all_years.Or(image.eq(SINGLE_KHARIF))
        single_non_kharif_all_years = single_non_kharif_all_years.Or(
            image.eq(SINGLE_NON_KHARIF)
        )
        double_all_years = double_all_years.Or(image.eq(DOUBLE))
        triple_all_years = triple_all_years.Or(image.eq(TRIPLE))

    croppable_area_all_years = (
        single_kharif_all_years.Or(single_non_kharif_all_years)
        .Or(triple_all_years)
        .Or(double_all_years)
    )
    mask = croppable_area_all_years
    pixel_area = ee.Image.pixelArea()
    croppable_area = pixel_area.updateMask(mask)
    roi = croppable_area.reduceRegions(roi, ee.Reducer.sum(), lulc_scale)

    def calculate_total_cropped_area(feature):
        value = feature.get("sum")
        value = ee.Number(value).multiply(0.0001)
        return feature.set(
            "total_cropable_area_ever_hydroyear_"
            + str(initial_year)
            + "_"
            + str(end_year),
            value,
        )

    roi = roi.map(calculate_total_cropped_area)

    years = range(start_year, end_year + 1)
    roi = ee.FeatureCollection(
        roi.map(lambda feature: set_cropping_intensity(feature, years, end_year))
    )

    # Export feature collection to GEE
    task_id = export_vector_asset_to_gee(roi, description, asset_id)
    return task_id, asset_id


def save_to_db_and_sync_to_geoserver(
    layer_name=None,
    asset_id=None,
    start_year=None,
    end_year=None,
    asset_suffix=None,
    state=None,
    district=None,
    block=None,
):
    print("inside save_to_db_and_sync_to_geoserver")
    layer_id = None
    if (
        state and district and block
    ):  # TODO currently saving info to DB for block level layers only, make changes to accommodate all
        layer_id = save_layer_info_to_db(
            state=state,
            district=district,
            block=block,
            layer_name=layer_name,
            asset_id=asset_id,
            dataset_name="Cropping Intensity",
            misc={
                "start_year": start_year,
                "end_year": end_year,
            },
        )

    make_asset_public(asset_id)

    fc = ee.FeatureCollection(asset_id)
    res = sync_fc_to_geoserver(fc, asset_suffix, layer_name, "crop_intensity")
    print(res)
    layer_at_geoserver = False
    if (
        res["status_code"] == 201 and layer_id
    ):  # TODO currently saving info to DB for block level layers only, make changes to accommodate all
        update_layer_sync_status(layer_id=layer_id, sync_to_geoserver=True)
        print("sync to geoserver flag updated")
        layer_at_geoserver = True
    return layer_at_geoserver


def get_last_date(asset_id, layer_obj):
    if layer_obj:
        existing_end_year = layer_obj.misc["end_year"]
    else:
        fc = ee.FeatureCollection(asset_id)
        col_names = fc.first().propertyNames().getInfo()
        filtered_col = [
            col.split("_")[2]
            for col in col_names
            if col.startswith("cropping_intensity_")
        ]
        filtered_col.sort()
        existing_end_year = filtered_col[-1]

    return int(existing_end_year)
