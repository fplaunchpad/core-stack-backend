import ee
from nrm_app.settings import BASE_DIR
from utilities.gee_utils import (
    ee_initialize,
    check_task_status,
    valid_gee_text,
    get_gee_asset_path,
    is_gee_asset_exists,
    upload_tif_to_gcs,
    upload_tif_from_gcs_to_gee,
    sync_raster_gcs_to_geoserver,
    make_asset_public,
)
from utilities.geoserver_sync_gate import should_skip_sync
from nrm_app.celery import app
from computing.utils import (
    get_layer_object,
)
from computing.models import *


@app.task(bind=True)
def generate_fes_clart_layer(self, state, district, block, file_path, gee_account_id):
    """
    It will generate fes clart layer for given location(tehsil level).
    """
    print("Inside generate_fes_clart_layer")
    ee_initialize(gee_account_id)

    try:
        description = valid_gee_text(district) + "_" + valid_gee_text(block) + "_clart"
        asset_id = get_gee_asset_path(state, district, block) + description + "_fes"

        gcs_path = upload_tif_to_gcs(description + "_fes.tif", file_path)
        # An export cannot overwrite an asset.
        if is_gee_asset_exists(asset_id):
            ee.data.deleteAsset(asset_id)
        task_id = upload_tif_from_gcs_to_gee(gcs_path, asset_id, 30)
        check_task_status([task_id])

        if is_gee_asset_exists(asset_id):
            layer_obj = get_layer_object(state, district, block, description, "CLART")
            make_asset_public(asset_id)

            res = sync_raster_gcs_to_geoserver(
                "clart", description + "_fes", description, "testClart"
            )
            if res:
                fields = {
                    "misc": {"override_asset_id": asset_id},
                    "is_override": True,
                }
                # A skipped push returns a truthy result as well.
                if not should_skip_sync():
                    fields["is_sync_to_geoserver"] = True
                Layer.objects.filter(id=layer_obj.pk).update(**fields)
            return res
    except Exception as e:
        raise e
