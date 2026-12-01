import json
import sys
from pathlib import Path

import streamlit as st
from web3 import Web3

# --------------------------------------------------
# PROJECT PATHS AND EXISTING DATABASE FUNCTIONS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.database.db_manager import get_connection
from src.database.parcel_manager import get_all_parcels, update_parcel_owner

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


# --------------------------------------------------
# AUTHENTICATION AND ROLE ACCESS
# --------------------------------------------------

if not st.session_state.get("authenticated_user"):
    st.warning("Please sign in through the GeoLand login page.")
    st.stop()

current_user = st.session_state.authenticated_user
role = current_user.get("role", "")
wallet_value = current_user.get("wallet_address")

if role not in {"seller", "buyer", "registrar", "survey_officer"}:
    st.error("Access denied. Your role cannot access Ownership Transfer.")
    st.stop()

with st.sidebar:
    st.divider()
    st.success("Authenticated")
    st.write("**User:**", current_user.get("full_name", ""))
    st.write("**Role:**", role.replace("_", " ").title())


# --------------------------------------------------
# READ-ONLY CONNECTION HELPERS
# --------------------------------------------------

@st.cache_resource
def connect_contract():
    web3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 5}))
    if not web3.is_connected():
        return None, None, "The local Hardhat node is not running."
    if not ABI_PATH.exists():
        return None, None, f"Contract ABI not found: {ABI_PATH}"

    with ABI_PATH.open("r", encoding="utf-8") as artifact_file:
        artifact = json.load(artifact_file)

    contract = web3.eth.contract(
        address=Web3.to_checksum_address(CONTRACT_ADDRESS),
        abi=artifact["abi"],
    )
    return web3, contract, None


def parcel_key(parcel_id):
    return Web3.keccak(text=str(parcel_id).strip())


