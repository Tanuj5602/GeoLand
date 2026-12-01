
import geopandas as gpd
import pandas as pd

from shapely.geometry import box
from pathlib import Path

# ======================================
# 1. PROJECT PATHS
# ======================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_PATH = PROJECT_ROOT / "data" / "raw"

OUTPUT_PATH.mkdir(parents=True, exist_ok=True)

# ======================================
# 2. CREATE SYNTHETIC PARCELS
# ======================================

parcels = []

parcel_number = 1

# Projected coordinate system:
# UTM Zone 43N, suitable for the Pune region.
# These are illustrative synthetic coordinates,
# NOT actual land parcel locations.

for row in range(5):

    for col in range(5):

        x = 380000 + col * 110
        y = 2048000 + row * 110

        # Introduce deliberate overlaps in three parcels
        if (row, col) in [(1, 2), (3, 4), (4, 1)]:
            x -= 15

        # Each parcel is 100 metres x 100 metres
        geometry = box(
            x,
            y,
            x + 100,
            y + 100
        )

        parcels.append({
            "parcel_id": f"PARCEL_{parcel_number:04d}",
            "owner_id": f"OWNER_{parcel_number:03d}",
            "declared_area_sqm": 10000,
            "geometry": geometry
        })

        parcel_number += 1

# ======================================
# 3. CREATE GEODATAFRAME
# ======================================

gdf = gpd.GeoDataFrame(
    parcels,
    geometry="geometry",
    crs="EPSG:32643"
)

# ======================================
# 4. CALCULATE GEOMETRY AREA
# ======================================

gdf["measured_area_sqm"] = gdf.geometry.area

gdf["area_difference_sqm"] = (
    gdf["declared_area_sqm"]
    - gdf["measured_area_sqm"]
).abs()

# ======================================
# 5. SAVE DATA
# ======================================

gpkg_path = OUTPUT_PATH / "land_parcels.gpkg"

gdf.to_file(
    gpkg_path,
    driver="GPKG"
)

csv_path = OUTPUT_PATH / "land_parcels.csv"

gdf.drop(columns="geometry").to_csv(
    csv_path,
    index=False
)

print("\n========== GEOLAND GIS DATA ==========")

print("Total parcels:", len(gdf))

print("\nParcel details:")
print(gdf.drop(columns="geometry").head())

print("\nCRS:", gdf.crs)

print("\nGIS dataset saved successfully!")

print(gpkg_path)
print(csv_path)
