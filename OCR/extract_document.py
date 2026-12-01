
import pytesseract
import re

from PIL import Image
from pathlib import Path

# =====================================
# 1. CONFIGURE TESSERACT
# =====================================

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

# =====================================
# 2. PROJECT PATHS
# =====================================

PROJECT_ROOT = Path(__file__).resolve().parent

IMAGE_PATH = (
    PROJECT_ROOT
    / "sample_documents"
    / "sample_land_document.png"
)

OUTPUT_FOLDER = PROJECT_ROOT / "extracted_text"

OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

# =====================================
# 3. LOAD DOCUMENT IMAGE
# =====================================

if not IMAGE_PATH.exists():
    raise FileNotFoundError(
        f"Document image not found: {IMAGE_PATH}"
    )

image = Image.open(IMAGE_PATH).convert("RGB")

# =====================================
# 4. PERFORM OCR
# =====================================

extracted_text = pytesseract.image_to_string(
    image,
    config="--psm 6"
)

print("\n========== EXTRACTED DOCUMENT TEXT ==========")

print(extracted_text)

# =====================================
# 5. SAVE EXTRACTED TEXT
# =====================================

text_path = OUTPUT_FOLDER / "extracted_document.txt"

text_path.write_text(
    extracted_text,
    encoding="utf-8"
)

# =====================================
# 6. EXTRACT INDIVIDUAL FIELDS
# =====================================

def extract_field(pattern, text):

    match = re.search(
        pattern,
        text,
        flags=re.IGNORECASE
    )

    if match:
        return match.group(1).strip()

    return "Not found"


owner_name = extract_field(
    r"Owner Name:\s*(.+)",
    extracted_text
)

survey_number = extract_field(
    r"Survey Number:\s*(.+)",
    extracted_text
)

land_area = extract_field(
    r"Land Area:\s*(.+)",
    extracted_text
)

registration_number = extract_field(
    r"Registration Number:\s*(.+)",
    extracted_text
)

village_name = extract_field(
    r"Village Name:\s*(.+)",
    extracted_text
)

registration_date = extract_field(
    r"Registration Date:\s*(.+)",
    extracted_text
)

parcel_id = extract_field(
    r"Parcel ID:\s*(.+)",
    extracted_text
)

# =====================================
# 7. DISPLAY EXTRACTED INFORMATION
# =====================================

print("\n========== GEOLAND OCR RESULTS ==========")

print("Owner Name:", owner_name)

print("Survey Number:", survey_number)

print("Land Area:", land_area)

print("Registration Number:", registration_number)

print("Village Name:", village_name)

print("Registration Date:", registration_date)

print("Parcel ID:", parcel_id)

# =====================================
# 8. SAVE FIELD RESULTS
# =====================================

import pandas as pd

result = pd.DataFrame([{
    "owner_name": owner_name,
    "survey_number": survey_number,
    "land_area": land_area,
    "registration_number": registration_number,
    "village_name": village_name,
    "registration_date": registration_date,
    "parcel_id": parcel_id
}])

report_path = (
    PROJECT_ROOT
    / "verification_reports"
    / "ocr_extraction_report.csv"
)

report_path.parent.mkdir(parents=True, exist_ok=True)

result.to_csv(report_path, index=False)

print("\nOCR extraction completed successfully!")

print("Text saved at:", text_path)

print("Field report saved at:", report_path)
