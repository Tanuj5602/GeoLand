import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

RAW_GIS_PATH = PROJECT_ROOT / "data" / "raw" / "land_parcels.gpkg"
ANALYSIS_GIS_PATH = PROJECT_ROOT / "data" / "processed" / "parcel_analysis.gpkg"
OVERLAP_CSV_PATH = PROJECT_ROOT / "data" / "processed" / "parcel_overlaps.csv"
MAP_IMAGE_PATH = PROJECT_ROOT / "reports" / "plots" / "parcel_overlap_map.png"
INTEGRATED_CSV_PATH = PROJECT_ROOT / "data" / "processed" / "geoland_integrated_records.csv"

# Authentication and role authorization
if not st.session_state.get("authenticated_user"):
    st.warning("Please sign in through the GeoLand login page.")
    st.stop()

current_user = st.session_state.authenticated_user
user_role = current_user.get("role", "")
if user_role not in {"registrar", "survey_officer", "public"}:
    st.error("Access restricted. GIS Analysis is not available for your role.")
    st.stop()

with st.sidebar:
    st.divider()
    st.success("Authenticated")
    st.write("**User:**", current_user.get("full_name", ""))
    st.write("**Role:**", user_role.replace("_", " ").title())

# Page header
st.title("🗺️ GeoLand GIS Analysis")
st.caption("Parcel geometry, spatial overlap detection and GIS/ML integration")
st.warning(
    "Demonstration data notice: parcel geometries use synthetic illustrative "
    "coordinates in EPSG:32643 (UTM Zone 43N). They are not actual cadastral "
    "boundaries or verified land locations. A detected overlap is a screening "
    "indicator for survey review, not proof of fraud or a legal boundary dispute."
)
st.divider()

# Load existing GIS outputs. No files are written or blockchain transactions sent.
gis_path = ANALYSIS_GIS_PATH if ANALYSIS_GIS_PATH.exists() else RAW_GIS_PATH
if not gis_path.exists():
    st.error(
        "GIS GeoPackage not found. Expected one of:\n\n"
        f"- {ANALYSIS_GIS_PATH}\n- {RAW_GIS_PATH}"
    )
    st.stop()

try:
    parcels = gpd.read_file(gis_path)
except Exception as exc:
    st.error(f"Could not read the GIS GeoPackage: {exc}")
    st.stop()

if parcels.empty:
    st.warning("The GIS GeoPackage contains no parcel features.")
    st.stop()
if "parcel_id" not in parcels.columns:
    st.error("The GIS file must contain a parcel_id column.")
    st.stop()

# Use saved overlap flags when present; otherwise calculate in memory.
if "overlap_flag" in parcels.columns:
    parcels["overlap_flag"] = parcels["overlap_flag"].fillna(False).astype(bool)
else:
    parcels["overlap_flag"] = False
    for i in range(len(parcels)):
        geom_a = parcels.geometry.iloc[i]
        if geom_a is None or geom_a.is_empty:
            continue
        for j in range(i + 1, len(parcels)):
            geom_b = parcels.geometry.iloc[j]
            if geom_b is None or geom_b.is_empty:
                continue
            if geom_a.intersection(geom_b).area > 0:
                parcels.loc[parcels.index[i], "overlap_flag"] = True
                parcels.loc[parcels.index[j], "overlap_flag"] = True

if OVERLAP_CSV_PATH.exists():
    try:
        overlap_pairs = pd.read_csv(OVERLAP_CSV_PATH)
    except Exception as exc:
        st.warning(f"Could not read saved overlap report: {exc}")
        overlap_pairs = pd.DataFrame()
else:
    pair_rows = []
    for i in range(len(parcels)):
        geom_a = parcels.geometry.iloc[i]
        if geom_a is None or geom_a.is_empty:
            continue
        for j in range(i + 1, len(parcels)):
            geom_b = parcels.geometry.iloc[j]
            if geom_b is None or geom_b.is_empty:
                continue
            intersection = geom_a.intersection(geom_b)
            area = float(intersection.area)
            if area > 0:
                smaller_area = min(float(geom_a.area), float(geom_b.area))
                pct = (area / smaller_area * 100) if smaller_area else 0
                pair_rows.append({
                    "parcel_id_1": parcels.iloc[i]["parcel_id"],
                    "parcel_id_2": parcels.iloc[j]["parcel_id"],
                    "overlap_area_sqm": round(area, 2),
                    "overlap_percentage": round(pct, 2),
                })
    overlap_pairs = pd.DataFrame(pair_rows, columns=[
        "parcel_id_1", "parcel_id_2", "overlap_area_sqm", "overlap_percentage"
    ])

invalid_count = int((~parcels.geometry.is_valid).sum())
total_parcels = len(parcels)
flagged_count = int(parcels["overlap_flag"].sum())
pair_count = len(overlap_pairs)

# GIS overview
st.header("1. GIS Overview")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Parcels in GIS", total_parcels)
m2.metric("Overlapping pairs", pair_count)
m3.metric("Parcels flagged", flagged_count)
m4.metric("Invalid geometries", invalid_count)

if invalid_count == 0:
    st.success("All parcel geometries in the loaded dataset are valid.")
else:
    st.warning(f"{invalid_count} parcel geometries are marked invalid and need review.")

st.caption(
    f"Loaded GIS source: {gis_path.relative_to(PROJECT_ROOT)}"
    + (f" | CRS: {parcels.crs}" if parcels.crs else " | CRS: not defined")
)
st.divider()

