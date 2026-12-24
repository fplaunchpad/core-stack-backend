import geopandas as gpd
import json
import pandas as pd

# Files
pan_india_file = "PAN_INDIA_merged_new_oct.geojson" #newly scrapped
green_credit_file = "PAN_INDIA_updated_removed_dup_geometry.geojson" #last scrapped(removed duplicates)

# Output
output_file = "PAN_INDIA_updated_removed_dup_geometry_oct.geojson"

# Read files
pan_gdf = gpd.read_file(pan_india_file)
green_gdf = gpd.read_file(green_credit_file)


def text(row, *columns):
    """First value of the row that is not empty, as text."""
    for column in columns:
        value = row.get(column)
        if not pd.isna(value) and str(value).strip():
            return str(value).strip()
    return ""


# A record is repeated if an earlier one has the same registration, parcel and shape.
# Two registrations can share a shape.
repeated = pd.DataFrame(
    {
        "registration_no": pan_gdf.apply(text, axis=1, args=("registration_no",)),
        "parcel_id": pan_gdf.apply(text, axis=1, args=("parcel_id",)),
        "shape": pan_gdf.geometry.to_wkt(),
    }
).duplicated(keep="first")
print(f"Removed {repeated.sum()} repeated records from PAN_INDIA dataset.")

# Filter pan_gdf to only valid, non-empty geometries for safe comparison
pan_gdf_valid = pan_gdf[pan_gdf.geometry.notna() & ~pan_gdf.geometry.is_empty]

print(f"Existing valid PAN_INDIA geometries: {len(pan_gdf_valid)}")
# IDs without "EPID" are row numbers given by the scraper
scraped_parcels = {
    parcel_id
    for parcel_id in (text(row, "parcel_id") for _, row in pan_gdf_valid.iterrows())
    if parcel_id.startswith("EPID")
}

new_features = []
added_geometries = []

for _, row in green_gdf.iterrows():
    # 1. Skip rows with missing or empty geometry
    if row.geometry is None or isinstance(row.geometry, float) or row.geometry.is_empty:
        continue

    # 2. Check if this geometry already exists in the master PAN_INDIA dataset (pan_gdf_valid)
    if pan_gdf_valid.geometry.geom_equals(row.geometry).any():
        continue

    # A parcel that was scraped again has its current boundary in the new file
    parcel_id = text(row, "parcel_id", "EPID")
    if parcel_id in ("0", "0.0"):
        parcel_id = ""
    if parcel_id in scraped_parcels:
        continue

    # 3. Check if we have already added this geometry in the current loop (removes duplicates within green_gdf)
    if any(geom.equals(row.geometry) for geom in added_geometries):
        continue

    # Older files have the registration number and the area only in land_info
    parts = [x.strip() for x in text(row, "land_info").split("|")]
    registration_no = text(row, "registration_no") or parts[0]
    land_area = text(row, "land_area") or (parts[1] if len(parts) > 1 else "")
    state = text(row, "state")
    district = text(row, "district")

    print(
        f"Adding -> State: {state}, "
        f"District: {district}, "
        f"Parcel ID: {parcel_id if parcel_id else 'N/A'}"
    )

    # Create PAN_INDIA style feature
    new_feature = {
        "type": "Feature",
        "properties": {
            "registration_no": registration_no,
            "parcel_id": parcel_id,
            "state": state,
            "district": district,
            "division": text(row, "division"),
            "range": text(row, "range"),
            "entity_name": text(row, "entity_name"),
            "land_area": land_area,
            "kml_url": text(row, "kml_url"),
        },
        "geometry": row.geometry.__geo_interface__,
    }

    new_features.append(new_feature)
    added_geometries.append(row.geometry)

print(f"\nNew features to add: {len(new_features)}")

# Load original PAN_INDIA geojson
with open(pan_india_file, "r") as f:
    pan_geojson = json.load(f)

pan_geojson["features"] = [
    feature
    for feature, is_repeated in zip(pan_geojson["features"], repeated)
    if not is_repeated
]

# Append new features
pan_geojson["features"].extend(new_features)

# Save updated file
with open(output_file, "w") as f:
    json.dump(pan_geojson, f)

print(f"\nSaved updated GeoJSON: {output_file}")
print(f"Total final features: {len(pan_geojson['features'])}")