def get_active_users(target_role):
    connection = get_connection()
    try:
        rows = connection.execute(
            """
            SELECT user_id, full_name, username, wallet_address
            FROM users
            WHERE role = ?
              AND is_active = 1
              AND wallet_address IS NOT NULL
            ORDER BY full_name
            """,
            (target_role,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def submit_transaction(web3, function_call, sender):
    """Only called after the user explicitly submits a decision form."""
    tx_hash = function_call.transact({"from": sender, "gas": 500000})
    receipt = web3.eth.wait_for_transaction_receipt(tx_hash)
    if receipt["status"] != 1:
        raise RuntimeError("The blockchain transaction failed.")
    return tx_hash, receipt


# --------------------------------------------------
# PAGE HEADER AND CONNECTION
# --------------------------------------------------

st.title("🔄 GeoLand Ownership Transfer")
st.caption("Role-based seller, buyer and registrar transfer workflow")

st.info(
    "Ownership changes require the existing smart contract's approval rules. "
    "Opening this page only reads blockchain and database information. "
    "A transaction is sent only after an authorized user explicitly submits an action."
)

web3, contract, connection_error = connect_contract()

if connection_error:
    st.error(connection_error)
    st.caption("Check that Hardhat is running and the configured contract ABI is available.")
    st.stop()

st.success(
    f"Connected to local blockchain | Chain ID: {web3.eth.chain_id} "
    f"| Latest block: {web3.eth.block_number}"
)

try:
    registered_parcels = get_all_parcels() or []
except Exception as exc:
    st.error(f"Could not load parcel records: {exc}")
    st.stop()

st.divider()


# --------------------------------------------------
# SURVEY OFFICER: READ-ONLY VIEW
# --------------------------------------------------

if role == "survey_officer":
    st.header("Transfer Status — Read Only")
    st.caption("Survey Officers can inspect transfer status but cannot approve or reject transfers.")

    if not registered_parcels:
        st.info("No parcel records are available.")
    else:
        rows = []
        for record in registered_parcels:
            parcel_id = record.get("parcel_id", "")
            try:
                key = parcel_key(parcel_id)
                parcel = contract.functions.getParcel(key).call()
                request = contract.functions.getTransferRequest(key).call()
                if parcel[3]:
                    rows.append({
                        "Parcel ID": parcel_id,
                        "Current owner wallet": parcel[1],
                        "Transfer pending": "Yes" if request[3] else "No",
                        "Proposed buyer wallet": request[0] if request[3] else "—",
                        "Buyer approval": "Approved" if request[1] else ("Pending" if request[3] else "—"),
                        "Registrar approval": "Approved" if request[2] else ("Pending" if request[3] else "—"),
                    })
            except Exception as exc:
                st.warning(f"Could not read {parcel_id}: {exc}")

        if rows:
            st.dataframe(rows, use_container_width=True, hide_index=True)
        else:
            st.info("No registered on-chain parcels were found.")

    st.stop()


# --------------------------------------------------
# SELLER PORTAL
# --------------------------------------------------

if role == "seller":
    st.header("Seller Portal")
    st.write("Submit a transfer request for a parcel currently owned by your account.")

    if not wallet_value:
        st.error("Your seller account does not have a linked wallet.")
        st.stop()

    seller_wallet = Web3.to_checksum_address(wallet_value)
    owned_records = [
        item for item in registered_parcels
        if str(item.get("owner_user_id")) == str(current_user.get("user_id"))
    ]

    if not owned_records:
        st.info("No parcels are currently assigned to your seller account.")
    else:
        buyers = get_active_users("buyer")
        if not buyers:
            st.warning("No active buyer accounts with linked wallets were found.")
        else:
            parcel_labels = {
                f"{item.get('parcel_id')} — {item.get('location', 'Location unavailable')}": item
                for item in owned_records
            }
            buyer_labels = {
                f"{item['full_name']} (@{item['username']}) — {item['wallet_address']}": item
                for item in buyers
            }

            with st.form("seller_submit_transfer_request"):
                chosen_parcel_label = st.selectbox("Parcel to transfer", list(parcel_labels))
                chosen_buyer_label = st.selectbox("Proposed buyer", list(buyer_labels))
                st.caption("The seller wallet and proposed buyer wallet are taken from authenticated database accounts.")
                submitted = st.form_submit_button("Submit Transfer Request", type="primary")

            if submitted:
                chosen_parcel = parcel_labels[chosen_parcel_label]
                chosen_buyer = buyer_labels[chosen_buyer_label]
                buyer_wallet = Web3.to_checksum_address(chosen_buyer["wallet_address"])
                parcel_id = chosen_parcel["parcel_id"]
                key = parcel_key(parcel_id)

                try:
                    hardhat_accounts = [a.lower() for a in web3.eth.accounts]
                    on_chain_parcel = contract.functions.getParcel(key).call()
                    request = contract.functions.getTransferRequest(key).call()

                    if seller_wallet.lower() not in hardhat_accounts:
                        st.error("Seller wallet is not available in the local Hardhat accounts.")
                    elif buyer_wallet.lower() not in hardhat_accounts:
                        st.error("Buyer wallet is not available in the local Hardhat accounts.")
                    elif seller_wallet.lower() == buyer_wallet.lower():
                        st.error("Seller and buyer must be different accounts.")
                    elif not on_chain_parcel[3]:
                        st.error("This parcel is not registered on the blockchain.")
                    elif on_chain_parcel[1].lower() != seller_wallet.lower():
                        st.error("Your wallet is not the current on-chain owner. Request blocked.")
                    elif request[3]:
                        st.warning("A transfer request is already pending for this parcel.")
                    else:
                        with st.spinner("Submitting seller request to the blockchain..."):
                            tx_hash, receipt = submit_transaction(
                                web3,
                                contract.functions.requestTransfer(key, buyer_wallet),
                                seller_wallet,
                            )
                        st.success("Transfer request successfully submitted.")
                        st.write("**Block:**", receipt["blockNumber"])
                        st.write("**Transaction hash:**")
                        st.code(Web3.to_hex(tx_hash))
                        st.info("The proposed buyer must decide next; registrar review follows.")
                except Exception as exc:
                    st.error(f"Transfer request could not be submitted: {exc}")

    st.divider()
    st.subheader("Your Parcel Transfer Status")
    status_rows = []
    for record in owned_records:
        parcel_id = record.get("parcel_id", "")
        try:
            key = parcel_key(parcel_id)
            parcel = contract.functions.getParcel(key).call()
            request = contract.functions.getTransferRequest(key).call()
            if parcel[3]:
                status_rows.append({
                    "Parcel ID": parcel_id,
                    "Transfer pending": "Yes" if request[3] else "No",
                    "Proposed buyer": request[0] if request[3] else "—",
                    "Buyer approval": "Approved" if request[1] else ("Pending" if request[3] else "—"),
                    "Registrar approval": "Approved" if request[2] else ("Pending" if request[3] else "—"),
                })
        except Exception as exc:
            st.warning(f"Could not read {parcel_id}: {exc}")
    if status_rows:
        st.dataframe(status_rows, use_container_width=True, hide_index=True)
    else:
        st.info("No on-chain transfer status is available for your parcels.")


# --------------------------------------------------
# BUYER PORTAL
# --------------------------------------------------

elif role == "buyer":
    st.header("Buyer Portal")
    st.write("Review transfer requests addressed to your registered wallet.")

    if not wallet_value:
        st.error("Your buyer account does not have a linked wallet.")
        st.stop()

    buyer_wallet = Web3.to_checksum_address(wallet_value)
    if buyer_wallet.lower() not in [a.lower() for a in web3.eth.accounts]:
        st.error("Buyer wallet is not available in the local Hardhat accounts.")
        st.stop()

    incoming = []
    for record in registered_parcels:
        parcel_id = record.get("parcel_id", "")
        try:
            key = parcel_key(parcel_id)
            parcel = contract.functions.getParcel(key).call()
            request = contract.functions.getTransferRequest(key).call()
            if parcel[3] and request[3] and request[0].lower() == buyer_wallet.lower():
                incoming.append((parcel_id, key, parcel, request))
        except Exception as exc:
            st.warning(f"Could not inspect {parcel_id}: {exc}")

    if not incoming:
        st.success("There are no incoming transfer requests for your wallet.")
    else:
        st.write(f"**{len(incoming)} incoming request(s)**")
        for index, (parcel_id, key, parcel, request) in enumerate(incoming):
            with st.container(border=True):
                st.subheader(parcel_id)
                st.write("**Current owner wallet:**", parcel[1])
                st.write("**Buyer approval:**", "Approved" if request[1] else "Pending")
                st.write("**Registrar approval:**", "Approved" if request[2] else "Pending")

                if request[1]:
                    st.success("You have already approved this request.")
                else:
                    with st.form(f"buyer_decision_{index}"):
                        decision = st.radio(
                            "Your decision",
                            ["Approve Transfer", "Reject Transfer"],
                            horizontal=True,
                        )
                        reason = st.text_area("Reason (required only when rejecting)")
                        submitted = st.form_submit_button("Submit Buyer Decision", type="primary")

                    if submitted:
                        if decision == "Reject Transfer" and not reason.strip():
                            st.error("Please provide a rejection reason.")
                        else:
                            try:
                                if decision == "Approve Transfer":
                                    function_call = contract.functions.approveAsBuyer(key)
                                else:
                                    function_call = contract.functions.rejectTransferAsBuyer(key, reason.strip())
                                with st.spinner("Recording buyer decision..."):
                                    tx_hash, receipt = submit_transaction(web3, function_call, buyer_wallet)
                                st.success(f"Buyer decision recorded: {decision}")
                                st.write("**Block:**", receipt["blockNumber"])
                                st.code(Web3.to_hex(tx_hash))
                                if decision == "Approve Transfer":
                                    st.info("Buyer approval is recorded. Registrar review is still required.")
                                else:
                                    st.warning("Request rejected by buyer. Ownership remains unchanged.")
                            except Exception as exc:
                                st.error(f"Could not submit buyer decision: {exc}")


# --------------------------------------------------
# REGISTRAR PORTAL
# --------------------------------------------------

elif role == "registrar":
    st.header("Registrar Portal")
    st.write("Review pending requests and enforce the contract's approval sequence.")

    if not wallet_value:
        st.error("Your registrar account does not have a linked wallet.")
        st.stop()

    registrar_wallet = Web3.to_checksum_address(wallet_value)
    try:
        authorized_registrar = Web3.to_checksum_address(contract.functions.registrar().call())
    except Exception as exc:
        st.error(f"Could not read the contract registrar: {exc}")
        st.stop()

    if registrar_wallet.lower() != authorized_registrar.lower():
        st.error("Access denied: your wallet is not the authorized smart-contract registrar.")
        st.stop()

    if registrar_wallet.lower() not in [a.lower() for a in web3.eth.accounts]:
        st.error("Registrar wallet is not available in the local Hardhat accounts.")
        st.stop()

    pending = []
    for record in registered_parcels:
        parcel_id = record.get("parcel_id", "")
        try:
            key = parcel_key(parcel_id)
            parcel = contract.functions.getParcel(key).call()
            request = contract.functions.getTransferRequest(key).call()
            if parcel[3] and request[3]:
                pending.append((parcel_id, key, parcel, request))
        except Exception as exc:
            st.warning(f"Could not inspect {parcel_id}: {exc}")

    if not pending:
        st.success("There are no pending transfer requests.")
    else:
        st.write(f"**{len(pending)} request(s) require review**")
        for index, (parcel_id, key, parcel, request) in enumerate(pending):
            with st.container(border=True):
                st.subheader(parcel_id)
                st.write("**Current owner wallet:**", parcel[1])
                st.write("**Proposed new owner wallet:**", request[0])
                st.write("**Buyer approval:**", "Approved" if request[1] else "Pending")
                st.write("**Registrar approval:**", "Approved" if request[2] else "Pending")

                if not request[1]:
                    st.warning("Buyer approval is required before registrar approval and completion.")
                elif request[2]:
                    st.info("Registrar approval is already recorded. Check whether completion is still pending.")
                else:
                    with st.form(f"registrar_decision_{index}"):
                        decision = st.radio(
                            "Registrar decision",
                            ["Approve and Complete Transfer", "Reject Transfer"],
                        )
                        reason = st.text_area("Rejection reason (required only when rejecting)")
                        submitted = st.form_submit_button("Submit Registrar Decision", type="primary")

                    if submitted:
                        if decision == "Reject Transfer" and not reason.strip():
                            st.error("Please provide a rejection reason.")
                        elif decision == "Approve and Complete Transfer" and not request[1]:
                            st.error("Buyer approval is required first.")
                        else:
                            try:
                                if decision == "Reject Transfer":
                                    with st.spinner("Recording registrar rejection..."):
                                        tx_hash, receipt = submit_transaction(
                                            web3,
                                            contract.functions.rejectTransferAsRegistrar(key, reason.strip()),
                                            registrar_wallet,
                                        )
                                    st.success("Transfer rejected by registrar. Ownership remains unchanged.")
                                    st.write("**Block:**", receipt["blockNumber"])
                                    st.code(Web3.to_hex(tx_hash))
                                else:
                                    # The contract requires registrar approval and then completion.
                                    with st.spinner("Approving and completing transfer..."):
                                        approval_hash, approval_receipt = submit_transaction(
                                            web3,
                                            contract.functions.approveAsRegistrar(key),
                                            registrar_wallet,
                                        )
                                        approved_request = contract.functions.getTransferRequest(key).call()
                                        if not (approved_request[1] and approved_request[2]):
                                            raise RuntimeError("Both approvals were not confirmed on-chain.")

                                        completion_hash, completion_receipt = submit_transaction(
                                            web3,
                                            contract.functions.completeTransfer(key),
                                            registrar_wallet,
                                        )

                                    updated_parcel = contract.functions.getParcel(key).call()
                                    new_wallet = Web3.to_checksum_address(updated_parcel[1])

                                    connection = get_connection()
                                    try:
                                        buyer_row = connection.execute(
                                            """
                                            SELECT user_id, full_name
                                            FROM users
                                            WHERE role = 'buyer'
                                              AND lower(wallet_address) = lower(?)
                                              AND is_active = 1
                                            """,
                                            (new_wallet,),
                                        ).fetchone()
                                    finally:
                                        connection.close()

                                    if buyer_row is None:
                                        st.error(
                                            "Blockchain transfer completed, but no matching active buyer "
                                            "account was found. The database owner was not changed."
                                        )
                                        st.write("Completion transaction:")
                                        st.code(Web3.to_hex(completion_hash))
                                    else:
                                        update_parcel_owner(
                                            parcel_id=parcel_id,
                                            new_owner_user_id=buyer_row["user_id"],
                                            new_owner_name=buyer_row["full_name"],
                                            new_owner_wallet=new_wallet,
                                            transfer_tx_hash=Web3.to_hex(completion_hash),
                                        )
                                        st.success("Ownership successfully transferred and database synchronized.")
                                        st.write("**Registrar approval block:**", approval_receipt["blockNumber"])
                                        st.write("**Completion block:**", completion_receipt["blockNumber"])
                                        st.write("**New owner:**", buyer_row["full_name"])
                                        st.write("**New owner wallet:**")
                                        st.code(new_wallet)
                                        st.write("**Completion transaction hash:**")
                                        st.code(Web3.to_hex(completion_hash))
                            except Exception as exc:
                                st.error(f"Registrar action could not be completed: {exc}")


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()
st.caption(
    "GeoLand | Ownership transfer | Existing deployed smart contract | "
    "Transactions occur only after an authorized form submission."
)
st.caption(
    "The application prototype demonstrates workflow controls; it does not "
    "replace statutory registration or establish legal title."
)
