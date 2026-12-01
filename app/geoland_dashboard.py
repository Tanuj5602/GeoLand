"""
GeoLand dashboard
AI-based land-record risk screening with GIS, OCR, and blockchain verification.

Run from the project root:
    streamlit run app/geoland_dashboard.py
"""

import hashlib
import json
import re
from pathlib import Path

import folium
import geopandas as gpd
import joblib
import pandas as pd
import pytesseract
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image
import pypdfium2 as pdfium
from web3 import Web3
# Make the project root available for imports
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.database.auth import authenticate_user
from src.database.db_manager import get_connection

from src.database.parcel_manager import (
    initialize_parcel_table,
    save_parcel_record,
    get_parcel_record,
    get_all_parcels,
    update_parcel_owner,
)

# ---------------------------------------------------------------------
# 1. PROJECT CONFIGURATION
# ---------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

RPC_URL = "http://127.0.0.1:8545"
CONTRACT_ADDRESS = "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1"

ABI_PATH = (
    PROJECT_ROOT
    / "blockchain"
    / "artifacts"
    / "contracts"
    / "GeoLandRegistry.sol"
    / "GeoLandRegistry.json"
)
MODEL_PATH = PROJECT_ROOT / "models" / "geoland_model.pkl"
METRICS_PATH = PROJECT_ROOT / "reports" / "model_metrics.csv"
GIS_FILE = PROJECT_ROOT / "data" / "processed" / "parcel_analysis.gpkg"
OVERLAP_FILE = PROJECT_ROOT / "data" / "processed" / "parcel_overlaps.csv"
LAND_RECORDS_FILE = (
    PROJECT_ROOT / "data" / "processed" / "land_records_processed.csv"
)

TESSERACT_PATH = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
if TESSERACT_PATH.exists():
    pytesseract.pytesseract.tesseract_cmd = str(TESSERACT_PATH)


# ---------------------------------------------------------------------
# 2. CACHED RESOURCE LOADERS
# ---------------------------------------------------------------------

@st.cache_resource
def load_geoland_model():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Model file was not found: {MODEL_PATH}")
    return joblib.load(MODEL_PATH)


@st.cache_resource
def connect_blockchain():
    """Connect to the configured local Hardhat node and deployed contract."""
    web3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 5}))

    if not web3.is_connected():
        return None, None, "The local blockchain node is not running."

    if not ABI_PATH.exists():
        return None, None, f"Contract ABI was not found: {ABI_PATH}"

    with ABI_PATH.open("r", encoding="utf-8") as file:
        artifact = json.load(file)

    contract = web3.eth.contract(
        address=Web3.to_checksum_address(CONTRACT_ADDRESS),
        abi=artifact["abi"],
    )
    return web3, contract, None


# ---------------------------------------------------------------------
# 3. HELPER FUNCTIONS
# ---------------------------------------------------------------------

def parcel_key_for(parcel_id: str) -> bytes:
    return Web3.keccak(text=parcel_id.strip())


def extract_ocr_field(pattern: str, text: str) -> str:
    match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
    return match.group(1).strip() if match else "Not found"


def normalize_survey(value):
    digits = re.findall(r"\d+", str(value))
    if not digits:
        return None
    return str(int(digits[-1]))


def parse_area(value):
    match = re.search(r"\d+(?:\.\d+)?", str(value).replace(",", ""))
    return float(match.group()) if match else None


def safe_bool(value):
    if isinstance(value, bool):
        return value
    if pd.isna(value):
        return False
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def show_blockchain_parcel(parcel_id: str, contract):
    """Display parcel details and its current transfer request, if any."""
    key = parcel_key_for(parcel_id)
    parcel = contract.functions.getParcel(key).call()

    if not parcel[3]:
        st.error(f"Parcel {parcel_id} is not registered on the blockchain.")
        return

    st.success("Parcel found on the blockchain.")
    left, right = st.columns(2)
    left.metric("Parcel ID", parcel[0])
    right.metric("Registration status", "Registered")

    st.subheader("Ownership Information")
    st.write("**Current owner wallet:**", parcel[1])
    st.write("**Registered document hash:**")
    st.code(Web3.to_hex(parcel[2]))

    transfer = contract.functions.getTransferRequest(key).call()
    st.subheader("Ownership Transfer Status")

    if transfer[3]:
        st.warning("A transfer request is pending.")
        st.write("**Proposed new owner:**", transfer[0])
        col_a, col_b = st.columns(2)
        col_a.metric("Buyer approval", "Approved" if transfer[1] else "Pending")
        col_b.metric(
            "Registrar approval",
            "Approved" if transfer[2] else "Pending",
        )
        if transfer[1] and transfer[2]:
            st.info("Both approvals are recorded. The registrar can complete the transfer.")
        elif not transfer[1] and not transfer[2]:
            st.info("The buyer and registrar approvals are still pending.")
        elif not transfer[1]:
            st.info("The buyer's approval is still pending.")
        else:
            st.info("The registrar's approval is still pending.")
    else:
        st.success("There is no pending transfer request for this parcel.")


# ---------------------------------------------------------------------
# 4. PAGE CONFIGURATION AND HEADER
# ---------------------------------------------------------------------

st.set_page_config(
    page_title="GeoLand | Land Record Verification",
    page_icon="🌍",
    layout="wide",
)



# ---------------------------------------------------------------------
# 4A. GEOLAND LOGIN AND SESSION AUTHENTICATION
# ---------------------------------------------------------------------

if "authenticated_user" not in st.session_state:
    st.session_state.authenticated_user = None

if st.session_state.authenticated_user is None:

    st.title("GeoLand Secure Login")
    st.subheader("Land Registry Access Portal")

    st.write(
        "Sign in using your registered GeoLand username and password."
    )

    with st.form("geoland_login_form"):

        login_username = st.text_input(
            "Username",
            placeholder="Enter your username",
        )

        login_password = st.text_input(
            "Password",
            type="password",
            placeholder="Enter your password",
        )

        login_submitted = st.form_submit_button(
            "Sign In",
            type="primary",
            use_container_width=True,
        )

    if login_submitted:

        if not login_username.strip() or not login_password:
            st.error("Enter both username and password.")

        else:
            try:
                authenticated_user = authenticate_user(
                    login_username,
                    login_password,
                )

                if authenticated_user is None:
                    st.error(
                        "Invalid username or password, "
                        "or the account is inactive."
                    )

                else:
                    st.session_state.authenticated_user = (
                        authenticated_user
                    )

                    st.success("Login successful.")
                    st.rerun()

            except Exception as exc:
                st.error(f"Login could not be completed: {exc}")

    st.caption(
        "GeoLand access is restricted to registered application users."
    )

    st.stop()


# ---------------------------------------------------------------------
# 4B. AUTHENTICATED USER INFORMATION AND LOGOUT
# ---------------------------------------------------------------------

current_user = st.session_state.authenticated_user

with st.sidebar:

    st.success("Authenticated")

    st.write("**User:**", current_user["full_name"])

    st.write(
        "**Role:**",
        current_user["role"].replace("_", " ").title(),
    )

    if current_user.get("wallet_address"):
        st.caption(
            "Wallet: " + current_user["wallet_address"]
        )

    if st.button("Logout", use_container_width=True):

        st.session_state.authenticated_user = None
        st.rerun()


with st.container(border=True):
    st.title("🌍 GeoLand")
    st.subheader("AI-Based Land Ownership Fraud Detection")

    st.caption(
        "MACHINE LEARNING  |  GIS  |  OCR  |  BLOCKCHAIN"
    )

    st.markdown(
        """
        Welcome to GeoLand — an experimental platform for
        intelligent land-record screening and blockchain-based
        document verification.

        Explore parcel records, examine land boundaries, detect
        document inconsistencies, and verify document integrity
        through the local blockchain.
        """
    )

# ---------------------------------------------------------------------
# LIVE BLOCKCHAIN PARCEL REGISTRATION
# ---------------------------------------------------------------------

initialize_parcel_table()

# ---------------------------------------------------------------------
# CLEAN MAIN DASHBOARD SUMMARY
# Detailed workflows remain available on their dedicated sidebar pages.
# ---------------------------------------------------------------------

st.divider()
st.header("System Overview")

try:
    dashboard_parcels = get_all_parcels() or []
    dashboard_parcel_count = len(dashboard_parcels)
except Exception as exc:
    dashboard_parcels = []
    dashboard_parcel_count = 0
    st.warning(f"Parcel summary could not be loaded: {exc}")

dashboard_web3, dashboard_contract, dashboard_chain_error = connect_blockchain()

metric_columns = st.columns(4)
metric_columns[0].metric("Registered parcels", dashboard_parcel_count)

if dashboard_web3 is not None:
    metric_columns[1].metric("Blockchain", "Connected")
    metric_columns[2].metric("Chain ID", str(dashboard_web3.eth.chain_id))
    metric_columns[3].metric("Latest block", str(dashboard_web3.eth.block_number))
    st.success("GeoLand is connected to the local blockchain.")
else:
    metric_columns[1].metric("Blockchain", "Disconnected")
    metric_columns[2].metric("Chain ID", "Unavailable")
    metric_columns[3].metric("Latest block", "Unavailable")
    st.warning(dashboard_chain_error or "Blockchain connection unavailable.")

st.divider()
st.header("Recent Parcel Records")

if dashboard_parcels:
    dashboard_df = pd.DataFrame([dict(row) for row in dashboard_parcels])
    preferred_columns = [
        "parcel_id", "owner_name", "survey_number",
        "land_area", "location", "registration_block",
    ]
    visible_columns = [
        column for column in preferred_columns
        if column in dashboard_df.columns
    ]

    if visible_columns:
        dashboard_df = dashboard_df[visible_columns].head(8).rename(
            columns={
                "parcel_id": "Parcel ID",
                "owner_name": "Current Owner",
                "survey_number": "Survey Number",
                "land_area": "Land Area (sq m)",
                "location": "Location",
                "registration_block": "Registration Block",
            }
        )
        st.dataframe(dashboard_df, use_container_width=True, hide_index=True)
    else:
        st.info("Parcel records exist, but no summary columns are available.")
else:
    st.info("No parcel records are currently available.")

st.divider()
st.header("GeoLand Modules")

module_left, module_right = st.columns(2)

with module_left:
    st.markdown("**Land Registration**")
    st.caption("Register parcels through the authorized registrar workflow.")
    st.markdown("**Block Explorer**")
    st.caption("Inspect blocks, transactions, and smart-contract activity.")
    st.markdown("**Parcel History**")
    st.caption("Review parcel-specific blockchain events.")
    st.markdown("**Document Verification**")
    st.caption("Extract document details and verify document integrity.")

with module_right:
    st.markdown("**AI Risk Analysis**")
    st.caption("Screen land records for indicators requiring human review.")
    st.markdown("**GIS Analysis**")
    st.caption("Explore parcel geometries and possible spatial overlaps.")
    st.markdown("**Ownership Transfer**")
    st.caption("Follow the seller, buyer, and registrar approval workflow.")

