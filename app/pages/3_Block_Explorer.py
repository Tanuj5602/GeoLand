
import json
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
from web3 import Web3

# =====================================================
# 1. PAGE CONFIGURATION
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
    "TransferRejected"
]


# =====================================================
# 2. AUTHENTICATION CHECK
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
# 3. BLOCKCHAIN CONNECTION
# =====================================================

@st.cache_resource
def connect_blockchain():

    web3 = Web3(Web3.HTTPProvider(RPC_URL))

    if not web3.is_connected():
        raise ConnectionError("Hardhat blockchain is unavailable.")

    with open(ABI_PATH, "r", encoding="utf-8") as file:
        artifact = json.load(file)

    contract = web3.eth.contract(
        address=Web3.to_checksum_address(CONTRACT_ADDRESS),
        abi=artifact["abi"]
    )

    return web3, contract


# =====================================================
# 4. HELPER FUNCTIONS
# =====================================================

def short_hash(value, length=18):
    value = str(value)
    if len(value) > length:
        return value[:length] + "..."
    return value


def get_event_history(contract, web3, parcel_id, selected_event):

    parcel_key = Web3.keccak(text=parcel_id)
    events = []

    for event_name in EVENT_NAMES:

        if selected_event != "All Events" and selected_event != event_name:
            continue

        event_class = getattr(contract.events, event_name)

        logs = event_class().get_logs(
            from_block=0,
            to_block="latest"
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

            events.append({
                "Block": log["blockNumber"],
                "Timestamp": datetime.fromtimestamp(
                    block["timestamp"], timezone.utc
                ).strftime("%Y-%m-%d %H:%M:%S UTC"),
                "Event": event_name,
                "Transaction Hash": Web3.to_hex(
                    log["transactionHash"]
                ),
                "Details": details
            })

    return sorted(events, key=lambda item: item["Block"])


# =====================================================
# 5. PAGE HEADER
# =====================================================

st.title("🔗 GeoLand Block Explorer")

st.caption(
    "Live blockchain monitoring, transaction inspection "
    "and parcel-specific smart-contract event history."
)

st.divider()

try:

    web3, contract = connect_blockchain()

    latest_block = web3.eth.block_number

    chain_id = web3.eth.chain_id

    registrar = contract.functions.registrar().call()

    # =================================================
    # 6. NETWORK OVERVIEW
    # =================================================

    st.subheader("Blockchain Network Overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Network Chain ID", chain_id)
    col2.metric("Latest Block", latest_block)
    col3.metric("Contract Events", len(EVENT_NAMES))
    col4.metric("Connection", "Connected")

    st.success("GeoLand is connected to the local blockchain.")

    st.write("**Smart Contract Address**")
    st.code(CONTRACT_ADDRESS)

    st.write("**Authorized Registrar**")
    st.code(registrar)

    st.divider()

    # =================================================
    # 7. RECENT BLOCKS
    # =================================================

    st.subheader("Recent Blockchain Blocks")

    number_of_blocks = st.slider(
        "Number of recent blocks",
        min_value=5,
        max_value=30,
        value=min(15, max(5, latest_block + 1))
    )

    block_rows = []
    transaction_rows = []

    start_block = max(0, latest_block - number_of_blocks + 1)

    for block_number in range(start_block, latest_block + 1):

        block = web3.eth.get_block(
            block_number,
            full_transactions=True
        )

        block_rows.append({
            "Block Number": block_number,
            "Block Hash": Web3.to_hex(block["hash"]),
            "Timestamp": datetime.fromtimestamp(
                block["timestamp"], timezone.utc
            ).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "Transactions": len(block["transactions"]),
            "Gas Used": block["gasUsed"]
        })

        for tx in block["transactions"]:

            transaction_rows.append({
                "Block": block_number,
                "Transaction Hash": Web3.to_hex(tx["hash"]),
                "From": tx["from"],
                "To": tx["to"] or "Contract Creation",
                "Value (ETH)": float(
                    web3.from_wei(tx["value"], "ether")
                ),
                "Gas Limit": tx["gas"]
            })

    st.dataframe(
        pd.DataFrame(block_rows),
        use_container_width=True,
        hide_index=True
    )

    st.divider()

    # =================================================
    # 8. TRANSACTION EXPLORER
    # =================================================

    st.subheader("Transaction Explorer")

    if transaction_rows:

        transaction_df = pd.DataFrame(transaction_rows)

        st.metric(
            "Transactions in displayed blocks",
            len(transaction_df)
        )

        st.dataframe(
            transaction_df,
            use_container_width=True,
            hide_index=True
        )

        transaction_options = [
            row["Transaction Hash"]
            for row in transaction_rows
        ]

        selected_tx = st.selectbox(
            "Inspect a transaction",
            transaction_options
        )

        if selected_tx:

            tx = web3.eth.get_transaction(selected_tx)
            receipt = web3.eth.get_transaction_receipt(selected_tx)

            with st.expander("Transaction Details", expanded=True):

                st.write("**Transaction Hash**")
                st.code(selected_tx)

                st.write("**Sender**")
                st.code(tx["from"])

                st.write("**Recipient**")
                st.code(tx["to"] or "Contract Creation")

                col1, col2, col3 = st.columns(3)

                col1.metric("Block", receipt["blockNumber"])
                col2.metric(
                    "Status",
                    "Success" if receipt["status"] == 1 else "Failed"
                )
                col3.metric("Gas Used", receipt["gasUsed"])

                st.write("**Transaction Timestamp**")

                tx_block = web3.eth.get_block(receipt["blockNumber"])

                st.write(
                    datetime.fromtimestamp(
                        tx_block["timestamp"], timezone.utc
                    ).strftime("%Y-%m-%d %H:%M:%S UTC")
                )

    else:
        st.info("No transactions found in the selected blocks.")

    st.divider()

    # =================================================
    # 9. PARCEL EVENT HISTORY
    # =================================================

    st.subheader("Parcel-Specific Event History")

    parcel_id = st.text_input(
        "Enter parcel ID",
        value="PARCEL_DEMO_0002"
    )

    event_filter = st.selectbox(
        "Filter by event type",
        ["All Events"] + EVENT_NAMES
    )

    if st.button("Retrieve Parcel History", type="primary"):

        if not parcel_id.strip():
            st.warning("Enter a valid parcel ID.")

        else:

            with st.spinner("Retrieving blockchain events..."):

                events = get_event_history(
                    contract,
                    web3,
                    parcel_id.strip(),
                    event_filter
                )

            if events:

                st.success(
                    f"{len(events)} event(s) found for {parcel_id}."
                )

                for index, event in enumerate(events, start=1):

                    with st.expander(
                        f"Block {event['Block']} | {event['Event']}",
                        expanded=False
                    ):

                        st.write("**Timestamp**")
                        st.write(event["Timestamp"])

                        st.write("**Transaction Hash**")
                        st.code(event["Transaction Hash"])

                        st.write("**Event Details**")

                        for key, value in event["Details"].items():
                            st.write(f"**{key}:** {value}")

            else:
                st.warning(
                    "No matching events found for this parcel."
                )

    st.divider()

    # =================================================
    # 10. FOOTER
    # =================================================

    st.caption(
        "GeoLand | Experimental local blockchain explorer | "
        "Network: Hardhat | Chain ID: 31337"
    )

except Exception as error:

    st.error("Unable to load the blockchain explorer.")

    st.exception(error)

    st.info(
        "Check that the Hardhat node is running and that "
        "the contract deployment and ABI files are available."
    )
