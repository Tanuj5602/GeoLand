
import hashlib
import json
import sys
from pathlib import Path

import streamlit as st
from web3 import Web3

# --------------------------------------------------
# PROJECT PATHS AND DATABASE IMPORTS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.database.db_manager import get_connection
from src.database.parcel_manager import (
    initialize_parcel_table,
    save_parcel_record,
    get_parcel_record,
)

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="GeoLand | Land Registration",
    page_icon="🏡",
    layout="wide",
)

RPC_URL = "http://127.0.0.1:8545"

CONTRACT_ADDRESS = (
    "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1"
)

ABI_PATH = (
    PROJECT_ROOT
    / "blockchain"
    / "artifacts"
    / "contracts"
    / "GeoLandRegistry.sol"
    / "GeoLandRegistry.json"
)

# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

if not st.session_state.get("authenticated_user"):
    st.warning("Please log in through the GeoLand dashboard.")
    st.info("Select 'geoland dashboard' in the sidebar to sign in.")
    st.stop()

current_user = st.session_state.authenticated_user

# Registrar-only access protection
if current_user.get("role") != "registrar":
    st.error(
        "Access restricted. Only authorized registrars "
        "can register land parcels."
    )
    st.stop()

with st.sidebar:
    st.divider()
    st.success("Authenticated")
    st.write("**User:**", current_user["full_name"])
    st.write(
        "**Role:**",
        current_user["role"].replace("_", " ").title()
    )

    if current_user.get("wallet_address"):
        st.caption("Wallet: " + current_user["wallet_address"])

# --------------------------------------------------
# BLOCKCHAIN CONNECTION
# --------------------------------------------------

@st.cache_resource
def connect_blockchain():

    try:
        web3 = Web3(Web3.HTTPProvider(RPC_URL))

        if not web3.is_connected():
            return None, None, "Hardhat blockchain is unavailable."

        with open(ABI_PATH, "r", encoding="utf-8") as file:
            artifact = json.load(file)

        contract = web3.eth.contract(
            address=Web3.to_checksum_address(CONTRACT_ADDRESS),
            abi=artifact["abi"],
        )

        return web3, contract, None

    except Exception as exc:
        return None, None, str(exc)


# --------------------------------------------------
# PAGE HEADER
# --------------------------------------------------

st.title("🏡 GeoLand Land Registration")

st.caption(
    "Register a land parcel, associate its initial owner, "
    "and record its document fingerprint on the blockchain."
)

st.info(
    "This is an experimental academic demonstration. "
    "Registration does not establish legal ownership or title."
)

st.divider()

# --------------------------------------------------
# REGISTRAR AUTHORIZATION
# --------------------------------------------------

initialize_parcel_table()


web3, contract, connection_error = connect_blockchain()

if connection_error:
    st.error(connection_error)
    st.stop()

if not current_user.get("wallet_address"):
    st.error("Your registrar account has no linked wallet.")
    st.stop()

registrar_address = Web3.to_checksum_address(
    current_user["wallet_address"]
)

contract_registrar = Web3.to_checksum_address(
    contract.functions.registrar().call()
)

if registrar_address != contract_registrar:
    st.error(
        "Your registered wallet is not the authorized "
        "smart-contract registrar."
    )
    st.stop()

if registrar_address.lower() not in [
    account.lower() for account in web3.eth.accounts
]:
    st.error(
        "The registrar wallet is not available in "
        "the local Hardhat accounts."
    )
    st.stop()

st.success("Registrar authorization verified.")

# --------------------------------------------------
# RETRIEVE ACTIVE SELLER ACCOUNTS
# --------------------------------------------------

connection = get_connection()

try:
    seller_rows = connection.execute(
        """
        SELECT user_id, full_name, username, wallet_address
        FROM users
        WHERE role = 'seller'
          AND is_active = 1
          AND wallet_address IS NOT NULL
        ORDER BY full_name
        """
    ).fetchall()

    sellers = [dict(row) for row in seller_rows]

finally:
    connection.close()

if not sellers:
    st.warning(
        "No active seller accounts with linked wallets were found. "
        "Register a seller account first."
    )
    st.stop()

# --------------------------------------------------
# REGISTRATION FORM
# --------------------------------------------------

st.subheader("New Parcel Registration")

st.write(
    "Enter parcel information and select the initial "
    "owner from the registered seller accounts."
)

seller_labels = {
    (
        f"{seller['full_name']} "
        f"(@{seller['username']}) - "
        f"{seller['wallet_address']}"
    ): seller
    for seller in sellers
}

