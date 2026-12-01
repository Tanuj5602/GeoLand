import hashlib
import json
import re
import sys
from pathlib import Path

import pandas as pd
import pypdfium2 as pdfium
import pytesseract
import streamlit as st
from PIL import Image
from web3 import Web3

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.database.parcel_manager import get_parcel_record

RPC_URL = "http://127.0.0.1:8545"
CONTRACT_ADDRESS = "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1"
ABI_PATH = PROJECT_ROOT / "blockchain" / "artifacts" / "contracts" / "GeoLandRegistry.sol" / "GeoLandRegistry.json"
LAND_RECORDS_FILE = PROJECT_ROOT / "data" / "processed" / "land_records_processed.csv"

TESSERACT_PATH = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
if TESSERACT_PATH.exists():
    pytesseract.pytesseract.tesseract_cmd = str(TESSERACT_PATH)


# AUTHENTICATION AND ROLE AUTHORIZATION
if not st.session_state.get("authenticated_user"):
    st.warning("Please sign in through the GeoLand login page.")
    st.stop()

current_user = st.session_state.authenticated_user
if current_user.get("role") not in {"registrar", "survey_officer"}:
    st.error("Access restricted. Document verification is available to authorized registrars and survey officers.")
    st.stop()

with st.sidebar:
    st.divider()
    st.success("Authenticated")
    st.write("**User:**", current_user.get("full_name", ""))
    st.write("**Role:**", current_user.get("role", "").replace("_", " ").title())


# HELPERS
def connect_blockchain():
    web3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 5}))
    if not web3.is_connected():
        return None, None, "The local Hardhat blockchain is not running."
    if not ABI_PATH.exists():
        return None, None, f"Contract ABI was not found: {ABI_PATH}"
    with ABI_PATH.open("r", encoding="utf-8") as file:
        artifact = json.load(file)
    contract = web3.eth.contract(
        address=Web3.to_checksum_address(CONTRACT_ADDRESS),
        abi=artifact["abi"],
    )
    return web3, contract, None


def parcel_key_for(parcel_id):
    return Web3.keccak(text=parcel_id.strip())


def extract_ocr_field(pattern, text):
    match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
    return match.group(1).strip() if match else "Not found"


def normalize_survey(value):
    digits = re.findall(r"\d+", str(value))
    return str(int(digits[-1])) if digits else None


def parse_area(value):
    match = re.search(r"\d+(?:\.\d+)?", str(value).replace(",", ""))
    return float(match.group()) if match else None


# PAGE HEADER
st.title("📄 GeoLand Document Verification")
st.caption("OCR extraction, land-record field comparison and SHA-256 integrity verification against the blockchain.")
st.info(
    "This is an experimental academic verification tool. A matching hash confirms file integrity against the registered fingerprint; "
    "it does not establish legal ownership or prove that the original document was authentic."
)

web3, contract, blockchain_error = connect_blockchain()
if blockchain_error:
    st.warning(blockchain_error)
else:
    st.success("Connected to the configured GeoLand blockchain contract.")

st.divider()
st.header("1. Upload Land Document")

uploaded_document = st.file_uploader(
    "Upload a land registration document",
    type=["pdf", "png", "jpg", "jpeg"],
    key="geoland_document_verification_upload",
    help="Supported formats: PDF, PNG, JPG and JPEG.",
)

if uploaded_document is None:
    st.info("Upload a land registration document to begin OCR extraction and integrity verification.")
