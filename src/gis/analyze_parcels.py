
import geopandas as gpd
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from pathlib import Path

# ======================================
# 1. PROJECT PATHS
# ======================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_PATH = PROJECT_ROOT / "data" / "raw" / "land_parcels.gpkg"

OUTPUT_PATH = PROJECT_ROOT / "data" / "processed"

REPORT_PATH = PROJECT_ROOT / "reports" / "plots"

OUTPUT_PATH.mkdir(parents=True, exist_ok=True)
REPORT_PATH.mkdir(parents=True, exist_ok=True)

# ======================================
# 2. LOAD PARCEL DATA
# ======================================

gdf = gpd.read_file(INPUT_PATH)

print("\n========== GEOLAND GIS ANALYSIS ==========")

print("Total parcels:", len(gdf))

print("CRS:", gdf.crs)

# ======================================
# 3. VALIDATE GEOMETRIES
# ======================================

print("\n========== GEOMETRY VALIDATION ==========")

gdf["geometry_valid"] = gdf.geometry.is_valid

print("Valid geometries:", gdf["geometry_valid"].sum())

print("Invalid geometries:", (~gdf["geometry_valid"]).sum())

# ======================================
# 4. DETECT OVERLAPPING PARCELS
# ======================================

overlap_results = []

for i in range(len(gdf)):

    for j in range(i + 1, len(gdf)):

        parcel_a = gdf.iloc[i]
        parcel_b = gdf.iloc[j]

        intersection = (
            parcel_a.geometry.intersection(
                parcel_b.geometry
            )
        )

        overlap_area = intersection.area

        # Ignore touching boundaries.
        # Only positive-area intersections count.
        if overlap_area > 0:

            smaller_area = min(
                parcel_a.geometry.area,
                parcel_b.geometry.area
            )

            overlap_percentage = (
                overlap_area / smaller_area
            ) * 100

            overlap_results.append({

                "parcel_id_1": parcel_a["parcel_id"],

                "parcel_id_2": parcel_b["parcel_id"],

                "overlap_area_sqm": round(
                    overlap_area, 2
                ),

                "overlap_percentage": round(
                    overlap_percentage, 2
                )
            })

# ======================================
# 5. CREATE OVERLAP REPORT
# ======================================

overlap_df = pd.DataFrame(
    overlap_results,
    columns=[
        "parcel_id_1",
        "parcel_id_2",
        "overlap_area_sqm",
        "overlap_percentage"
    ]
)

print("\n========== OVERLAP RESULTS ==========")

if len(overlap_df) == 0:

    print("No overlapping parcels detected.")

else:

    print("Overlapping parcel pairs:", len(overlap_df))

    print(overlap_df.to_string(index=False))

# ======================================
# 6. SAVE OVERLAP REPORT
# ======================================

overlap_csv = OUTPUT_PATH / "parcel_overlaps.csv"

overlap_df.to_csv(
    overlap_csv,
    index=False
)

# ======================================
# 7. ASSIGN PARCEL RISK FLAGS
# ======================================

overlapping_ids = set()

for _, result in overlap_df.iterrows():

    overlapping_ids.add(result["parcel_id_1"])

    overlapping_ids.add(result["parcel_id_2"])

gdf["overlap_flag"] = (
    gdf["parcel_id"].isin(overlapping_ids)
)

# ======================================
# 8. PLOT PARCEL MAP
# ======================================

fig, ax = plt.subplots(figsize=(10, 8))

gdf.plot(
    ax=ax,
    column="overlap_flag",
    categorical=True,
    legend=True,
    cmap="coolwarm",
    edgecolor="black",
    linewidth=0.7
)

ax.set_title("GeoLand - Parcel Overlap Detection")

ax.set_xlabel("Easting (metres)")
ax.set_ylabel("Northing (metres)")

plt.tight_layout()

map_path = REPORT_PATH / "parcel_overlap_map.png"

plt.savefig(
    map_path,
    dpi=200
)

plt.close()

# ======================================
# 9. SAVE PARCEL ANALYSIS
# ======================================

result_path = OUTPUT_PATH / "parcel_analysis.gpkg"

gdf.to_file(
    result_path,
    driver="GPKG"
)

print("\n========== GIS ANALYSIS COMPLETED ==========")

print("Overlapping parcel pairs:", len(overlap_df))

print("Parcels flagged:", len(overlapping_ids))

print("Overlap report:", overlap_csv)

print("Parcel map:", map_path)

print("Analyzed GIS file:", result_path)