# Parcel map
st.header("2. Parcel Boundary Map")
if parcels.crs is None:
    st.error("The GIS file has no coordinate reference system.")
else:
    try:
        fig, ax = plt.subplots(figsize=(10, 7))
        normal = parcels[~parcels["overlap_flag"]]
        flagged = parcels[parcels["overlap_flag"]]
        if not normal.empty:
            normal.plot(
                ax=ax, facecolor="#DCEBFA", edgecolor="#365A7A",
                linewidth=1.0, label="No overlap detected"
            )
        if not flagged.empty:
            flagged.plot(
                ax=ax, facecolor="#F4A6A6", edgecolor="#9B2525",
                linewidth=1.4, label="Overlap flagged"
            )
        for _, parcel in parcels.iterrows():
            geom = parcel.geometry
            if geom is not None and not geom.is_empty:
                centroid = geom.centroid
                ax.annotate(
                    str(parcel["parcel_id"]).replace("PARCEL_", ""),
                    (centroid.x, centroid.y), ha="center", va="center", fontsize=7
                )
        ax.set_title("GeoLand — Illustrative Parcel Overlap Analysis")
        ax.set_xlabel("Easting (metres)")
        ax.set_ylabel("Northing (metres)")
        ax.set_aspect("equal", adjustable="datalim")
        ax.legend(loc="best")
        ax.grid(True, alpha=0.2)
        fig.tight_layout()
        st.pyplot(fig, use_container_width=True)
        plt.close(fig)
    except Exception as exc:
        st.error(f"Could not render parcel map: {exc}")

if MAP_IMAGE_PATH.exists():
    with st.expander("View map image generated by the GIS analysis script"):
        st.image(str(MAP_IMAGE_PATH), caption="Saved parcel overlap map", use_container_width=True)
st.divider()

# Overlap report
st.header("3. Spatial Overlap Report")
if overlap_pairs.empty:
    st.success("No positive-area parcel overlaps were detected in the loaded report.")
else:
    expected = {"parcel_id_1", "parcel_id_2", "overlap_area_sqm", "overlap_percentage"}
    if expected.issubset(overlap_pairs.columns):
        st.write(
            "The analysis counts positive-area intersections and ignores parcels "
            "that only touch at their boundaries."
        )
    st.dataframe(overlap_pairs, use_container_width=True, hide_index=True)

flagged_parcels = parcels.loc[parcels["overlap_flag"], ["parcel_id"]].copy()
if not flagged_parcels.empty:
    st.subheader("Parcels flagged for spatial review")
    st.dataframe(flagged_parcels, use_container_width=True, hide_index=True)
else:
    st.info("No parcels are currently flagged in the loaded GIS dataset.")
st.divider()

# GIS/ML integration details are limited to registrar and survey officer.
st.header("4. GIS and AI Data Integration")
if user_role == "public":
    st.info("Detailed GIS/ML integration data is restricted to registrar and survey officer roles.")
elif INTEGRATED_CSV_PATH.exists():
    try:
        integrated = pd.read_csv(INTEGRATED_CSV_PATH)
        st.write("This report joins processed ML records with GIS coverage and overlap summaries by parcel ID.")
        if "gis_data_available" in integrated.columns:
            with_gis = int((integrated["gis_data_available"] == 1).sum())
            without_gis = int((integrated["gis_data_available"] == 0).sum())
            a, b, c = st.columns(3)
            a.metric("ML records", len(integrated))
            b.metric("With GIS coverage", with_gis)
            c.metric("Without GIS coverage", without_gis)
        if "gis_overlap_flag" in integrated.columns:
            st.metric(
                "GIS-overlap flagged records",
                int((integrated["gis_overlap_flag"] == 1).sum())
            )
        with st.expander("View integrated GIS and ML records"):
            st.dataframe(integrated, use_container_width=True, hide_index=True)
    except Exception as exc:
        st.warning(f"Could not read the integrated GIS/ML report: {exc}")
else:
    st.info(
        "Integrated GIS/ML report has not been generated. Expected file: "
        "data/processed/geoland_integrated_records.csv. This page does not run "
        "the integration script automatically."
    )

# Read-only report downloads
st.divider()
st.header("5. Download GIS Reports")
download_col1, download_col2 = st.columns(2)
with download_col1:
    if OVERLAP_CSV_PATH.exists():
        st.download_button(
            "Download overlap report (CSV)",
            data=OVERLAP_CSV_PATH.read_bytes(),
            file_name="parcel_overlaps.csv",
            mime="text/csv",
        )
    else:
        st.download_button(
            "Download current overlap report (CSV)",
            data=overlap_pairs.to_csv(index=False),
            file_name="parcel_overlaps.csv",
            mime="text/csv",
        )
with download_col2:
    if INTEGRATED_CSV_PATH.exists() and user_role != "public":
        st.download_button(
            "Download GIS/ML integration (CSV)",
            data=INTEGRATED_CSV_PATH.read_bytes(),
            file_name="geoland_integrated_records.csv",
            mime="text/csv",
        )
    else:
        st.caption("GIS/ML integration download is unavailable for this role or has not been generated.")

st.divider()
st.caption(
    "GeoLand | GIS analysis | Read-only demonstration | Synthetic parcel geometries | "
    "Spatial overlap is not proof of fraud"
)
