import sys
from pathlib import Path

import pandas as pd
import streamlit as st
from web3 import Web3

# --------------------------------------------------
# PROJECT PATHS AND IMPORTS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.database.parcel_manager import get_all_parcels


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

if not st.session_state.get("authenticated_user"):
    st.warning("Please sign in through the GeoLand login page.")
    st.stop()

current_user = st.session_state.authenticated_user
user_role = current_user.get("role", "unknown")
full_name = current_user.get("full_name", "GeoLand User")
wallet_address = current_user.get("wallet_address")


# --------------------------------------------------
# BLOCKCHAIN CONNECTION — READ ONLY
# --------------------------------------------------

RPC_URL = "http://127.0.0.1:8545"

blockchain_connected = False
chain_id = "Unavailable"
latest_block = "Unavailable"
connection_message = ""

try:
    web3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 3}))
    if web3.is_connected():
        blockchain_connected = True
        chain_id = web3.eth.chain_id
        latest_block = web3.eth.block_number
    else:
        connection_message = "The local Hardhat node is not running."
except Exception as error:
    connection_message = str(error)


# --------------------------------------------------
# DATABASE — READ ONLY
# --------------------------------------------------

try:
    parcel_records = get_all_parcels() or []
except Exception as error:
    parcel_records = []
    st.error("Unable to retrieve parcel records.")
    st.exception(error)

total_parcels = len(parcel_records)


# --------------------------------------------------
# PAGE HEADER
# --------------------------------------------------

st.title("🌍 GeoLand")
st.subheader("Project Dashboard")
st.caption(
    "AI-based land-record screening and blockchain-enabled document integrity verification"
)

st.write(f"Welcome back, **{full_name}**.")
st.write(
    "Use this overview to monitor the demonstration system and open the project modules "
    "from the navigation menu."
)

st.divider()


# --------------------------------------------------
# SYSTEM STATUS
# --------------------------------------------------

st.header("System Overview")

metric1, metric2, metric3, metric4 = st.columns(4)

metric1.metric("Registered Parcels", f"{total_parcels:,}")
metric2.metric("Network Chain ID", str(chain_id))
metric3.metric("Latest Block", str(latest_block))
metric4.metric(
    "Blockchain Status",
    "Connected" if blockchain_connected else "Offline",
)

if blockchain_connected:
    st.success("Local Hardhat blockchain connection is active.")
else:
    st.warning(
        "Blockchain connection is unavailable. "
        "Check that the Hardhat node is running before demonstrating blockchain features."
    )
    if connection_message:
        with st.expander("Connection details"):
            st.code(connection_message)

st.divider()


# --------------------------------------------------
# EVALUATION AND DEMONSTRATION MODULES
# --------------------------------------------------

st.header("Project Demonstration Modules")
st.caption(
    "Open each module from the application navigation menu. "
    "The descriptions below summarize what to demonstrate during evaluation."
)

module_rows = [
    (
        "🏡 Land Registration",
        "Create a parcel record, associate its initial owner and register the document hash on the blockchain.",
        "Registration",
    ),
    (
        "📄 Document Verification",
        "Extract document fields with OCR, compare available land-record information and check the SHA-256 hash.",
        "Original-versus-modified document demo",
    ),
    (
        "🧠 AI Risk Analysis",
        "Review the synthetic dataset, trained model evaluation metrics and individual record risk screening.",
        "ML screening demo",
    ),
    (
        "🗺️ GIS Analysis",
        "Visualize illustrative parcel geometries and inspect detected positive-area spatial overlaps.",
        "Spatial analysis demo",
    ),
    (
        "🔄 Ownership Transfer",
        "Demonstrate seller request, buyer decision and registrar approval using the existing smart contract.",
        "Multi-party workflow demo",
    ),
    (
        "🔗 Block Explorer",
        "Inspect local blockchain blocks, transactions and smart-contract events.",
        "Blockchain activity",
    ),
    (
        "📜 Parcel History",
        "Review parcel-specific registration and ownership event history.",
        "Audit trail",
    ),
]

for start in range(0, len(module_rows), 2):
    left, right = st.columns(2)
    for column, item in zip((left, right), module_rows[start:start + 2]):
        with column:
            with st.container(border=True):
                st.subheader(item[0])
                st.write(item[1])
                st.caption(item[2])

st.divider()


# --------------------------------------------------
# RECENTLY REGISTERED PARCELS
# --------------------------------------------------

st.header("Registered Land Parcels")
st.caption("The latest parcel records currently available in the GeoLand database.")

if parcel_records:
    recent_records = list(reversed(parcel_records[-5:]))

    display_records = []
    for record in recent_records:
        display_records.append({
            "Parcel ID": record.get("parcel_id", ""),
            "Current Owner": record.get("owner_name", ""),
            "Survey Number": record.get("survey_number", ""),
            "Land Area (sq. m)": record.get("land_area", ""),
            "Location": record.get("location", ""),
            "Registration Block": record.get("registration_block", ""),
        })

    recent_df = pd.DataFrame(display_records)
    st.dataframe(
        recent_df,
        use_container_width=True,
        hide_index=True,
    )
    st.caption(
        f"Showing {len(display_records)} of {total_parcels} registered parcel records."
    )
else:
    st.info("No land parcels have been registered yet.")

st.divider()


# --------------------------------------------------
# CURRENT SESSION
# --------------------------------------------------

with st.expander("Current session and access information"):
    session_col1, session_col2 = st.columns(2)

    with session_col1:
        st.write("**Authenticated user:**", full_name)
        st.write("**Username:**", current_user.get("username", "Not available"))
        st.write("**Access role:**", user_role.replace("_", " ").title())

    with session_col2:
        st.write("**Wallet address:**")
        if wallet_address:
            st.code(wallet_address)
        else:
            st.write("Not linked")


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()
st.caption(
    f"GeoLand Master's Project | Experimental academic prototype | "
    f"Local Hardhat blockchain | Chain ID: {chain_id}"
)
st.caption(
    "Blockchain hash verification does not independently establish legal ownership. "
    "AI and GIS outputs are screening indicators and require human review."
)