else:
    document_bytes = uploaded_document.getvalue()
    uploaded_hash = hashlib.sha256(document_bytes).hexdigest()
    st.write("**Selected file:**", uploaded_document.name)
    st.write("**File size:**", f"{len(document_bytes):,} bytes")

    if uploaded_document.name.lower().endswith(".pdf"):
        try:
            pdf_document = pdfium.PdfDocument(document_bytes)
            st.info(f"PDF uploaded successfully. Pages: {len(pdf_document)}")
            if len(pdf_document) == 0:
                st.error("The uploaded PDF contains no pages.")
                st.stop()
            preview_image = pdf_document[0].render(scale=1.2).to_pil()
            st.image(preview_image, caption="PDF page 1 preview", use_container_width=True)
        except Exception as exc:
            st.error(f"Unable to preview this PDF: {exc}")
            st.stop()
    else:
        try:
            preview_image = Image.open(uploaded_document).convert("RGB")
            st.image(preview_image, caption=uploaded_document.name, use_container_width=True)
        except Exception as exc:
            st.error(f"Unable to open this image: {exc}")
            st.stop()

    st.divider()
    if st.button("Extract and Verify Document", key="geoland_document_verification_process", type="primary"):
        try:
            with st.spinner("Extracting text from the document..."):
                if uploaded_document.name.lower().endswith(".pdf"):
                    pdf_document = pdfium.PdfDocument(document_bytes)
                    if len(pdf_document) == 0:
                        raise ValueError("The uploaded PDF contains no pages.")
                    # The current demonstration extracts OCR text from page 1.
                    ocr_image = pdf_document[0].render(scale=2).to_pil()
                else:
                    ocr_image = Image.open(uploaded_document).convert("RGB")

                extracted_text = pytesseract.image_to_string(ocr_image, config="--psm 6")

            if not extracted_text.strip():
                raise ValueError("No readable text was found. Try a clearer image or PDF.")

            st.success("Text extraction completed.")
            with st.expander("View extracted document text"):
                st.text(extracted_text)

            document_fields = {
                "Parcel ID": extract_ocr_field(r"(?im)^\s*Parcel\s+ID\b\s*:?\s*(.+?)\s*$", extracted_text),
                "Owner Name": extract_ocr_field(r"(?im)^\s*Owner\s+Name\b\s*:?\s*(.+?)\s*$", extracted_text),
                "Survey Number": extract_ocr_field(r"(?im)^\s*Survey\s+Number\b\s*:?\s*(.+?)\s*$", extracted_text),
                "Land Area": extract_ocr_field(r"(?im)^\s*(?:Land\s+Area|Recorded\s+Area)\b\s*:?\s*(.+?)\s*$", extracted_text),
                "Registration Number": extract_ocr_field(r"(?im)^\s*Registration\s+Number\b\s*:?\s*(.+?)\s*$", extracted_text),
                "Village Name": extract_ocr_field(r"(?im)^\s*Village\s+Name\b\s*:?\s*(.+?)\s*$", extracted_text),
                "Registration Date": extract_ocr_field(r"(?im)^\s*Registration\s+Date\b\s*:?\s*(.+?)\s*$", extracted_text),
            }

            st.subheader("2. Extracted Information")
            fields_df = pd.DataFrame(list(document_fields.items()), columns=["Field", "Extracted Value"])
            st.dataframe(fields_df, use_container_width=True, hide_index=True)

            if not LAND_RECORDS_FILE.exists():
                raise FileNotFoundError(f"Reference dataset was not found: {LAND_RECORDS_FILE}")
            land_df = pd.read_csv(LAND_RECORDS_FILE)
            parcel_id_from_document = document_fields["Parcel ID"]
            results = []

            def add_result(field, document_value, database_value, status, explanation):
                results.append({
                    "Field": field,
                    "Document Value": document_value,
                    "Database Value": database_value,
                    "Status": status,
                    "Explanation": explanation,
                })

            matching_rows = pd.DataFrame()
            if parcel_id_from_document != "Not found":
                live_record = get_parcel_record(parcel_id_from_document.strip())
                if live_record:
                    matching_rows = pd.DataFrame([{
                        "parcel_id": live_record.get("parcel_id"),
                        "survey_no": live_record.get("survey_number"),
                        "declared_area": live_record.get("land_area"),
                        "owner_name": live_record.get("owner_name"),
                    }])
                elif "parcel_id" in land_df.columns:
                    matching_rows = land_df[
                        land_df["parcel_id"].astype(str).str.strip() == parcel_id_from_document.strip()
                    ]

            if parcel_id_from_document == "Not found":
                add_result("Parcel ID", "Not found", "Not checked", "NOT_VERIFIABLE", "The OCR process did not extract a parcel ID.")
                for field in ["Survey Number", "Land Area", "Owner Name", "Registration Number"]:
                    add_result(field, document_fields[field], "Not checked", "NOT_VERIFIABLE", "The parcel ID is required to locate a reference record.")
            elif matching_rows.empty:
                add_result("Parcel ID", parcel_id_from_document, "Not found", "MISMATCH", "The parcel ID was not found in the reference dataset.")
                for field in ["Survey Number", "Land Area", "Owner Name", "Registration Number"]:
                    add_result(field, document_fields[field], "Not available", "NOT_VERIFIABLE", "No matching parcel record was found.")
            else:
                reference = matching_rows.iloc[0]
                add_result("Parcel ID", parcel_id_from_document, reference["parcel_id"], "MATCH", "Parcel ID found in the reference dataset.")

                document_survey = normalize_survey(document_fields["Survey Number"])
                database_survey = normalize_survey(reference.get("survey_no", ""))
                if document_survey is not None and document_survey == database_survey:
                    survey_status = "MATCH"
                    survey_explanation = "Survey numbers match after numeric normalization."
                else:
                    survey_status = "MISMATCH"
                    survey_explanation = "Survey numbers do not match after numeric normalization."
                add_result("Survey number", document_fields["Survey Number"], reference.get("survey_no", "Not available"), survey_status, survey_explanation)

                document_area = parse_area(document_fields["Land Area"])
                database_area = parse_area(reference.get("declared_area", ""))
                if document_area is not None and database_area is not None:
                    area_difference = abs(document_area - database_area)
                    area_status = "MATCH" if area_difference <= 0.01 else "MISMATCH"
                    add_result("Land area", document_area, database_area, area_status, f"Absolute area difference: {area_difference:.2f} sq m.")
                else:
                    add_result("Land area", document_fields["Land Area"], reference.get("declared_area", "Not available"), "NOT_VERIFIABLE", "A numeric area could not be extracted or compared.")

                add_result("Owner name", document_fields["Owner Name"], "Not stored in the current reference dataset", "NOT_VERIFIABLE", "The reference dataset stores owner_id rather than owner_name.")
                add_result("Registration number", document_fields["Registration Number"], "Not stored in the current reference dataset", "NOT_VERIFIABLE", "Registration number is not available in the reference dataset.")

            results_df = pd.DataFrame(results)
            st.divider()
            st.subheader("3. Document Verification Report")
            st.dataframe(results_df, use_container_width=True, hide_index=True)

            matches = int((results_df["Status"] == "MATCH").sum())
            mismatches = int((results_df["Status"] == "MISMATCH").sum())
            not_verifiable = int((results_df["Status"] == "NOT_VERIFIABLE").sum())
            count1, count2, count3 = st.columns(3)
            count1.metric("Matching fields", matches)
            count2.metric("Mismatching fields", mismatches)
            count3.metric("Fields not verifiable", not_verifiable)

            if mismatches:
                st.error("One or more document fields do not match the reference data.")
            elif not_verifiable:
                st.warning("Partial verification: some fields could not be compared.")
            else:
                st.success("All compared fields match the reference data.")

            st.divider()
            st.subheader("4. Document Integrity")
            uploaded_hash = hashlib.sha256(document_bytes).hexdigest()
            st.write("**Uploaded file SHA-256 hash:**")
            st.code(uploaded_hash)
            st.subheader("Blockchain Integrity Verification")

            if web3 is None or contract is None:
                st.warning("Blockchain verification is unavailable because the configured local blockchain is not connected.")
            elif parcel_id_from_document == "Not found":
                st.warning("Blockchain verification cannot proceed because the parcel ID was not extracted from the document.")
            else:
                try:
                    chain_parcel = contract.functions.getParcel(parcel_key_for(parcel_id_from_document)).call()
                    if not chain_parcel[3]:
                        st.error(f"Parcel {parcel_id_from_document} is not registered at the configured blockchain contract.")
                    else:
                        registered_hash = Web3.to_hex(chain_parcel[2]).lower()
                        uploaded_hash_with_prefix = "0x" + uploaded_hash.lower()
                        st.write("**Blockchain parcel ID:**")
                        st.code(chain_parcel[0])
                        st.write("**Registered document hash:**")
                        st.code(registered_hash)
                        if uploaded_hash_with_prefix == registered_hash:
                            st.success("Blockchain hash verification successful: the uploaded file matches the registered hash.")
                        else:
                            st.error("Blockchain hash mismatch: the uploaded file does not match the registered document hash.")
                except Exception as exc:
                    st.warning(f"Blockchain hash verification failed: {exc}")

            st.divider()
            col1, col2 = st.columns(2)
            with col1:
                st.download_button(
                    "Download Verification Report",
                    data=results_df.to_csv(index=False),
                    file_name="geoland_verification_report.csv",
                    mime="text/csv",
                    key="geoland_verification_report_download",
                )
            with col2:
                st.download_button(
                    "Download Extracted Text",
                    data=extracted_text,
                    file_name="geoland_extracted_text.txt",
                    mime="text/plain",
                    key="geoland_extracted_text_download",
                )

            st.info(
                "A matching result does not prove that a document is authentic or establish legal ownership. "
                "A blockchain hash confirms that the uploaded file is byte-for-byte identical to the file whose "
                "hash was registered; it does not validate the legal contents."
            )
        except Exception as exc:
            st.error(f"Document extraction or verification failed: {exc}")

st.divider()
st.caption("GeoLand | Experimental document verification | OCR + SHA-256 + Local Hardhat Blockchain")