with st.form("dedicated_land_registration_form"):

    parcel_id = st.text_input(
        "Parcel ID",
        placeholder="Example: PARCEL_3001",
    ).strip()

    selected_seller_label = st.selectbox(
        "Select initial parcel owner",
        list(seller_labels.keys()),
    )

    selected_seller = seller_labels[selected_seller_label]

    st.text_input(
        "Owner full name",
        value=selected_seller["full_name"],
        disabled=True,
    )

    st.text_input(
        "Owner wallet address",
        value=selected_seller["wallet_address"],
        disabled=True,
    )

    survey_number = st.text_input("Survey number")

    land_area = st.number_input(
        "Land area (square metres)",
        min_value=0.01,
        value=100.0,
        step=1.0,
    )

    location = st.text_input(
        "Land location",
        placeholder="Enter village, city or district",
    )

    uploaded_document = st.file_uploader(
        "Upload land ownership document",
        type=["pdf", "png", "jpg", "jpeg"],
        help="PDF, PNG, JPG and JPEG files are supported.",
    )

    register_submitted = st.form_submit_button(
        "Register Parcel on Blockchain",
        type="primary",
        use_container_width=True,
    )

# --------------------------------------------------
# REGISTRATION PROCESS
# --------------------------------------------------

if register_submitted:

    if not parcel_id:
        st.error("Parcel ID is required.")

    elif not survey_number.strip():
        st.error("Survey number is required.")

    elif not location.strip():
        st.error("Land location is required.")

    elif uploaded_document is None:
        st.error("Please upload the land ownership document.")

    else:

        seller_wallet = Web3.to_checksum_address(
            selected_seller["wallet_address"]
        )

        available_accounts = [
            account.lower() for account in web3.eth.accounts
        ]

        if seller_wallet.lower() not in available_accounts:
            st.error(
                "The selected seller wallet is not available "
                "in the local Hardhat accounts."
            )

        else:

            parcel_key = Web3.keccak(text=parcel_id)

            try:
                existing_parcel = contract.functions.getParcel(
                    parcel_key
                ).call()

                existing_database_record = get_parcel_record(
                    parcel_id
                )

                if existing_parcel[3]:
                    st.error(
                        "This parcel ID is already registered "
                        "on the blockchain."
                    )

                elif existing_database_record:
                    st.error(
                        "This parcel ID already exists "
                        "in the GeoLand database."
                    )

                else:

                    document_bytes = uploaded_document.getvalue()

                    document_hash = hashlib.sha256(
                        document_bytes
                    ).digest()

                    with st.spinner(
                        "Submitting parcel registration "
                        "to the blockchain..."
                    ):

                        transaction_hash = (
                            contract.functions.registerParcel(
                                parcel_key,
                                parcel_id,
                                seller_wallet,
                                document_hash,
                            ).transact({
                                "from": registrar_address,
                                "gas": 500000,
                            })
                        )

                        receipt = web3.eth.wait_for_transaction_receipt(
                            transaction_hash
                        )

                    if receipt["status"] != 1:
                        st.error(
                            "Blockchain registration transaction failed."
                        )

                    else:

                        try:
                            save_parcel_record(
                                parcel_id=parcel_id,
                                owner_user_id=selected_seller["user_id"],
                                owner_name=selected_seller["full_name"],
                                owner_wallet=seller_wallet,
                                survey_number=survey_number,
                                land_area=land_area,
                                location=location,
                                document_filename=uploaded_document.name,
                                document_hash=document_hash.hex(),
                                registration_tx_hash=Web3.to_hex(
                                    transaction_hash
                                ),
                                registration_block=receipt["blockNumber"],
                                registered_by=current_user["user_id"],
                            )

                        except Exception as database_error:
                            st.error(
                                "Blockchain registration succeeded, "
                                "but saving the application record failed."
                            )
                            st.exception(database_error)
                            st.stop()

                        registered_parcel = (
                            contract.functions.getParcel(
                                parcel_key
                            ).call()
                        )

                        st.success(
                            "Parcel successfully registered "
                            "on the GeoLand blockchain!"
                        )

                        col1, col2 = st.columns(2)

                        with col1:
                            st.metric(
                                "Registration block",
                                receipt["blockNumber"],
                            )

                        with col2:
                            st.metric(
                                "Land area (sq. m)",
                                land_area,
                            )

                        st.subheader("Registration Receipt")

                        st.write("**Parcel ID**")
                        st.code(parcel_id)

                        st.write("**Initial owner**")
                        st.write(selected_seller["full_name"])

                        st.write("**Owner wallet**")
                        st.code(seller_wallet)

                        st.write("**Document SHA-256**")
                        st.code(document_hash.hex())

                        st.write("**Transaction hash**")
                        st.code(Web3.to_hex(transaction_hash))

                        st.write(
                            "**Blockchain verification:**",
                            (
                                "Confirmed"
                                if registered_parcel[3]
                                else "Not confirmed"
                            ),
                        )

                        st.balloons()

            except Exception as exc:
                st.error(
                    "Parcel registration could not be completed."
                )
                st.exception(exc)

# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "GeoLand | Experimental Blockchain Land Registration "
    "| Local Hardhat Network | Chain ID 31337"
)
