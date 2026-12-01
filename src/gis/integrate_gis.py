
import pandas as pd
import geopandas as gpd

from pathlib import Path

# ======================================
# 1. PROJECT PATHS
# ======================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

ML_DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "land_records_processed.csv"
)

GIS_DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "land_parcels.gpkg"
)

OVERLAP_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "parcel_overlaps.csv"
)

OUTPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
)

OUTPUT_PATH.mkdir(parents=True, exist_ok=True)

# ======================================
# 2. LOAD DATASETS
# ======================================

ml_df = pd.read_csv(ML_DATA_PATH)

gis_df = gpd.read_file(GIS_DATA_PATH)

overlap_df = pd.read_csv(OVERLAP_PATH)

print("\n========== GEOLAND INTEGRATION ==========")

print("ML records:", len(ml_df))
print("GIS parcels:", len(gis_df))
print("Overlap pairs:", len(overlap_df))

# ======================================
# 3. PREPARE GIS SUMMARY
# ======================================

gis_summary = pd.DataFrame({
    "parcel_id": gis_df["parcel_id"],
    "gis_data_available": 1
})

# ======================================
# 4. SUMMARIZE OVERLAPPING PARCELS
# ======================================

overlap_records = []

for _, row in overlap_df.iterrows():

    for parcel_id in [
        row["parcel_id_1"],
        row["parcel_id_2"]
    ]:

        overlap_records.append({

            "parcel_id": parcel_id,

            "overlap_area_sqm": row["overlap_area_sqm"],

            "overlap_percentage": row["overlap_percentage"]

        })

if overlap_records:

    overlap_details = pd.DataFrame(overlap_records)

    overlap_summary = (
        overlap_details
        .groupby("parcel_id")
        .agg(
            overlap_pair_count=("parcel_id", "size"),
            overlap_area_sqm=("overlap_area_sqm", "sum"),
            overlap_percentage=("overlap_percentage", "max")
        )
        .reset_index()
    )

else:

    overlap_summary = pd.DataFrame(
        columns=[
            "parcel_id",
            "overlap_pair_count",
            "overlap_area_sqm",
            "overlap_percentage"
        ]
    )

gis_summary = gis_summary.merge(
    overlap_summary,
    on="parcel_id",
    how="left"
)

# For parcels with GIS coverage but no overlap,
# zero means that no overlap was detected.
gis_summary["overlap_pair_count"] = (
    gis_summary["overlap_pair_count"].fillna(0)
)

gis_summary["overlap_area_sqm"] = (
    gis_summary["overlap_area_sqm"].fillna(0)
)

gis_summary["overlap_percentage"] = (
    gis_summary["overlap_percentage"].fillna(0)
)

gis_summary["gis_overlap_flag"] = (
    gis_summary["overlap_pair_count"] > 0
).astype(int)

# ======================================
# 5. JOIN ML AND GIS DATA
# ======================================

integrated_df = ml_df.merge(
    gis_summary,
    on="parcel_id",
    how="left",
    validate="one_to_one"
)

# Records without GIS coverage must remain
# unknown, not be treated as non-overlapping.
integrated_df["gis_data_available"] = (
    integrated_df["gis_data_available"]
    .fillna(0)
    .astype(int)
)

gis_columns = [
    "overlap_pair_count",
    "overlap_area_sqm",
    "overlap_percentage",
    "gis_overlap_flag"
]

integrated_df.loc[
    integrated_df["gis_data_available"] == 0,
    gis_columns
] = pd.NA

# ======================================
# 6. DISPLAY INTEGRATION RESULTS
# ======================================

print("\n========== INTEGRATION RESULTS ==========")

print("Total ML records:", len(ml_df))

print(
    "Records with GIS coverage:",
    integrated_df["gis_data_available"].sum()
)

print(
    "Records without GIS coverage:",
    (integrated_df["gis_data_available"] == 0).sum()
)

print(
    "GIS-overlap flagged parcels:",
    integrated_df["gis_overlap_flag"].sum()
)

print("\nGIS overlap records:")

print(
    integrated_df[
        integrated_df["gis_overlap_flag"] == 1
    ][[
        "parcel_id",
        "overlap_area_sqm",
        "overlap_percentage",
        "suspicious"
    ]].to_string(index=False)
)

# ======================================
# 7. SAVE INTEGRATED DATASET
# ======================================

output_file = (
    OUTPUT_PATH / "geoland_integrated_records.csv"
)

integrated_df.to_csv(
    output_file,
    index=False
)

print("\nIntegration completed successfully!")

print("Integrated dataset saved at:")
print(output_file)
