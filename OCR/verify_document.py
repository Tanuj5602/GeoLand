
import pandas as pd
import re

from pathlib import Path

# ==========================================
# 1. PROJECT PATHS
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

OCR_PATH = (
    PROJECT_ROOT
    / "OCR"
    / "verification_reports"
    / "ocr_extraction_report.csv"
)

DATABASE_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "land_records_processed.csv"
)

REPORT_FOLDER = (
    PROJECT_ROOT
    / "OCR"
    / "verification_reports"
)

REPORT_FOLDER.mkdir(parents=True, exist_ok=True)

# ==========================================
# 2. LOAD OCR AND LAND RECORD DATA
# ==========================================

ocr_df = pd.read_csv(OCR_PATH)
land_df = pd.read_csv(DATABASE_PATH)

document = ocr_df.iloc[0]

parcel_id = str(document["parcel_id"]).strip()
document_survey = str(document["survey_number"]).strip()

document_owner = str(document["owner_name"]).strip()
document_registration = str(
    document["registration_number"]
).strip()

document_area_text = str(document["land_area"])

# Extract numerical area from OCR text
area_match = re.search(
    r"\d+(?:\.\d+)?",
    document_area_text
)

if not area_match:
    raise ValueError("Could not extract land area from OCR report.")

document_area = float(area_match.group())

# ==========================================
# 3. FIND PARCEL IN LAND RECORD DATABASE
# ==========================================

matching_rows = land_df[
    land_df["parcel_id"].astype(str).str.strip()
    == parcel_id
]

results = []

def add_result(field, document_value, database_value, status, explanation):
    results.append({
        "field": field,
        "document_value": document_value,
        "database_value": database_value,
        "status": status,
        "explanation": explanation
    })

if matching_rows.empty:

    add_result(
        "Parcel ID",
        parcel_id,
        "Not found",
        "MISMATCH",
        "Parcel ID does not exist in the available dataset."
    )

    for field, value in [
        ("Survey number", document_survey),
        ("Land area", document_area),
        ("Owner name", document_owner)
    ]:
        add_result(
            field,
            value,
            "Not available",
            "NOT_VERIFIABLE",
            "Parcel reference record was not found."
        )

else:

    reference = matching_rows.iloc[0]

    # ======================================
    # 4. VERIFY PARCEL ID
    # ======================================

    add_result(
        "Parcel ID",
        parcel_id,
        reference["parcel_id"],
        "MATCH",
        "Parcel ID found in the land-record dataset."
    )

    # ======================================
    # 5. VERIFY SURVEY NUMBER
    # ======================================

    def normalize_survey(value):
        digits = re.findall(r"\d+", str(value))

        if not digits:
            return None

        return str(int(digits[-1]))

    normalized_document_survey = normalize_survey(
        document_survey
    )

    normalized_database_survey = normalize_survey(
        reference["survey_no"]
    )

    if normalized_document_survey == normalized_database_survey:

        survey_status = "MATCH"

        survey_explanation = (
            "Survey numbers match after normalizing leading zeros."
        )

    else:

        survey_status = "MISMATCH"

        survey_explanation = (
            "Survey numbers differ after normalization."
        )

    add_result(
        "Survey number",
        document_survey,
        reference["survey_no"],
        survey_status,
        survey_explanation
    )

    # ======================================
    # 6. VERIFY LAND AREA
    # ======================================

    database_area = float(reference["declared_area"])

    area_difference = abs(
        document_area - database_area
    )

    tolerance = 0.01

    if area_difference <= tolerance:

        area_status = "MATCH"

        area_explanation = (
            f"Area difference is {area_difference:.2f} sqm."
        )

    else:

        area_status = "MISMATCH"

        area_explanation = (
            f"Area difference is {area_difference:.2f} sqm."
        )

    add_result(
        "Land area",
        document_area,
        database_area,
        area_status,
        area_explanation
    )

    # ======================================
    # 7. OWNER NAME VERIFICATION
    # ======================================

    add_result(
        "Owner name",
        document_owner,
        "Not stored in current dataset",
        "NOT_VERIFIABLE",
        (
            "The current dataset contains owner_id, "
            "not owner_name. An authorized owner "
            "reference is required."
        )
    )

    # ======================================
    # 8. OTHER DOCUMENT FIELDS
    # ======================================

    add_result(
        "Registration number",
        document_registration,
        "Not stored in current dataset",
        "NOT_VERIFIABLE",
        "Registration number is not available in the current reference data."
    )

# ==========================================
# 9. CREATE VERIFICATION REPORT
# ==========================================

report_df = pd.DataFrame(results)

print("\n========== GEOLAND DOCUMENT VERIFICATION ==========")

print("Document parcel ID:", parcel_id)

print("\nVerification details:")

print(report_df.to_string(index=False))

# ==========================================
# 10. CALCULATE VERIFICATION SUMMARY
# ==========================================

matches = (report_df["status"] == "MATCH").sum()

mismatches = (
    report_df["status"] == "MISMATCH"
).sum()

not_verifiable = (
    report_df["status"] == "NOT_VERIFIABLE"
).sum()

print("\n========== VERIFICATION SUMMARY ==========")

print("Matching fields:", matches)

print("Mismatching fields:", mismatches)

print("Fields not verifiable:", not_verifiable)

if mismatches > 0:

    print("\nRESULT: RECORD REQUIRES HUMAN REVIEW")

else:

    print("\nRESULT: NO MISMATCH FOUND IN COMPARABLE FIELDS")

print(
    "\nThis comparison does not establish "
    "authenticity or legal ownership."
)

# ==========================================
# 11. SAVE REPORT
# ==========================================

output_file = (
    REPORT_FOLDER / "document_verification_report.csv"
)

report_df.to_csv(
    output_file,
    index=False
)

print("\nVerification report saved at:")
print(output_file)
