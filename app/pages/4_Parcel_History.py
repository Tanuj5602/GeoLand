
import json
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
from web3 import Web3

from src.database.parcel_manager import (
    get_all_parcels,
    get_parcel_record,
)

# =====================================================
# CONFIGURATION
# =====================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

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

EVENT_NAMES = [
    "ParcelRegistered",
    "TransferRequested",
    "BuyerApproved",
    "RegistrarApproved",
    "OwnershipTransferred",
    "DocumentHashUpdated",
    "TransferRejected",
]


# =====================================================
# AUTHENTICATION
# =====================================================

if not st.session_state.get("authenticated_user"):
    st.warning("Please log in through the GeoLand dashboard.")
    st.info("Select 'geoland dashboard' in the sidebar to sign in.")
    st.stop()

current_user = st.session_state.authenticated_user

# Display authenticated user information
with st.sidebar:
    st.divider()
    st.success("Authenticated")

    st.write("**User:**", current_user["full_name"])

    st.write(
        "**Role:**",
        current_user["role"].replace("_", " ").title()
    )

    if current_user.get("wallet_address"):
        st.caption(
            "Wallet: " + current_user["wallet_address"]
        )


# =====================================================
# BLOCKCHAIN CONNECTION
# =====================================================

@st.cache_resource
def connect_blockchain():

    web3 = Web3(Web3.HTTPProvider(RPC_URL))

    if not web3.is_connected():
        raise ConnectionError("Hardhat node is not running.")

    with open(ABI_PATH, "r", encoding="utf-8") as file:
        artifact = json.load(file)

    contract = web3.eth.contract(
        address=Web3.to_checksum_address(CONTRACT_ADDRESS),
        abi=artifact["abi"],
    )

    return web3, contract


# =====================================================
# EVENT HISTORY
# =====================================================

def retrieve_parcel_events(web3, contract, parcel_id):

    parcel_key = Web3.keccak(text=parcel_id.strip())

    history = []

    for event_name in EVENT_NAMES:

        event_class = getattr(contract.events, event_name)

        logs = event_class().get_logs(
            from_block=0,
            to_block="latest",
        )

        for log in logs:

            if log["args"]["parcelKey"] != parcel_key:
                continue

            block = web3.eth.get_block(log["blockNumber"])

            details = {}

            for key, value in log["args"].items():

                if isinstance(value, bytes):
                    value = Web3.to_hex(value)

                details[key] = str(value)

            history.append({
                "block": log["blockNumber"],
                "timestamp": datetime.fromtimestamp(
                    block["timestamp"],
                    timezone.utc,
                ).strftime("%d %b %Y, %H:%M:%S UTC"),
                "event": event_name,
                "transaction": Web3.to_hex(
                    log["transactionHash"]
                ),
                "details": details,
            })

    return sorted(history, key=lambda item: item["block"])


# =====================================================
# PAGE HEADER
# =====================================================

st.title("📜 GeoLand Parcel History")

st.caption(
    "Complete, chronological and verifiable history "
    "of land parcel registration and ownership changes."
)

st.divider()

if not st.session_state.get("authenticated_user"):
    st.stop()