# st.divider()
# st.header("🏡 Blockchain Operations Centre")
# st.subheader("Live Parcel Registration")
#
# if current_user["role"] != "registrar":
#
#     st.info(
#         "Parcel registration is restricted to authorized registrars."
#     )
#
# else:
#
#     st.write(
#         "Register a new land parcel directly on the GeoLand blockchain."
#     )
#
#     # Verify registrar wallet against the smart contract
#     web3, contract, connection_error = connect_blockchain()
#
#     if connection_error:
#
#         st.error(connection_error)
#
#     elif not current_user.get("wallet_address"):
#
#         st.error("Your registrar account has no linked wallet.")
#
#     else:
#
#         registrar_address = Web3.to_checksum_address(
#             current_user["wallet_address"]
#         )
#
#         contract_registrar = Web3.to_checksum_address(
#             contract.functions.registrar().call()
#         )
#
#         if registrar_address != contract_registrar:
#
#             st.error(
#                 "Your registered wallet is not the authorized "
#                 "smart-contract registrar."
#             )
#
#         elif registrar_address.lower() not in [
#             account.lower() for account in web3.eth.accounts
#         ]:
#
#             st.error(
#                 "The registrar wallet is not available in the "
#                 "local Hardhat accounts."
#             )
#
#         else:
#
#             # Retrieve registered sellers from SQLite
#             connection = get_connection()
#
#             try:
#                 seller_rows = connection.execute(
#                     """
#                     SELECT user_id, full_name, username, wallet_address
#                     FROM users
#                     WHERE role = 'seller'
#                       AND is_active = 1
#                       AND wallet_address IS NOT NULL
#                     ORDER BY full_name
#                     """
#                 ).fetchall()
#
#                 sellers = [dict(row) for row in seller_rows]
#
#             finally:
#                 connection.close()
#
#             if not sellers:
#
#                 st.warning(
#                     "No active seller accounts with linked wallets "
#                     "were found. Register a seller account first."
#                 )
#
#             else:
#
#                 with st.form("live_parcel_registration_form"):
#
#                     parcel_id = st.text_input(
#                         "Parcel ID",
#                         placeholder="Example: PARCEL_1001"
#                     ).strip()
#
#                     seller_labels = {
#                         (
#                             f"{seller['full_name']} "
#                             f"(@{seller['username']}) - "
#                             f"{seller['wallet_address']}"
#                         ): seller
#                         for seller in sellers
#                     }
#
#                     selected_seller_label = st.selectbox(
#                         "Select initial parcel owner",
#                         list(seller_labels.keys())
#                     )
#
#                     selected_seller = seller_labels[
#                         selected_seller_label
#                     ]
#
#                     st.text_input(
#                         "Owner full name",
#                         value=selected_seller["full_name"],
#                         disabled=True
#                     )
#
#                     st.text_input(
#                         "Owner wallet address",
#                         value=selected_seller["wallet_address"],
#                         disabled=True
#                     )
#
#                     survey_number = st.text_input(
#                         "Survey number"
#                     )
#
#                     land_area = st.number_input(
#                         "Land area (square metres)",
#                         min_value=0.01,
#                         value=100.0,
#                         step=1.0
#                     )
#
#                     location = st.text_input(
#                         "Land location"
#                     )
#
#                     uploaded_document = st.file_uploader(
#                         "Upload land ownership document",
#                         type=["pdf", "png", "jpg", "jpeg"]
#                     )
#
#                     register_submitted = st.form_submit_button(
#                         "Register Parcel on Blockchain",
#                         type="primary",
#                         use_container_width=True
#                     )
#
#                 if register_submitted:
#
#                     if not parcel_id:
#
#                         st.error("Parcel ID is required.")
#
#                     elif not survey_number.strip():
#
#                         st.error("Survey number is required.")
#
#                     elif not location.strip():
#
#                         st.error("Land location is required.")
#
#                     elif uploaded_document is None:
#
#                         st.error(
#                             "Please upload the land ownership document."
#                         )
#
#                     else:
#
#                         seller_wallet = Web3.to_checksum_address(
#                             selected_seller["wallet_address"]
#                         )
#
#                         available_accounts = [
#                             account.lower()
#                             for account in web3.eth.accounts
#                         ]
#
#                         if seller_wallet.lower() not in available_accounts:
#
#                             st.error(
#                                 "The selected seller wallet is not "
#                                 "available in the local Hardhat accounts."
#                             )
#
#                         else:
#
#                             parcel_key = Web3.keccak(
#                                 text=parcel_id
#                             )
#
#                             existing_parcel = contract.functions.getParcel(
#                                 parcel_key
#                             ).call()
#
#                             existing_database_record = get_parcel_record(
#                                 parcel_id
#                             )
#
#                             if existing_parcel[3]:
#
#                                 st.error(
#                                     "This parcel ID is already registered "
#                                     "on the blockchain."
#                                 )
#
#                             elif existing_database_record:
#
#                                 st.error(
#                                     "This parcel ID already exists "
#                                     "in the GeoLand database."
#                                 )
#
#                             else:
#
#                                 document_bytes = uploaded_document.getvalue()
#
#                                 document_hash = hashlib.sha256(
#                                     document_bytes
#                                 ).digest()
#
#                                 try:
#
#                                     with st.spinner(
#                                         "Submitting parcel registration "
#                                         "to the blockchain..."
#                                     ):
#
#                                         transaction_hash = (
#                                             contract.functions.registerParcel(
#                                                 parcel_key,
#                                                 parcel_id,
#                                                 seller_wallet,
#                                                 document_hash
#                                             ).transact({
#                                                 "from": registrar_address,
#                                                 "gas": 500000
#                                             })
#                                         )
#
#                                         receipt = (
#                                             web3.eth.wait_for_transaction_receipt(
#                                                 transaction_hash
#                                             )
#                                         )
#
#                                     if receipt["status"] != 1:
#
#                                         st.error(
#                                             "Blockchain registration "
#                                             "transaction failed."
#                                         )
#
#                                     else:
#
#                                         try:
#
#                                             save_parcel_record(
#                                                 parcel_id=parcel_id,
#                                                 owner_user_id=selected_seller[
#                                                     "user_id"
#                                                 ],
#                                                 owner_name=selected_seller[
#                                                     "full_name"
#                                                 ],
#                                                 owner_wallet=seller_wallet,
#                                                 survey_number=survey_number,
#                                                 land_area=land_area,
#                                                 location=location,
#                                                 document_filename=(
#                                                     uploaded_document.name
#                                                 ),
#                                                 document_hash=(
#                                                     document_hash.hex()
#                                                 ),
#                                                 registration_tx_hash=(
#                                                     Web3.to_hex(
#                                                         transaction_hash
#                                                     )
#                                                 ),
#                                                 registration_block=(
#                                                     receipt["blockNumber"]
#                                                 ),
#                                                 registered_by=current_user[
#                                                     "user_id"
#                                                 ]
#                                             )
#
#                                         except Exception as database_error:
#
#                                             st.error(
#                                                 "The blockchain registration "
#                                                 "succeeded, but saving the "
#                                                 "application record failed."
#                                             )
#
#                                             st.exception(database_error)
#
#                                             st.stop()
#
#                                         registered_parcel = (
#                                             contract.functions.getParcel(
#                                                 parcel_key
#                                             ).call()
#                                         )
#
#                                         st.success(
#                                             "Parcel successfully registered "
#                                             "on the GeoLand blockchain!"
#                                         )
#
#                                         st.metric(
#                                             "Registration block",
#                                             receipt["blockNumber"]
#                                         )
#
#                                         st.write("**Parcel ID**")
#                                         st.code(parcel_id)
#
#                                         st.write("**Initial owner**")
#                                         st.write(
#                                             selected_seller["full_name"]
#                                         )
#
#                                         st.write("**Owner wallet**")
#                                         st.code(seller_wallet)
#
#                                         st.write("**Document SHA-256**")
#                                         st.code(
#                                             document_hash.hex()
#                                         )
#
#                                         st.write("**Transaction hash**")
#                                         st.code(
#                                             Web3.to_hex(transaction_hash)
#                                         )
#
#                                         st.write(
#                                             "**Blockchain verification:**",
#                                             (
#                                                 "Confirmed"
#                                                 if registered_parcel[3]
#                                                 else "Not confirmed"
#                                             )
#                                         )
#
#                                         st.balloons()
#
#                                 except Exception as exc:
#
#                                     st.error(
#                                         "Parcel registration could not "
#                                         "be completed."
#                                     )
#
#                                     st.exception(exc)
#
#
#
# # ---------------------------------------------------------------------
# # SELLER PORTAL — LIVE OWNERSHIP TRANSFER REQUEST
# # ---------------------------------------------------------------------
#
# st.divider()
# st.header("🏠 Seller Portal")
# st.subheader("Request Ownership Transfer")
#
# if current_user["role"] != "seller":
#
#     st.info("This section is available to registered sellers.")
#
# else:
#
#     web3, contract, connection_error = connect_blockchain()
#
#     if connection_error:
#         st.error(connection_error)
#
#     elif not current_user.get("wallet_address"):
#         st.error("Your seller account has no linked wallet.")
#
#     else:
#
#         seller_wallet = Web3.to_checksum_address(
#             current_user["wallet_address"]
#         )
#
#         # Retrieve parcels belonging to this seller
#         seller_parcels = [
#             parcel for parcel in get_all_parcels()
#             if parcel["owner_user_id"] == current_user["user_id"]
#         ]
#
#         if not seller_parcels:
#
#             st.warning("You currently have no registered parcels.")
#
#         else:
#
#             # Retrieve active buyers
#             connection = get_connection()
#
#             try:
#                 buyer_rows = connection.execute(
#                     """
#                     SELECT user_id, full_name, username, wallet_address
#                     FROM users
#                     WHERE role = 'buyer'
#                       AND is_active = 1
#                       AND wallet_address IS NOT NULL
#                     ORDER BY full_name
#                     """
#                 ).fetchall()
#
#                 buyers = [dict(row) for row in buyer_rows]
#
#             finally:
#                 connection.close()
#
#             if not buyers:
#
#                 st.warning("No active buyers with linked wallets found.")
#
#             else:
#
#                 with st.form("seller_transfer_request_form"):
#
#                     parcel_options = {
#                         (
#                             f"{parcel['parcel_id']} — "
#                             f"{parcel['owner_name']}"
#                         ): parcel
#                         for parcel in seller_parcels
#                     }
#
#                     selected_parcel_label = st.selectbox(
#                         "Select parcel to transfer",
#                         list(parcel_options.keys())
#                     )
#
#                     selected_parcel = parcel_options[
#                         selected_parcel_label
#                     ]
#
#                     buyer_options = {
#                         (
#                             f"{buyer['full_name']} "
#                             f"(@{buyer['username']})"
#                         ): buyer
#                         for buyer in buyers
#                     }
#
#                     selected_buyer_label = st.selectbox(
#                         "Select proposed buyer",
#                         list(buyer_options.keys())
#                     )
#
#                     selected_buyer = buyer_options[
#                         selected_buyer_label
#                     ]
#
#                     st.text_input(
#                         "Proposed buyer wallet",
#                         value=selected_buyer["wallet_address"],
#                         disabled=True
#                     )
#
#                     submitted = st.form_submit_button(
#                         "Submit Transfer Request",
#                         type="primary",
#                         use_container_width=True
#                     )
#
#                 if submitted:
#
#                     try:
#
#                         buyer_wallet = Web3.to_checksum_address(
#                             selected_buyer["wallet_address"]
#                         )
#
#                         available_accounts = [
#                             account.lower()
#                             for account in web3.eth.accounts
#                         ]
#
#                         if seller_wallet.lower() not in available_accounts:
#
#                             st.error(
#                                 "Seller wallet is not available in "
#                                 "the local Hardhat accounts."
#                             )
#
#                         elif buyer_wallet.lower() not in available_accounts:
#
#                             st.error(
#                                 "Buyer wallet is not available in "
#                                 "the local Hardhat accounts."
#                             )
#
#                         elif seller_wallet.lower() == buyer_wallet.lower():
#
#                             st.error(
#                                 "Seller and buyer must be different."
#                             )
#
#                         else:
#
#                             parcel_id = selected_parcel["parcel_id"]
#
#                             parcel_key = Web3.keccak(
#                                 text=parcel_id
#                             )
#
#                             on_chain_parcel = (
#                                 contract.functions.getParcel(
#                                     parcel_key
#                                 ).call()
#                             )
#
#                             if not on_chain_parcel[3]:
#
#                                 st.error(
#                                     "Parcel is not registered on-chain."
#                                 )
#
#                             elif (
#                                 on_chain_parcel[1].lower()
#                                 != seller_wallet.lower()
#                             ):
#
#                                 st.error(
#                                     "Your wallet is not the current "
#                                     "on-chain owner. Transfer request blocked."
#                                 )
#
#                             else:
#
#                                 existing_request = (
#                                     contract.functions.getTransferRequest(
#                                         parcel_key
#                                     ).call()
#                                 )
#
#                                 if existing_request[3]:
#
#                                     st.warning(
#                                         "A transfer request is already pending."
#                                     )
#
#                                 else:
#
#                                     with st.spinner(
#                                         "Submitting transfer request..."
#                                     ):
#
#                                         tx_hash = (
#                                             contract.functions.requestTransfer(
#                                                 parcel_key,
#                                                 buyer_wallet
#                                             ).transact({
#                                                 "from": seller_wallet,
#                                                 "gas": 500000
#                                             })
#                                         )
#
#                                         receipt = (
#                                             web3.eth.wait_for_transaction_receipt(
#                                                 tx_hash
#                                             )
#                                         )
#
#                                     if receipt["status"] == 1:
#
#                                         updated_request = (
#                                             contract.functions.getTransferRequest(
#                                                 parcel_key
#                                             ).call()
#                                         )
#
#                                         if updated_request[3]:
#
#                                             st.success(
#                                                 "Ownership transfer request "
#                                                 "successfully submitted!"
#                                             )
#
#                                             st.metric(
#                                                 "Transaction block",
#                                                 receipt["blockNumber"]
#                                             )
#
#                                             st.write("**Parcel ID**")
#                                             st.code(parcel_id)
#
#                                             st.write("**Seller**")
#                                             st.write(current_user["full_name"])
#
#                                             st.write("**Proposed buyer**")
#                                             st.write(
#                                                 selected_buyer["full_name"]
#                                             )
#
#                                             st.write("**Transaction hash**")
#                                             st.code(
#                                                 Web3.to_hex(tx_hash)
#                                             )
#
#                                             st.info(
#                                                 "Waiting for buyer and "
#                                                 "registrar decisions."
#                                             )
#
#                                         else:
#
#                                             st.error(
#                                                 "Transaction succeeded, "
#                                                 "but pending status was "
#                                                 "not confirmed."
#                                             )
#
#                                     else:
#
#                                         st.error(
#                                             "Transfer request transaction failed."
#                                         )
#
#                     except Exception as exc:
#
#                         st.error("Transfer request could not be submitted.")
#                         st.exception(exc)
#
#
# # ---------------------------------------------------------------------
# # BUYER PORTAL — LIVE TRANSFER APPROVAL / REJECTION
# # ---------------------------------------------------------------------
#
# st.divider()
# st.header("🧑‍💼 Buyer Portal")
# st.subheader("Incoming Ownership Transfer Requests")
#
# if current_user["role"] != "buyer":
#
#     st.info("This section is available to registered buyers.")
#
# else:
#
#     web3, contract, connection_error = connect_blockchain()
#
#     if connection_error:
#         st.error(connection_error)
#
#     elif not current_user.get("wallet_address"):
#         st.error("Your buyer account has no linked wallet.")
#
#     else:
#
#         buyer_wallet = Web3.to_checksum_address(
#             current_user["wallet_address"]
#         )
#
#         available_accounts = [
#             account.lower() for account in web3.eth.accounts
#         ]
#
#         if buyer_wallet.lower() not in available_accounts:
#
#             st.error(
#                 "Buyer wallet is not available in the local Hardhat accounts."
#             )
#
#         else:
#
#             incoming_requests = []
#
#             for parcel_record in get_all_parcels():
#
#                 parcel_id = parcel_record["parcel_id"]
#                 parcel_key = Web3.keccak(text=parcel_id)
#
#                 try:
#                     parcel = contract.functions.getParcel(
#                         parcel_key
#                     ).call()
#
#                     request = contract.functions.getTransferRequest(
#                         parcel_key
#                     ).call()
#
#                     if (
#                         parcel[3]
#                         and request[3]
#                         and request[0].lower() == buyer_wallet.lower()
#                     ):
#
#                         incoming_requests.append({
#                             "parcel_id": parcel_id,
#                             "parcel": parcel,
#                             "request": request,
#                             "key": parcel_key,
#                             "record": parcel_record,
#                         })
#
#                 except Exception as exc:
#                     st.warning(
#                         f"Could not inspect {parcel_id}: {exc}"
#                     )
#
#             if not incoming_requests:
#
#                 st.success("There are no incoming transfer requests.")
#
#             else:
#
#                 st.success(
#                     f"{len(incoming_requests)} incoming transfer request(s) found."
#                 )
#
#                 for index, item in enumerate(incoming_requests):
#
#                     parcel_id = item["parcel_id"]
#                     request = item["request"]
#                     parcel = item["parcel"]
#                     parcel_key = item["key"]
#
#                     with st.container(border=True):
#
#                         st.markdown(f"### 🏡 {parcel_id}")
#
#                         st.write(
#                             "**Current owner wallet:**",
#                             parcel[1]
#                         )
#
#                         st.write(
#                             "**Proposed buyer:**",
#                             current_user["full_name"]
#                         )
#
#                         st.write(
#                             "**Buyer approval:**",
#                             "Already approved" if request[1] else "Pending"
#                         )
#
#                         st.write(
#                             "**Registrar approval:**",
#                             "Approved" if request[2] else "Pending"
#                         )
#
#                         if request[1]:
#
#                             st.info(
#                                 "You have already approved this request."
#                             )
#
#                         else:
#
#                             with st.form(
#                                 f"buyer_decision_{index}"
#                             ):
#
#                                 decision = st.radio(
#                                     "Your decision",
#                                     ["Approve Transfer", "Reject Transfer"]
#                                 )
#
#                                 rejection_reason = st.text_area(
#                                     "Reason for rejection (required only when rejecting)",
#                                     placeholder="Explain why you are rejecting this transfer."
#                                 )
#
#                                 submitted = st.form_submit_button(
#                                     "Submit Buyer Decision",
#                                     type="primary",
#                                     use_container_width=True
#                                 )
#
#                             if submitted:
#
#                                 try:
#
#                                     if (
#                                         decision == "Reject Transfer"
#                                         and not rejection_reason.strip()
#                                     ):
#
#                                         st.error(
#                                             "Please provide a rejection reason."
#                                         )
#
#                                     else:
#
#                                         with st.spinner(
#                                             "Submitting buyer decision to blockchain..."
#                                         ):
#
#                                             if decision == "Approve Transfer":
#
#                                                 tx_hash = (
#                                                     contract.functions.approveAsBuyer(
#                                                         parcel_key
#                                                     ).transact({
#                                                         "from": buyer_wallet,
#                                                         "gas": 500000
#                                                     })
#                                                 )
#
#                                             else:
#
#                                                 tx_hash = (
#                                                     contract.functions.rejectTransferAsBuyer(
#                                                         parcel_key,
#                                                         rejection_reason.strip()
#                                                     ).transact({
#                                                         "from": buyer_wallet,
#                                                         "gas": 500000
#                                                     })
#                                                 )
#
#                                             receipt = (
#                                                 web3.eth.wait_for_transaction_receipt(
#                                                     tx_hash
#                                                 )
#                                             )
#
#                                         if receipt["status"] == 1:
#
#                                             st.success(
#                                                 f"Buyer decision recorded: {decision}"
#                                             )
#
#                                             st.metric(
#                                                 "Transaction block",
#                                                 receipt["blockNumber"]
#                                             )
#
#                                             st.write("**Transaction hash**")
#                                             st.code(Web3.to_hex(tx_hash))
#
#                                             if decision == "Approve Transfer":
#
#                                                 st.info(
#                                                     "Buyer approval recorded. "
#                                                     "The registrar must still approve."
#                                                 )
#
#                                             else:
#
#                                                 st.warning(
#                                                     "Transfer rejected by buyer. "
#                                                     "Ownership remains unchanged."
#                                                 )
#
#                                         else:
#
#                                             st.error(
#                                                 "Buyer decision transaction failed."
#                                             )
#
#                                 except Exception as exc:
#
#                                     st.error(
#                                         "Could not submit buyer decision."
#                                     )
#                                     st.exception(exc)
#
#
# # ---------------------------------------------------------------------
# # REGISTRAR PORTAL — FINAL TRANSFER APPROVAL / REJECTION
# # ---------------------------------------------------------------------
#
# st.divider()
# st.header("🏛️ Registrar Portal")
# st.subheader("Review Pending Ownership Transfers")
#
# if current_user["role"] != "registrar":
#
#     st.info("This section is available only to authorized registrars.")
#
# else:
#
#     web3, contract, connection_error = connect_blockchain()
#
#     if connection_error:
#         st.error(connection_error)
#
#     else:
#
#         registrar_wallet = Web3.to_checksum_address(
#             current_user["wallet_address"]
#         )
#
#         authorized_registrar = Web3.to_checksum_address(
#             contract.functions.registrar().call()
#         )
#
#         if registrar_wallet.lower() != authorized_registrar.lower():
#
#             st.error("Your wallet is not the authorized smart-contract registrar.")
#
#         elif registrar_wallet.lower() not in [
#             account.lower() for account in web3.eth.accounts
#         ]:
#
#             st.error("Registrar wallet is unavailable in Hardhat.")
#
#         else:
#
#             pending_requests = []
#
#             for parcel_record in get_all_parcels():
#
#                 parcel_id = parcel_record["parcel_id"]
#                 parcel_key = Web3.keccak(text=parcel_id)
#
#                 parcel = contract.functions.getParcel(
#                     parcel_key
#                 ).call()
#
#                 request = contract.functions.getTransferRequest(
#                     parcel_key
#                 ).call()
#
#                 if parcel[3] and request[3]:
#
#                     pending_requests.append({
#                         "parcel_id": parcel_id,
#                         "key": parcel_key,
#                         "parcel": parcel,
#                         "request": request,
#                     })
#
#             if not pending_requests:
#
#                 st.success("There are no pending transfer requests.")
#
#             else:
#
#                 st.success(
#                     f"{len(pending_requests)} transfer request(s) require review."
#                 )
#
#                 for index, item in enumerate(pending_requests):
#
#                     parcel_id = item["parcel_id"]
#                     parcel_key = item["key"]
#                     parcel = item["parcel"]
#                     request = item["request"]
#
#                     with st.container(border=True):
#
#                         st.markdown(f"### 🏡 {parcel_id}")
#
#                         st.write("**Current owner wallet:**", parcel[1])
#                         st.write("**Proposed new owner wallet:**", request[0])
#
#                         st.write(
#                             "**Buyer approval:**",
#                             "Approved" if request[1] else "Pending"
#                         )
#
#                         st.write(
#                             "**Registrar approval:**",
#                             "Approved" if request[2] else "Pending"
#                         )
#
#                         if not request[1]:
#
#                             st.warning(
#                                 "Buyer approval is required before completing this transfer."
#                             )
#
#                         else:
#
#                             st.success("Buyer approval is confirmed.")
#
#                         if request[2]:
#
#                             st.info("Registrar approval is already recorded.")
#
#                         else:
#
#                             with st.form(f"registrar_decision_{index}"):
#
#                                 decision = st.radio(
#                                     "Registrar decision",
#                                     ["Approve Transfer", "Reject Transfer"]
#                                 )
#
#                                 rejection_reason = st.text_area(
#                                     "Rejection reason (required when rejecting)",
#                                     placeholder="Enter the reason for rejection."
#                                 )
#
#                                 submitted = st.form_submit_button(
#                                     "Submit Registrar Decision",
#                                     type="primary",
#                                     use_container_width=True
#                                 )
#
#                             if submitted:
#
#                                 try:
#
#                                     if (
#                                         decision == "Reject Transfer"
#                                         and not rejection_reason.strip()
#                                     ):
#
#                                         st.error("Please enter a rejection reason.")
#
#                                     elif (
#                                         decision == "Approve Transfer"
#                                         and not request[1]
#                                     ):
#
#                                         st.error(
#                                             "Cannot approve until the buyer has approved."
#                                         )
#
#                                     else:
#
#                                         if decision == "Reject Transfer":
#
#                                             with st.spinner(
#                                                 "Recording registrar rejection..."
#                                             ):
#
#                                                 tx_hash = (
#                                                     contract.functions.rejectTransferAsRegistrar(
#                                                         parcel_key,
#                                                         rejection_reason.strip()
#                                                     ).transact({
#                                                         "from": registrar_wallet,
#                                                         "gas": 500000
#                                                     })
#                                                 )
#
#                                                 receipt = web3.eth.wait_for_transaction_receipt(
#                                                     tx_hash
#                                                 )
#
#                                             if receipt["status"] != 1:
#                                                 raise RuntimeError(
#                                                     "Rejection transaction failed."
#                                                 )
#
#                                             st.success(
#                                                 "Transfer rejected by registrar."
#                                             )
#
#                                             st.metric(
#                                                 "Rejection block",
#                                                 receipt["blockNumber"]
#                                             )
#
#                                             st.code(Web3.to_hex(tx_hash))
#
#                                             st.warning(
#                                                 "Ownership remains unchanged."
#                                             )
#
#                                         else:
#
#                                             with st.spinner(
#                                                 "Approving and completing ownership transfer..."
#                                             ):
#
#                                                 approval_tx = (
#                                                     contract.functions.approveAsRegistrar(
#                                                         parcel_key
#                                                     ).transact({
#                                                         "from": registrar_wallet,
#                                                         "gas": 500000
#                                                     })
#                                                 )
#
#                                                 approval_receipt = (
#                                                     web3.eth.wait_for_transaction_receipt(
#                                                         approval_tx
#                                                     )
#                                                 )
#
#                                                 if approval_receipt["status"] != 1:
#                                                     raise RuntimeError(
#                                                         "Registrar approval failed."
#                                                     )
#
#                                                 approved_request = (
#                                                     contract.functions.getTransferRequest(
#                                                         parcel_key
#                                                     ).call()
#                                                 )
#
#                                                 if not (
#                                                     approved_request[1]
#                                                     and approved_request[2]
#                                                 ):
#                                                     raise RuntimeError(
#                                                         "Both approvals were not confirmed."
#                                                     )
#
#                                                 completion_tx = (
#                                                     contract.functions.completeTransfer(
#                                                         parcel_key
#                                                     ).transact({
#                                                         "from": registrar_wallet,
#                                                         "gas": 500000
#                                                     })
#                                                 )
#
#                                                 completion_receipt = (
#                                                     web3.eth.wait_for_transaction_receipt(
#                                                         completion_tx
#                                                     )
#                                                 )
#
#                                                 if completion_receipt["status"] != 1:
#                                                     raise RuntimeError(
#                                                         "Ownership completion failed."
#                                                     )
#
#                                             # Confirm new blockchain owner
#                                             updated_parcel = (
#                                                 contract.functions.getParcel(
#                                                     parcel_key
#                                                 ).call()
#                                             )
#
#                                             new_wallet = Web3.to_checksum_address(
#                                                 updated_parcel[1]
#                                             )
#
#                                             # Find the registered buyer account
#                                             connection = get_connection()
#
#                                             try:
#                                                 buyer_row = connection.execute(
#                                                     """
#                                                     SELECT user_id, full_name
#                                                     FROM users
#                                                     WHERE role = 'buyer'
#                                                       AND lower(wallet_address) = lower(?)
#                                                       AND is_active = 1
#                                                     """,
#                                                     (new_wallet,)
#                                                 ).fetchone()
#
#                                             finally:
#                                                 connection.close()
#
#                                             if buyer_row is None:
#                                                 raise RuntimeError(
#                                                     "Blockchain transfer completed, "
#                                                     "but no matching buyer account "
#                                                     "was found in the application database."
#                                                 )
#
#                                             # Synchronize local parcel owner
#                                             update_parcel_owner(
#                                                 parcel_id=parcel_id,
#                                                 new_owner_user_id=buyer_row["user_id"],
#                                                 new_owner_name=buyer_row["full_name"],
#                                                 new_owner_wallet=new_wallet,
#                                                 transfer_tx_hash=Web3.to_hex(completion_tx)
#                                             )
#
#                                             st.success(
#                                                 "Ownership successfully transferred!"
#                                             )
#
#                                             st.metric(
#                                                 "Registrar approval block",
#                                                 approval_receipt["blockNumber"]
#                                             )
#
#                                             st.metric(
#                                                 "Ownership transfer block",
#                                                 completion_receipt["blockNumber"]
#                                             )
#
#                                             st.write("**Previous owner:**")
#                                             st.code(parcel[1])
#
#                                             st.write("**New owner:**")
#                                             st.write(buyer_row["full_name"])
#                                             st.code(new_wallet)
#
#                                             st.write("**Completion transaction hash:**")
#                                             st.code(Web3.to_hex(completion_tx))
#
#                                             st.balloons()
#
#                                             st.success(
#                                                 "Blockchain and GeoLand database "
#                                                 "ownership records are synchronized."
#                                             )
#
#                                 except Exception as exc:
#
#                                     st.error(
#                                         "Registrar action could not be completed."
#                                     )
#                                     st.exception(exc)
#
# # ---------------------------------------------------------------------
# # 5. BLOCKCHAIN NETWORK AND PARCEL VERIFICATION
# # ---------------------------------------------------------------------
#
# st.divider()
# st.header("Blockchain Network")
#
# web3, contract, blockchain_error = connect_blockchain()
#
# if web3 is None:
#     st.error(blockchain_error)
#     st.caption(
#         "Start the Hardhat node and confirm that the contract address and "
#         "ABI belong to the same local network."
#     )
# else:
#     col1, col2, col3 = st.columns(3)
#     col1.metric("Network chain ID", str(web3.eth.chain_id))
#     col2.metric("Latest block", str(web3.eth.block_number))
#     col3.metric("Connection", "Connected")
#     st.success("GeoLand is connected to the local blockchain.")
#
#     try:
#         registrar_address = contract.functions.registrar().call()
#         st.write("**Authorized registrar:**", registrar_address)
#     except Exception as exc:
#         st.warning(f"Registrar information could not be read: {exc}")
#
#     st.divider()
#     st.header("Land Parcel Verification")
#
#     with st.form("parcel_search_form"):
#         search_parcel_id = st.text_input(
#             "Enter parcel ID",
#             value="PARCEL_0001",
#             help="Enter the parcel ID exactly as it was registered.",
#         ).strip()
#         search_submitted = st.form_submit_button(
#             "Search Parcel",
#             type="primary",
#         )
#
#     if search_submitted:
#         if not search_parcel_id:
#             st.warning("Enter a parcel ID before searching.")
#         else:
#             try:
#                 show_blockchain_parcel(search_parcel_id, contract)
#             except Exception as exc:
#                 st.error(f"Parcel lookup failed: {exc}")
#
#
# # ---------------------------------------------------------------------
# # 5A. BLOCKCHAIN TRANSACTION HISTORY
# # ---------------------------------------------------------------------
#
# st.divider()
# st.header("Blockchain Transaction History")
#
# st.write(
#     "View the recorded smart-contract events for a registered land parcel. "
#     "This section reads blockchain history without submitting transactions."
# )
#
# if web3 is None or contract is None:
#     st.warning("Connect to the blockchain to view transaction history.")
#
# else:
#     with st.form("blockchain_history_form"):
#         history_parcel_id = st.text_input(
#             "Enter parcel ID for transaction history",
#             value="PARCEL_DEMO_0002",
#         ).strip()
#
#         history_submitted = st.form_submit_button(
#             "Retrieve Blockchain History",
#             type="primary",
#         )
#
#     if history_submitted:
#         if not history_parcel_id:
#             st.warning("Enter a parcel ID.")
#         else:
#             try:
#                 event_names = [
#                     "ParcelRegistered",
#                     "TransferRequested",
#                     "BuyerApproved",
#                     "RegistrarApproved",
#                     "OwnershipTransferred",
#                     "DocumentHashUpdated",
#                 ]
#
#                 target_key = parcel_key_for(history_parcel_id)
#                 recorded_events = []
#
#                 with st.spinner("Reading blockchain events..."):
#                     for event_name in event_names:
#                         event_class = getattr(
#                             contract.events,
#                             event_name,
#                         )
#
#                         logs = event_class().get_logs(
#                             from_block=0,
#                             to_block="latest",
#                         )
#
#                         for log in logs:
#                             event_key = log["args"]["parcelKey"]
#
#                             if bytes(event_key) == bytes(target_key):
#                                 recorded_events.append({
#                                     "event": event_name,
#                                     "block": log["blockNumber"],
#                                     "transaction": Web3.to_hex(
#                                         log["transactionHash"]
#                                     ),
#                                     "details": dict(log["args"]),
#                                 })
#
#                 recorded_events.sort(
#                     key=lambda item: item["block"]
#                 )
#
#                 st.subheader(
#                     f"History for {history_parcel_id}"
#                 )
#
#                 col1, col2 = st.columns(2)
#                 col1.metric(
#                     "Recorded events",
#                     len(recorded_events),
#                 )
#                 col2.metric(
#                     "Latest block",
#                     web3.eth.block_number,
#                 )
#
#                 if not recorded_events:
#                     st.info(
#                         "No recorded contract events were found "
#                         "for this parcel."
#                     )
#                 else:
#                     history_rows = []
#
#                     for item in recorded_events:
#                         history_rows.append({
#                             "Event": item["event"],
#                             "Block Number": item["block"],
#                             "Transaction Hash": item["transaction"],
#                         })
#
#                     st.dataframe(
#                         pd.DataFrame(history_rows),
#                         use_container_width=True,
#                         hide_index=True,
#                     )
#
#                     st.subheader("Event Details")
#
#                     for index, item in enumerate(
#                         recorded_events,
#                         start=1,
#                     ):
#                         with st.expander(
#                             f"{index}. {item['event']} "
#                             f"— Block {item['block']}"
#                         ):
#                             st.write(
#                                 "**Transaction hash:**"
#                             )
#                             st.code(item["transaction"])
#
#                             st.write("**Recorded event data:**")
#
#                             for key, value in item["details"].items():
#                                 if isinstance(value, (bytes, bytearray)):
#                                     value = Web3.to_hex(value)
#
#                                 st.write(f"**{key}:** {value}")
#
#                 st.caption(
#                     "This history displays events emitted by the "
#                     "GeoLand smart contract. It is not a complete "
#                     "history of every transaction on the blockchain."
#                 )
#
#             except Exception as exc:
#                 st.error(
#                     f"Could not retrieve blockchain history: {exc}"
#                 )
#
# # ---------------------------------------------------------------------
# # 5B. BLOCKCHAIN SECURITY DEMONSTRATION
# # ---------------------------------------------------------------------
#
# st.divider()
# st.header("Blockchain Security Demonstration")
#
# st.write(
#     "Test smart-contract access controls by simulating unauthorized "
#     "and duplicate operations. These tests use read-only calls and "
#     "do not submit blockchain transactions."
# )
#
# if web3 is None or contract is None:
#     st.warning("Connect to the blockchain to run security tests.")
#
# else:
#     if st.button(
#         "Run Blockchain Security Tests",
#         type="primary",
#         key="run_geoland_security_tests",
#     ):
#         security_results = []
#
#         try:
#             accounts = web3.eth.accounts
#
#             registrar = Web3.to_checksum_address(
#                 contract.functions.registrar().call()
#             )
#             attacker = Web3.to_checksum_address(accounts[2])
#
#             # Test 1: Unauthorized registration
#             new_parcel_id = "SECURITY_TEST_PARCEL_001"
#             new_parcel_key = Web3.keccak(text=new_parcel_id)
#             test_document_hash = Web3.keccak(
#                 text="GeoLand security demonstration document"
#             )
#
#             try:
#                 contract.functions.registerParcel(
#                     new_parcel_key,
#                     new_parcel_id,
#                     attacker,
#                     test_document_hash,
#                 ).call({"from": attacker})
#
#                 security_results.append({
#                     "Test": "Unauthorized parcel registration",
#                     "Result": "FAIL",
#                     "Details": "Unauthorized registration was not rejected.",
#                 })
#
#             except Exception as exc:
#                 error_text = str(exc)
#
#                 if "Only registrar can perform this action" in error_text:
#                     result = "PASS"
#                     details = "Only registrar can register parcels."
#                 else:
#                     result = "INCONCLUSIVE"
#                     details = error_text[:300]
#
#                 security_results.append({
#                     "Test": "Unauthorized parcel registration",
#                     "Result": result,
#                     "Details": details,
#                 })
#
#             # Test 2: Duplicate registration
#             existing_parcel_id = "PARCEL_0001"
#             existing_key = Web3.keccak(text=existing_parcel_id)
#
#             existing_parcel = contract.functions.getParcel(
#                 existing_key
#             ).call()
#
#             if not existing_parcel[3]:
#                 security_results.append({
#                     "Test": "Duplicate parcel registration",
#                     "Result": "INCONCLUSIVE",
#                     "Details": "PARCEL_0001 is not registered.",
#                 })
#             else:
#                 try:
#                     contract.functions.registerParcel(
#                         existing_key,
#                         existing_parcel_id,
#                         registrar,
#                         test_document_hash,
#                     ).call({"from": registrar})
#
#                     security_results.append({
#                         "Test": "Duplicate parcel registration",
#                         "Result": "FAIL",
#                         "Details": "Duplicate registration was not rejected.",
#                     })
#
#                 except Exception as exc:
#                     error_text = str(exc)
#
#                     if "Parcel already registered" in error_text:
#                         result = "PASS"
#                         details = "The contract rejected duplicate registration."
#                     else:
#                         result = "INCONCLUSIVE"
#                         details = error_text[:300]
#
#                     security_results.append({
#                         "Test": "Duplicate parcel registration",
#                         "Result": result,
#                         "Details": details,
#                     })
#
#             # Test 3: Unauthorized ownership transfer
#             buyer = Web3.to_checksum_address(accounts[1])
#
#             try:
#                 contract.functions.requestTransfer(
#                     existing_key,
#                     buyer,
#                 ).call({"from": attacker})
#
#                 security_results.append({
#                     "Test": "Unauthorized ownership transfer",
#                     "Result": "FAIL",
#                     "Details": "Unauthorized transfer request was not rejected.",
#                 })
#
#             except Exception as exc:
#                 error_text = str(exc)
#
#                 if "Only current owner can request transfer" in error_text:
#                     result = "PASS"
#                     details = "Only the current parcel owner can request a transfer."
#                 else:
#                     result = "INCONCLUSIVE"
#                     details = error_text[:300]
#
#                 security_results.append({
#                     "Test": "Unauthorized ownership transfer",
#                     "Result": result,
#                     "Details": details,
#                 })
#
#             # Display results
#             st.subheader("Security Test Results")
#
#             results_df = pd.DataFrame(security_results)
#             st.dataframe(
#                 results_df,
#                 use_container_width=True,
#                 hide_index=True,
#             )
#
#             passed = sum(
#                 item["Result"] == "PASS"
#                 for item in security_results
#             )
#             failed = sum(
#                 item["Result"] == "FAIL"
#                 for item in security_results
#             )
#             inconclusive = sum(
#                 item["Result"] == "INCONCLUSIVE"
#                 for item in security_results
#             )
#
#             col1, col2, col3 = st.columns(3)
#             col1.metric("Passed", passed)
#             col2.metric("Failed", failed)
#             col3.metric("Inconclusive", inconclusive)
#
#             if passed == 3:
#                 st.success("All three blockchain security tests passed.")
#             elif failed > 0:
#                 st.error("One or more security tests failed.")
#             else:
#                 st.warning(
#                     "Some tests were inconclusive. Inspect the details above."
#                 )
#
#             st.info(
#                 "These are simulated read-only contract calls. "
#                 "No transactions were submitted and no parcel records "
#                 "were modified."
#             )
#
#         except Exception as exc:
#             st.error(f"Security demonstration could not run: {exc}")
#
#
#
# # ---------------------------------------------------------------------
# # 5C. BLOCKCHAIN DOCUMENT TAMPERING DETECTION
# # ---------------------------------------------------------------------
#
# st.divider()
# st.header("Document Tampering Detection")
#
# st.write(
#     "Demonstrate how SHA-256 hashing and blockchain records can help "
#     "detect changes to registered land documents."
# )
#
# st.info(
#     "This demonstration uses PARCEL_0001 and its original registered "
#     "sample document. The simulated modification is performed in memory."
# )
#
# if web3 is None or contract is None:
#     st.warning("Connect to the blockchain to run document integrity verification.")
#
# else:
#     if st.button(
#         "Run Document Tampering Detection",
#         type="primary",
#         key="run_document_tampering_demo",
#     ):
#         try:
#             document_path = (
#                 PROJECT_ROOT
#                 / "OCR"
#                 / "sample_documents"
#                 / "sample_land_document.png"
#             )
#
#             if not document_path.exists():
#                 raise FileNotFoundError(
#                     f"Sample document not found: {document_path}"
#                 )
#
#             # Read the original document without modifying it.
#             original_bytes = document_path.read_bytes()
#
#             # Calculate original document SHA-256 hash.
#             original_hash = (
#                 "0x" + hashlib.sha256(original_bytes).hexdigest()
#             )
#
#             # Retrieve the registered parcel from blockchain.
#             parcel_id = "PARCEL_0001"
#             parcel = contract.functions.getParcel(
#                 parcel_key_for(parcel_id)
#             ).call()
#
#             if not parcel[3]:
#                 raise ValueError(
#                     f"{parcel_id} is not registered on the blockchain."
#                 )
#
#             blockchain_hash = Web3.to_hex(parcel[2]).lower()
#
#             original_matches = (
#                 original_hash.lower() == blockchain_hash
#             )
#
#             # Simulate tampering in memory only.
#             tampered_bytes = original_bytes + b"ALTERED"
#
#             tampered_hash = (
#                 "0x" + hashlib.sha256(tampered_bytes).hexdigest()
#             )
#
#             tampered_matches = (
#                 tampered_hash.lower() == blockchain_hash
#             )
#
#             st.subheader("Document Integrity Results")
#
#             st.write("**Parcel ID:**", parcel_id)
#             st.write("**Document:**", document_path.name)
#
#             st.write("**Registered blockchain hash:**")
#             st.code(blockchain_hash)
#
#             st.write("**Original document SHA-256:**")
#             st.code(original_hash)
#
#             if original_matches:
#                 st.success(
#                     "Original document VERIFIED: its hash matches "
#                     "the registered blockchain hash."
#                 )
#             else:
#                 st.error(
#                     "Original document MISMATCH: its hash differs "
#                     "from the registered blockchain hash."
#                 )
#
#             st.divider()
#
#             st.subheader("Simulated Document Tampering")
#
#             st.write(
#                 "A test string (ALTERED) was added to an in-memory "
#                 "copy of the original document."
#             )
#
#             st.write("**Modified document SHA-256:**")
#             st.code(tampered_hash)
#
#             if tampered_matches:
#                 st.warning(
#                     "Modified document hash unexpectedly matches "
#                     "the blockchain reference."
#                 )
#             else:
#                 st.error(
#                     "TAMPERING DETECTED: the modified document hash "
#                     "does not match the registered blockchain hash."
#                 )
#
#             st.divider()
#
#             col1, col2 = st.columns(2)
#             col1.metric(
#                 "Original document",
#                 "MATCH" if original_matches else "MISMATCH",
#             )
#             col2.metric(
#                 "Modified document",
#                 "MATCH" if tampered_matches else "MISMATCH",
#             )
#
#             if original_matches and not tampered_matches:
#                 st.success(
#                     "Demonstration successful: the original document "
#                     "matches the blockchain reference, while the "
#                     "modified copy is detected as different."
#                 )
#
#             st.info(
#                 "SHA-256 detects byte-level changes relative to a "
#                 "registered reference. It does not independently "
#                 "prove the document's legal authenticity or ownership."
#             )
#
#             st.caption(
#                 "No blockchain transactions were submitted. "
#                 "The original document file was not modified."
#             )
#
#         except Exception as exc:
#             st.error(
#                 f"Document tampering demonstration failed: {exc}"
#             )
#
#
#
#
# # ---------------------------------------------------------------------
# # 5D. AUTHORIZED BLOCKCHAIN DOCUMENT HASH UPDATE
# # ---------------------------------------------------------------------
#
# st.divider()
# st.header("Authorized Document Hash Update")
#
# st.write(
#     "Upload a revised land document and record its SHA-256 hash "
#     "on the blockchain through the authorized registrar account."
# )
#
# st.warning(
#     "This operation submits a real blockchain transaction. "
#     "Only the authorized registrar can update a parcel's document hash."
# )
#
# if web3 is None or contract is None:
#     st.warning("Connect to the blockchain before updating a document hash.")
#
# else:
#     try:
#         registrar_address = Web3.to_checksum_address(
#             contract.functions.registrar().call()
#         )
#
#         accounts = web3.eth.accounts
#
#         if (
#             current_user.get("role") == "registrar"
#             and current_user.get("wallet_address")
#         ):
#             sender_address = Web3.to_checksum_address(
#                 current_user["wallet_address"]
#             )
#         else:
#             sender_address = None
#
#         st.write("**Authorized registrar:**", registrar_address)
#
#         if sender_address:
#             st.write("**Connected transaction account:**", sender_address)
#
#         if sender_address is None:
#             st.error(
#                 "Access restricted. Only registrars with a linked wallet "
#                 "can update document hashes."
#             )
#
#         elif sender_address.lower() != registrar_address.lower():
#             st.error(
#                 "Your wallet is not the authorized smart-contract registrar. "
#                 "Document hash updates are disabled."
#             )
#
#         elif sender_address.lower() not in [
#             account.lower() for account in accounts
#         ]:
#             st.error("Registrar wallet is unavailable in Hardhat.")
#
#         else:
#             with st.form("geoland_document_hash_update_form"):
#                 update_parcel_id = st.text_input(
#                     "Parcel ID",
#                     value="PARCEL_DEMO_0002",
#                     help="Enter an already registered parcel ID.",
#                 ).strip()
#
#                 revised_document = st.file_uploader(
#                     "Upload revised land document",
#                     type=["pdf", "png", "jpg", "jpeg"],
#                     help="The SHA-256 hash will be calculated from the uploaded file.",
#                 )
#
#                 confirm_update = st.checkbox(
#                     "I confirm that I want to submit this document hash "
#                     "update to the local blockchain."
#                 )
#
#                 update_submitted = st.form_submit_button(
#                     "Update Document Hash on Blockchain",
#                     type="primary",
#                 )
#
#             if update_submitted:
#                 if not update_parcel_id:
#                     st.error("Enter a parcel ID.")
#
#                 elif revised_document is None:
#                     st.error("Upload a revised document first.")
#
#                 elif not confirm_update:
#                     st.warning(
#                         "Please confirm the blockchain update before proceeding."
#                     )
#
#                 else:
#                     try:
#                         parcel_key = parcel_key_for(update_parcel_id)
#
#                         existing_parcel = contract.functions.getParcel(
#                             parcel_key
#                         ).call()
#
#                         if not existing_parcel[3]:
#                             st.error(
#                                 f"Parcel {update_parcel_id} "
#                                 "is not registered on the blockchain."
#                             )
#
#                         else:
#                             document_bytes = revised_document.getvalue()
#
#                             new_hash_bytes = hashlib.sha256(
#                                 document_bytes
#                             ).digest()
#
#                             new_hash = "0x" + new_hash_bytes.hex()
#
#                             old_hash = Web3.to_hex(
#                                 existing_parcel[2]
#                             ).lower()
#
#                             st.write("**Previous registered hash:**")
#                             st.code(old_hash)
#
#                             st.write("**New document SHA-256 hash:**")
#                             st.code(new_hash)
#
#                             if old_hash == new_hash:
#                                 st.info(
#                                     "The uploaded document already matches "
#                                     "the registered hash. No transaction is needed."
#                                 )
#
#                             else:
#                                 with st.spinner(
#                                     "Submitting transaction and waiting "
#                                     "for blockchain confirmation..."
#                                 ):
#                                     transaction_hash = (
#                                         contract.functions.updateDocumentHash(
#                                             parcel_key,
#                                             new_hash_bytes,
#                                         ).transact({
#                                             "from": sender_address,
#                                         })
#                                     )
#
#                                     receipt = web3.eth.wait_for_transaction_receipt(
#                                         transaction_hash
#                                     )
#
#                                 if receipt["status"] != 1:
#                                     st.error(
#                                         "The blockchain transaction failed."
#                                     )
#
#                                 else:
#                                     updated_parcel = (
#                                         contract.functions.getParcel(
#                                             parcel_key
#                                         ).call()
#                                     )
#
#                                     stored_hash = Web3.to_hex(
#                                         updated_parcel[2]
#                                     ).lower()
#
#                                     st.write("**Transaction hash:**")
#                                     st.code(
#                                         Web3.to_hex(
#                                             receipt["transactionHash"]
#                                         )
#                                     )
#
#                                     st.metric(
#                                         "Transaction block",
#                                         receipt["blockNumber"],
#                                     )
#
#                                     if stored_hash == new_hash:
#                                         st.success(
#                                             "Document hash successfully "
#                                             "updated and verified on blockchain."
#                                         )
#                                     else:
#                                         st.error(
#                                             "Transaction was confirmed, "
#                                             "but the stored hash did not "
#                                             "match the uploaded document."
#                                         )
#
#                     except Exception as exc:
#                         st.error(
#                             f"Document hash update failed: {exc}"
#                         )
#
#     except Exception as exc:
#         st.error(
#             f"Could not prepare the authorized update: {exc}"
#         )
#
#
#
# # ---------------------------------------------------------------------
# # 5E. AUTHORIZED LAND PARCEL REGISTRATION
# # ---------------------------------------------------------------------
#
# st.divider()
# st.header("Land Parcel Registration")
#
# st.write(
#     "Register a new land parcel on the GeoLand blockchain. "
#     "Only the authorized registrar can perform registration."
# )
#
# if web3 is None or contract is None:
#     st.warning("Connect to the blockchain to register a parcel.")
#
# else:
#     try:
#         registrar = Web3.to_checksum_address(
#             contract.functions.registrar().call()
#         )
#
#         accounts = web3.eth.accounts
#
#         if (
#             current_user.get("role") == "registrar"
#             and current_user.get("wallet_address")
#         ):
#             sender = Web3.to_checksum_address(
#                 current_user["wallet_address"]
#             )
#         else:
#             sender = None
#
#         st.write("**Authorized registrar:**", registrar)
#
#         if sender is None:
#             st.error(
#                 "Access restricted. Only registrars with a linked wallet "
#                 "can register land parcels."
#             )
#
#         elif sender.lower() != registrar.lower():
#             st.error(
#                 "Your wallet is not the authorized smart-contract registrar. "
#                 "Registration is disabled."
#             )
#
#         elif sender.lower() not in [
#             account.lower() for account in accounts
#         ]:
#             st.error("Registrar wallet is unavailable in Hardhat.")
#
#         else:
#             st.success("Authorized registrar account verified.")
#
#
#             with st.form("geoland_parcel_registration_form"):
#
#                 new_parcel_id = st.text_input(
#                     "New Parcel ID",
#                     placeholder="Example: MH-PUNE-2026-001",
#                     help="Enter a unique parcel identification number.",
#                 ).strip()
#
#                 initial_owner = st.selectbox(
#                     "Select initial parcel owner",
#                     options=[
#                         Web3.to_checksum_address(account)
#                         for account in accounts
#                     ],
#                     index=0,
#                 )
#
#                 new_parcel_document = st.file_uploader(
#                     "Upload original land document",
#                     type=["pdf", "png", "jpg", "jpeg"],
#                 )
#
#                 registration_confirm = st.checkbox(
#                     "I confirm that I am authorized to register "
#                     "this parcel and its document."
#                 )
#
#                 register_submitted = st.form_submit_button(
#                     "Register Land Parcel on Blockchain",
#                     type="primary",
#                 )
#
#             if register_submitted:
#
#                 if not new_parcel_id:
#                     st.error("Please enter a parcel ID.")
#
#                 elif len(new_parcel_id) > 100:
#                     st.error("Parcel ID must not exceed 100 characters.")
#
#                 elif new_parcel_document is None:
#                     st.error("Please upload the original land document.")
#
#                 elif not registration_confirm:
#                     st.warning("Please confirm the registration.")
#
#                 else:
#                     try:
#                         parcel_key = parcel_key_for(new_parcel_id)
#
#                         existing = contract.functions.getParcel(
#                             parcel_key
#                         ).call()
#
#                         if existing[3]:
#                             st.error(
#                                 f"Parcel ID {new_parcel_id} "
#                                 "is already registered."
#                             )
#
#                         else:
#                             document_bytes = (
#                                 new_parcel_document.getvalue()
#                             )
#
#                             document_hash = hashlib.sha256(
#                                 document_bytes
#                             ).digest()
#
#                             st.write("**Document SHA-256 hash:**")
#                             st.code("0x" + document_hash.hex())
#
#                             with st.spinner(
#                                 "Submitting parcel registration..."
#                             ):
#                                 tx_hash = contract.functions.registerParcel(
#                                     parcel_key,
#                                     new_parcel_id,
#                                     Web3.to_checksum_address(initial_owner),
#                                     document_hash,
#                                 ).transact({
#                                     "from": sender,
#                                     "gas": 500000,
#                                 })
#
#                                 receipt = (
#                                     web3.eth.wait_for_transaction_receipt(
#                                         tx_hash
#                                     )
#                                 )
#
#                             if receipt["status"] != 1:
#                                 st.error(
#                                     "Parcel registration transaction failed."
#                                 )
#
#                             else:
#                                 registered = (
#                                     contract.functions.getParcel(
#                                         parcel_key
#                                     ).call()
#                                 )
#
#                                 if registered[3]:
#                                     st.success(
#                                         "Land parcel successfully "
#                                         "registered on the blockchain!"
#                                     )
#
#                                     st.write(
#                                         "**Registered parcel ID:**",
#                                         registered[0],
#                                     )
#                                     st.write(
#                                         "**Initial owner:**",
#                                         registered[1],
#                                     )
#                                     st.write(
#                                         "**Transaction hash:**"
#                                     )
#                                     st.code(
#                                         Web3.to_hex(
#                                             receipt["transactionHash"]
#                                         )
#                                     )
#                                     st.metric(
#                                         "Registration block",
#                                         receipt["blockNumber"],
#                                     )
#                                     st.success(
#                                         "On-chain parcel registration verified."
#                                     )
#
#                                 else:
#                                     st.error(
#                                         "Transaction was confirmed, "
#                                         "but parcel verification failed."
#                                     )
#
#                     except Exception as exc:
#                         st.error(
#                             f"Parcel registration failed: {exc}"
#                         )
#
#     except Exception as exc:
#         st.error(
#             f"Could not initialize parcel registration: {exc}"
#         )
#
#
#
# # ---------------------------------------------------------------------
# # 6. MACHINE-LEARNING LAND RISK SCREENING
# # ---------------------------------------------------------------------
#
# # ---------------------------------------------------------------------
# # 6. MACHINE-LEARNING LAND RISK SCREENING
# # ---------------------------------------------------------------------
#
# st.divider()
# st.header("AI-Based Land Risk Detection")
# st.write(
#     "Enter land-record information to estimate whether the record should "
#     "be flagged for further human review."
# )
#
# try:
#     model = load_geoland_model()
#
#     with st.form("geoland_ai_prediction"):
#         st.subheader("Land Record Details")
#         col1, col2 = st.columns(2)
#
#         with col1:
#             declared_area = st.number_input(
#                 "Declared land area (sq m)",
#                 min_value=0.000001,
#                 value=5000.0,
#                 step=100.0,
#             )
#             measured_area = st.number_input(
#                 "Measured land area (sq m)",
#                 min_value=0.000001,
#                 value=4980.0,
#                 step=100.0,
#             )
#             transfer_count = st.number_input(
#                 "Transfers in the last 12 months",
#                 min_value=0,
#                 value=1,
#                 step=1,
#             )
#             boundary_overlap = st.number_input(
#                 "Boundary overlap (%)",
#                 min_value=0.0,
#                 max_value=100.0,
#                 value=0.5,
#                 step=0.5,
#             )
#
#         with col2:
#             doc_hash_match = st.selectbox(
#                 "Does the document hash match the reference?",
#                 ["Yes", "No"],
#             )
#             owner_name_match = st.selectbox(
#                 "Does the owner name match the available records?",
#                 ["Yes", "No"],
#             )
#
#         prediction_submitted = st.form_submit_button(
#             "Analyze Land Record",
#             type="primary",
#         )
#
#     if prediction_submitted:
#         area_mismatch_pct = (
#             abs(declared_area - measured_area) / measured_area
#         ) * 100.0
#
#         record = pd.DataFrame(
#             [
#                 {
#                     "declared_area": declared_area,
#                     "measured_area": measured_area,
#                     "transfer_count_12m": transfer_count,
#                     "boundary_overlap_pct": boundary_overlap,
#                     "doc_hash_match": 1 if doc_hash_match == "Yes" else 0,
#                     "owner_name_match": 1 if owner_name_match == "Yes" else 0,
#                     "area_mismatch_pct": area_mismatch_pct,
#                 }
#             ]
#         )
#
#         prediction = int(model.predict(record)[0])
#         risk_score = float(model.predict_proba(record)[0][1]) * 100.0
#
#         st.subheader("AI Analysis Results")
#         col1, col2 = st.columns(2)
#         col1.metric("Model risk score", f"{risk_score:.2f}%")
#         col2.metric("Area mismatch", f"{area_mismatch_pct:.2f}%")
#
#         if prediction == 1:
#             st.error("Flag for human review")
#             st.write(
#                 "The model classified this record as suspicious. "
#                 "Review the source documents and supporting records."
#             )
#         else:
#             st.success("Not flagged by the model")
#             st.write(
#                 "The model classified this record as normal. "
#                 "A non-flagged result does not guarantee that the record is valid."
#             )
#
#         st.subheader("Model Input Features")
#         st.dataframe(record, use_container_width=True, hide_index=True)
#         st.info(
#             "This experimental model provides a screening signal only. "
#             "It does not prove fraud, establish legal ownership, or replace "
#             "verification by an authorized professional."
#         )
#
# except Exception as exc:
#     st.error(f"The machine-learning model could not be loaded or used: {exc}")
#
#
# # ---------------------------------------------------------------------
# # 7. MODEL EVALUATION
# # ---------------------------------------------------------------------
#
# st.divider()
# st.header("Machine Learning Model Performance")
#
# if METRICS_PATH.exists():
#     try:
#         metrics = pd.read_csv(METRICS_PATH)
#         if metrics.empty:
#             st.warning("The model evaluation file contains no results.")
#         else:
#             result = metrics.iloc[0]
#             st.write("**Selected model:**", result.get("Selected Model", "Not specified"))
#
#             metric_columns = st.columns(3)
#             metric_names = [
#                 ("Accuracy", "Accuracy"),
#                 ("Precision", "Precision"),
#                 ("Recall", "Recall"),
#                 ("F1 Score", "F1 Score"),
#                 ("PR-AUC", "PR AUC"),
#                 ("ROC-AUC", "ROC AUC"),
#             ]
#
#             for index, (label, column_name) in enumerate(metric_names):
#                 if column_name in metrics.columns and pd.notna(result[column_name]):
#                     value = float(result[column_name])
#                     formatted = f"{value * 100:.2f}%" if label in {
#                         "Accuracy", "Precision", "Recall", "F1 Score"
#                     } else f"{value:.4f}"
#                     metric_columns[index % 3].metric(label, formatted)
#
#             st.caption(
#                 "These results were obtained from the synthetic test dataset. "
#                 "They should not be interpreted as validated real-world "
#                 "fraud-detection performance."
#             )
#     except Exception as exc:
#         st.warning(f"Model evaluation results could not be displayed: {exc}")
# else:
#     st.warning("The model evaluation report was not found.")
#
#
# # ---------------------------------------------------------------------
# # 8. GIS PARCEL ANALYSIS
# # ---------------------------------------------------------------------
#
# st.divider()
# st.header("GIS-Based Land Parcel Analysis")
# st.write(
#     "Explore parcel boundaries, review parcel attributes, and inspect "
#     "possible spatial overlaps."
# )
#
# try:
#     if not GIS_FILE.exists():
#         raise FileNotFoundError(f"GIS data file was not found: {GIS_FILE}")
#     if not OVERLAP_FILE.exists():
#         raise FileNotFoundError(f"Overlap report was not found: {OVERLAP_FILE}")
#
#     parcels = gpd.read_file(GIS_FILE)
#     overlaps = pd.read_csv(OVERLAP_FILE)
#
#     required_columns = {
#         "parcel_id",
#         "geometry",
#         "geometry_valid",
#         "overlap_flag",
#     }
#     missing = required_columns.difference(parcels.columns)
#     if missing:
#         raise ValueError(f"GIS data is missing required columns: {sorted(missing)}")
#     if parcels.empty:
#         raise ValueError("The GIS file contains no parcel records.")
#     if parcels.crs is None:
#         raise ValueError("The GIS data does not define a coordinate reference system.")
#
#     total_parcels = len(parcels)
#     valid_parcels = int(parcels["geometry_valid"].apply(safe_bool).sum())
#     overlap_pairs = len(overlaps)
#     flagged_parcels = int(parcels["overlap_flag"].apply(safe_bool).sum())
#
#     st.subheader("GIS Analysis Summary")
#     c1, c2, c3, c4 = st.columns(4)
#     c1.metric("Total parcels", total_parcels)
#     c2.metric("Valid geometries", valid_parcels)
#     c3.metric("Overlapping pairs", overlap_pairs)
#     c4.metric("Parcels flagged", flagged_parcels)
#
#     st.write("**Coordinate reference system:**", str(parcels.crs))
#
#     st.subheader("Detected Parcel Overlaps")
#     if overlaps.empty:
#         st.success("No parcel overlaps were listed in the overlap report.")
#     else:
#         st.dataframe(overlaps, use_container_width=True, hide_index=True)
#
#     # Create a web map in geographic coordinates.
#     parcels_map = parcels.to_crs(epsg=4326).copy()
#     geographic_center = parcels_map.geometry.union_all().centroid
#
#     parcel_map = folium.Map(
#         location=[geographic_center.y, geographic_center.x],
#         zoom_start=16,
#         tiles="OpenStreetMap",
#     )
#
#     def parcel_style(feature):
#         overlap = safe_bool(feature["properties"].get("overlap_flag", False))
#         if overlap:
#             return {
#                 "fillColor": "red",
#                 "color": "darkred",
#                 "weight": 2,
#                 "fillOpacity": 0.55,
#             }
#         return {
#             "fillColor": "blue",
#             "color": "darkblue",
#             "weight": 1,
#             "fillOpacity": 0.35,
#         }
#
#     tooltip_fields = [
#         field
#         for field in [
#             "parcel_id",
#             "owner_id",
#             "declared_area_sqm",
#             "measured_area_sqm",
#             "overlap_flag",
#         ]
#         if field in parcels_map.columns
#     ]
#     tooltip_aliases = {
#         "parcel_id": "Parcel ID:",
#         "owner_id": "Owner ID:",
#         "declared_area_sqm": "Declared area (sq m):",
#         "measured_area_sqm": "Measured area (sq m):",
#         "overlap_flag": "Overlap detected:",
#     }
#
#     folium.GeoJson(
#         parcels_map.to_json(),
#         name="Land parcels",
#         style_function=parcel_style,
#         tooltip=folium.GeoJsonTooltip(
#             fields=tooltip_fields,
#             aliases=[tooltip_aliases[field] for field in tooltip_fields],
#             localize=True,
#         ),
#     ).add_to(parcel_map)
#     folium.LayerControl().add_to(parcel_map)
#
#     st.subheader("Interactive Land Parcel Map")
#     st.caption(
#         "Red polygons indicate detected spatial overlaps. Blue polygons "
#         "have no detected overlap in this analysis."
#     )
#     components.html(
#         parcel_map.get_root().render(),
#         height=600,
#         scrolling=False,
#     )
#
#     st.subheader("Parcel Information")
#     parcel_ids = parcels["parcel_id"].astype(str).tolist()
#     selected_parcel = st.selectbox(
#         "Select a parcel to inspect",
#         parcel_ids,
#         key="gis_parcel_selector_clean",
#     )
#     selected_row = parcels[
#         parcels["parcel_id"].astype(str) == selected_parcel
#     ].iloc[0]
#
#     info_left, info_right = st.columns(2)
#     info_left.write(f"**Parcel ID:** {selected_row.get('parcel_id', 'Not available')}")
#     info_left.write(f"**Owner ID:** {selected_row.get('owner_id', 'Not available')}")
#     info_right.write(
#         f"**Declared area:** {selected_row.get('declared_area_sqm', 'Not available')} sq m"
#     )
#     info_right.write(
#         f"**Measured area:** {selected_row.get('measured_area_sqm', 'Not available')} sq m"
#     )
#
#     if safe_bool(selected_row.get("overlap_flag", False)):
#         st.warning(
#             "A spatial overlap was detected for this parcel. "
#             "Further survey and record review is recommended."
#         )
#     else:
#         st.success("No spatial overlap was detected for this parcel.")
#
#     st.download_button(
#         "Download GIS Overlap Report",
#         data=overlaps.to_csv(index=False),
#         file_name="geoland_parcel_overlaps.csv",
#         mime="text/csv",
#         key="gis_overlap_download_clean",
#     )
#
#     st.info(
#         "A geometric overlap is not proof of fraud or illegal ownership. "
#         "Survey errors, outdated maps, and legitimate boundary arrangements "
#         "may also produce overlapping geometries."
#     )
#
# except Exception as exc:
#     st.error(f"GIS analysis could not be displayed: {exc}")
#
#
# # ---------------------------------------------------------------------
# # 9. OCR DOCUMENT EXTRACTION AND VERIFICATION
# # ---------------------------------------------------------------------
#
# st.divider()
# st.header("Land Document OCR Verification")
# st.write(
#     "Upload a land-record image. GeoLand will extract visible text, compare "
#     "selected fields with the available reference dataset, and check the "
#     "document's SHA-256 hash against the blockchain record."
# )
#
#
# uploaded_document = st.file_uploader(
#     "Upload a land registration document",
#     type=["pdf", "png", "jpg", "jpeg"],
#     key="geoland_ocr_upload_clean",
#     help="Supported formats: PDF, PNG, JPG, and JPEG.",
# )
#
# if uploaded_document is not None:
#     st.subheader("Uploaded Document")
#
#     document_bytes = uploaded_document.getvalue()
#     uploaded_hash = hashlib.sha256(document_bytes).hexdigest()
#
#     if uploaded_document.name.lower().endswith(".pdf"):
#         pdf_document = pdfium.PdfDocument(document_bytes)
#
#         st.info(
#             f"PDF uploaded successfully. Pages: {len(pdf_document)}"
#         )
#
#         if len(pdf_document) > 0:
#             preview_image = pdf_document[0].render(scale=1.2).to_pil()
#             st.image(
#                 preview_image,
#                 caption="PDF page 1 preview",
#                 use_container_width=True,
#             )
#     else:
#         image = Image.open(uploaded_document).convert("RGB")
#         st.image(
#             image,
#             caption=uploaded_document.name,
#             use_container_width=True,
#         )
#
#
#     if st.button(
#         "Extract and Verify Document",
#         key="geoland_ocr_process_clean",
#         type="primary",
#     ):
#         try:
#
#             document_bytes = uploaded_document.getvalue()
#             uploaded_hash = hashlib.sha256(document_bytes).hexdigest()
#
#             with st.spinner("Extracting text from the document..."):
#
#                 if uploaded_document.name.lower().endswith(".pdf"):
#
#                     pdf_document = pdfium.PdfDocument(document_bytes)
#
#                     if len(pdf_document) == 0:
#                         raise ValueError("The uploaded PDF contains no pages.")
#
#                     # Extract text from the first page for this demonstration.
#                     image = pdf_document[0].render(scale=2).to_pil()
#
#                 else:
#
#                     image = Image.open(uploaded_document).convert("RGB")
#
#                 extracted_text = pytesseract.image_to_string(
#                     image,
#                     config="--psm 6",
#                 )
#
#
#             if not extracted_text.strip():
#                 raise ValueError(
#                     "No readable text was found. Try a clearer image."
#                 )
#
#             st.success("Text extraction completed.")
#             with st.expander("View extracted document text"):
#                 st.text(extracted_text)
#
#
#
#             document_fields = {
#                 "Parcel ID": extract_ocr_field(
#                     r"(?im)^\s*Parcel\s+ID\b\s*:?\s*(.+?)\s*$", extracted_text
#                 ),
#                 "Owner Name": extract_ocr_field(
#                     r"(?im)^\s*Owner\s+Name\b\s*:?\s*(.+?)\s*$", extracted_text
#                 ),
#                 "Survey Number": extract_ocr_field(
#                     r"(?im)^\s*Survey\s+Number\b\s*:?\s*(.+?)\s*$", extracted_text
#                 ),
#                 "Land Area": extract_ocr_field(
#                     r"(?im)^\s*(?:Land\s+Area|Recorded\s+Area)\b\s*:?\s*(.+?)\s*$",
#                     extracted_text,
#                 ),
#                 "Registration Number": extract_ocr_field(
#                     r"(?im)^\s*Registration\s+Number\b\s*:?\s*(.+?)\s*$",
#                     extracted_text,
#                 ),
#                 "Village Name": extract_ocr_field(
#                     r"(?im)^\s*Village\s+Name\b\s*:?\s*(.+?)\s*$", extracted_text
#                 ),
#                 "Registration Date": extract_ocr_field(
#                     r"(?im)^\s*Registration\s+Date\b\s*:?\s*(.+?)\s*$",
#                     extracted_text,
#                 ),
#             }
#
#
#
#             st.subheader("Extracted Information")
#             fields_df = pd.DataFrame(
#                 list(document_fields.items()),
#                 columns=["Field", "Extracted Value"],
#             )
#             st.dataframe(fields_df, use_container_width=True, hide_index=True)
#
#             if not LAND_RECORDS_FILE.exists():
#                 raise FileNotFoundError(
#                     f"Reference dataset was not found: {LAND_RECORDS_FILE}"
#                 )
#
#             land_df = pd.read_csv(LAND_RECORDS_FILE)
#             parcel_id_from_document = document_fields["Parcel ID"]
#
#             results = []
#
#             def add_result(field, document_value, database_value, status, explanation):
#                 results.append(
#                     {
#                         "Field": field,
#                         "Document Value": document_value,
#                         "Database Value": database_value,
#                         "Status": status,
#                         "Explanation": explanation,
#                     }
#                 )
#
#
#             matching_rows = pd.DataFrame()
#
#             if parcel_id_from_document != "Not found":
#
#                 # First, check the live SQLite parcel registry.
#                 live_record = get_parcel_record(parcel_id_from_document.strip())
#
#                 if live_record:
#
#                     matching_rows = pd.DataFrame([{
#                         "parcel_id": live_record.get("parcel_id"),
#                         "survey_no": live_record.get("survey_number"),
#                         "declared_area": live_record.get("land_area"),
#                         "owner_name": live_record.get("owner_name"),
#                     }])
#
#                 # If not registered in SQLite, use the CSV reference dataset.
#                 elif "parcel_id" in land_df.columns:
#
#                     matching_rows = land_df[
#                         land_df["parcel_id"].astype(str).str.strip()
#                         == parcel_id_from_document.strip()
#                     ]
#
#
#             if parcel_id_from_document == "Not found":
#                 add_result(
#                     "Parcel ID",
#                     "Not found",
#                     "Not checked",
#                     "NOT_VERIFIABLE",
#                     "The OCR process did not extract a parcel ID.",
#                 )
#                 for field in [
#                     "Survey Number",
#                     "Land Area",
#                     "Owner Name",
#                     "Registration Number",
#                 ]:
#                     add_result(
#                         field,
#                         document_fields[field],
#                         "Not checked",
#                         "NOT_VERIFIABLE",
#                         "The parcel ID is required to locate a reference record.",
#                     )
#             elif matching_rows.empty:
#                 add_result(
#                     "Parcel ID",
#                     parcel_id_from_document,
#                     "Not found",
#                     "MISMATCH",
#                     "The parcel ID was not found in the reference dataset.",
#                 )
#                 for field in [
#                     "Survey Number",
#                     "Land Area",
#                     "Owner Name",
#                     "Registration Number",
#                 ]:
#                     add_result(
#                         field,
#                         document_fields[field],
#                         "Not available",
#                         "NOT_VERIFIABLE",
#                         "No matching parcel record was found.",
#                     )
#             else:
#                 reference = matching_rows.iloc[0]
#                 add_result(
#                     "Parcel ID",
#                     parcel_id_from_document,
#                     reference["parcel_id"],
#                     "MATCH",
#                     "Parcel ID found in the reference dataset.",
#                 )
#
#                 document_survey = normalize_survey(
#                     document_fields["Survey Number"]
#                 )
#                 database_survey = normalize_survey(reference.get("survey_no", ""))
#
#                 if document_survey is not None and document_survey == database_survey:
#                     survey_status = "MATCH"
#                     survey_explanation = "Survey numbers match after numeric normalization."
#                 else:
#                     survey_status = "MISMATCH"
#                     survey_explanation = "Survey numbers do not match after numeric normalization."
#
#                 add_result(
#                     "Survey number",
#                     document_fields["Survey Number"],
#                     reference.get("survey_no", "Not available"),
#                     survey_status,
#                     survey_explanation,
#                 )
#
#                 document_area = parse_area(document_fields["Land Area"])
#                 database_area = parse_area(reference.get("declared_area", ""))
#
#                 if document_area is not None and database_area is not None:
#                     area_difference = abs(document_area - database_area)
#                     area_status = "MATCH" if area_difference <= 0.01 else "MISMATCH"
#                     add_result(
#                         "Land area",
#                         document_area,
#                         database_area,
#                         area_status,
#                         f"Absolute area difference: {area_difference:.2f} sq m.",
#                     )
#                 else:
#                     add_result(
#                         "Land area",
#                         document_fields["Land Area"],
#                         reference.get("declared_area", "Not available"),
#                         "NOT_VERIFIABLE",
#                         "A numeric area could not be extracted or compared.",
#                     )
#
#                 add_result(
#                     "Owner name",
#                     document_fields["Owner Name"],
#                     "Not stored in the current reference dataset",
#                     "NOT_VERIFIABLE",
#                     "The reference dataset stores owner_id rather than owner_name.",
#                 )
#                 add_result(
#                     "Registration number",
#                     document_fields["Registration Number"],
#                     "Not stored in the current reference dataset",
#                     "NOT_VERIFIABLE",
#                     "Registration number is not available in the reference dataset.",
#                 )
#
#             results_df = pd.DataFrame(results)
#             st.divider()
#             st.subheader("Document Verification Report")
#             st.dataframe(results_df, use_container_width=True, hide_index=True)
#
#             matches = int((results_df["Status"] == "MATCH").sum())
#             mismatches = int((results_df["Status"] == "MISMATCH").sum())
#             not_verifiable = int(
#                 (results_df["Status"] == "NOT_VERIFIABLE").sum()
#             )
#
#             count1, count2, count3 = st.columns(3)
#             count1.metric("Matching fields", matches)
#             count2.metric("Mismatching fields", mismatches)
#             count3.metric("Fields not verifiable", not_verifiable)
#
#             if mismatches:
#                 st.error("One or more document fields do not match the reference data.")
#             elif not_verifiable:
#                 st.warning(
#                     "Partial verification: some fields could not be compared."
#                 )
#             else:
#                 st.success("All compared fields match the reference data.")
#
#             st.subheader("Document Integrity")
#             st.write("**Uploaded file SHA-256 hash:**")
#             st.code(uploaded_hash)
#
#             st.divider()
#             st.subheader("Blockchain Integrity Verification")
#
#             if web3 is None or contract is None:
#                 st.warning(
#                     "Blockchain verification is unavailable because the "
#                     "configured local blockchain is not connected."
#                 )
#             elif parcel_id_from_document == "Not found":
#                 st.warning(
#                     "Blockchain verification cannot proceed because the "
#                     "parcel ID was not extracted from the document."
#                 )
#             else:
#                 try:
#                     chain_parcel = contract.functions.getParcel(
#                         parcel_key_for(parcel_id_from_document)
#                     ).call()
#
#                     if not chain_parcel[3]:
#                         st.error(
#                             f"Parcel {parcel_id_from_document} is not registered "
#                             "at the configured blockchain contract."
#                         )
#                     else:
#                         registered_hash = Web3.to_hex(chain_parcel[2]).lower()
#                         uploaded_hash_with_prefix = "0x" + uploaded_hash.lower()
#
#                         st.write("**Blockchain parcel ID:**")
#                         st.code(chain_parcel[0])
#                         st.write("**Registered document hash:**")
#                         st.code(registered_hash)
#
#                         if uploaded_hash_with_prefix == registered_hash:
#                             st.success(
#                                 "Blockchain hash verification successful: "
#                                 "the uploaded file matches the registered hash."
#                             )
#                         else:
#                             st.error(
#                                 "Blockchain hash mismatch: the uploaded file "
#                                 "does not match the registered document hash."
#                             )
#                 except Exception as exc:
#                     st.warning(f"Blockchain hash verification failed: {exc}")
#
#             st.download_button(
#                 "Download Verification Report",
#                 data=results_df.to_csv(index=False),
#                 file_name="geoland_verification_report.csv",
#                 mime="text/csv",
#                 key="ocr_verification_download_clean",
#             )
#             st.download_button(
#                 "Download Extracted Text",
#                 data=extracted_text,
#                 file_name="geoland_extracted_text.txt",
#                 mime="text/plain",
#                 key="ocr_text_download_clean",
#             )
#
#             st.info(
#                 "A matching result does not prove that a document is authentic "
#                 "or establish legal ownership. A blockchain hash confirms that "
#                 "the uploaded file is byte-for-byte identical to the file whose "
#                 "hash was registered; it does not validate the legal contents."
#             )
#
#         except Exception as exc:
#             st.error(f"Document extraction or verification failed: {exc}")
#
#
# ---------------------------------------------------------------------
# 10. FOOTER
# ---------------------------------------------------------------------

st.divider()
st.caption(
    "GeoLand Master's Project | Experimental prototype. "
    "AI risk scores and blockchain records do not prove fraud or establish "
    "legal ownership."
)