try:

    web3, contract = connect_blockchain()

    database_parcels = get_all_parcels()

    parcel_options = [
        parcel["parcel_id"]
        for parcel in database_parcels
    ]

    st.subheader("Select a Parcel")

    selection = st.selectbox(
        "Registered GeoLand parcels",
        ["Select a parcel"] + parcel_options + ["Enter manually"],
    )

    parcel_id = ""

    if selection == "Enter manually":

        parcel_id = st.text_input(
            "Enter parcel ID",
            placeholder="Example: PARCEL_DEMO_0002",
        )

    elif selection != "Select a parcel":

        parcel_id = selection

    if parcel_id:

        st.divider()

        database_record = get_parcel_record(parcel_id)

        parcel_key = Web3.keccak(text=parcel_id)

        blockchain_parcel = contract.functions.getParcel(
            parcel_key
        ).call()

        if not blockchain_parcel[3]:

            st.error(
                "This parcel is not registered on the blockchain."
            )

        else:

            st.subheader("Current Ownership")

            col1, col2, col3 = st.columns(3)

            col1.metric("Parcel ID", parcel_id)

            col2.metric("Blockchain status", "Registered")

            col3.metric(
                "Latest block",
                web3.eth.block_number,
            )

            st.write("**Current owner wallet**")
            st.code(blockchain_parcel[1])

            st.write("**Registered document SHA-256**")
            st.code(Web3.to_hex(blockchain_parcel[2]))

            if database_record:

                st.write("**Owner name in GeoLand database**")
                st.success(database_record["owner_name"])

                if (
                    database_record["owner_wallet"].lower()
                    != blockchain_parcel[1].lower()
                ):
                    st.error(
                        "Database and blockchain ownership do not match."
                    )
                else:
                    st.success(
                        "Database and blockchain ownership are synchronized."
                    )

            st.divider()

            # =============================================
            # COMPLETE EVENT HISTORY
            # =============================================

            st.subheader("Complete Ownership History")

            history = retrieve_parcel_events(
                web3,
                contract,
                parcel_id,
            )

            if not history:

                st.info("No contract events were found.")

            else:

                st.success(
                    f"{len(history)} blockchain event(s) found."
                )

                successful_transfers = sum(
                    event["event"] == "OwnershipTransferred"
                    for event in history
                )

                rejected_transfers = sum(
                    event["event"] == "TransferRejected"
                    for event in history
                )

                col1, col2, col3 = st.columns(3)

                col1.metric("Total events", len(history))

                col2.metric(
                    "Successful transfers",
                    successful_transfers,
                )

                col3.metric(
                    "Rejected transfers",
                    rejected_transfers,
                )

                st.divider()

                for index, event in enumerate(history, start=1):

                    event_name = event["event"]

                    if event_name == "OwnershipTransferred":
                        icon = "✅"

                    elif event_name == "TransferRejected":
                        icon = "❌"

                    elif event_name == "ParcelRegistered":
                        icon = "📝"

                    else:
                        icon = "🔄"

                    with st.expander(
                        f"{index}. {icon} {event_name} | "
                        f"Block {event['block']}",
                        expanded=(index == len(history)),
                    ):

                        st.write("**Date and time**")
                        st.write(event["timestamp"])

                        st.write("**Block number**")
                        st.write(event["block"])

                        st.write("**Transaction hash**")
                        st.code(event["transaction"])

                        st.write("**Recorded event details**")

                        for key, value in event["details"].items():

                            st.write(f"**{key}:** {value}")

                        if event_name == "TransferRejected":

                            st.error(
                                "Transfer rejected. Ownership "
                                "was not changed by this rejection."
                            )

                        elif event_name == "OwnershipTransferred":

                            st.success(
                                "Ownership transfer successfully "
                                "recorded on the blockchain."
                            )

                st.divider()

                # =========================================
                # EXPORT HISTORY
                # =========================================

                st.subheader("Download Parcel History")

                export_rows = []

                for event in history:

                    export_rows.append({
                        "Parcel ID": parcel_id,
                        "Block": event["block"],
                        "Timestamp": event["timestamp"],
                        "Event": event["event"],
                        "Transaction Hash": event["transaction"],
                        "Details": json.dumps(
                            event["details"]
                        ),
                    })

                history_df = pd.DataFrame(export_rows)

                st.dataframe(
                    history_df,
                    use_container_width=True,
                    hide_index=True,
                )

                st.download_button(
                    "Download History as CSV",
                    data=history_df.to_csv(index=False),
                    file_name=f"{parcel_id}_history.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

except Exception as error:

    st.error("Unable to retrieve parcel history.")

    st.exception(error)
