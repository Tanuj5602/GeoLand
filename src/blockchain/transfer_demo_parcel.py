
import json
from pathlib import Path
from web3 import Web3

# ==========================================
# 1. CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RPC_URL = "http://127.0.0.1:8545"

CONTRACT_ADDRESS = "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1"

PARCEL_ID = "PARCEL_DEMO_0002"

ABI_PATH = (
    PROJECT_ROOT
    / "blockchain"
    / "artifacts"
    / "contracts"
    / "GeoLandRegistry.sol"
    / "GeoLandRegistry.json"
)

# ==========================================
# 2. CONNECT
# ==========================================

print("\n========== GEOLAND OWNERSHIP TRANSFER DEMO ==========")

web3 = Web3(Web3.HTTPProvider(RPC_URL))

if not web3.is_connected():
    raise ConnectionError("Hardhat node is not running.")

with open(ABI_PATH, "r", encoding="utf-8") as file:
    artifact = json.load(file)

contract = web3.eth.contract(
    address=Web3.to_checksum_address(CONTRACT_ADDRESS),
    abi=artifact["abi"]
)

accounts = web3.eth.accounts

registrar = Web3.to_checksum_address(
    contract.functions.registrar().call()
)

owner = Web3.to_checksum_address(accounts[1])
buyer = Web3.to_checksum_address(accounts[2])

if owner.lower() == registrar.lower():
    raise RuntimeError("Seller and registrar must be different.")

if owner.lower() == buyer.lower():
    raise RuntimeError("Owner and buyer must be different.")

parcel_key = Web3.keccak(text=PARCEL_ID)

# ==========================================
# 3. VERIFY INITIAL OWNERSHIP
# ==========================================

parcel = contract.functions.getParcel(parcel_key).call()

if not parcel[3]:
    raise RuntimeError("Parcel is not registered.")

if parcel[1].lower() != owner.lower():
    raise RuntimeError(
        "Unexpected current owner. Do not continue."
    )

request = contract.functions.getTransferRequest(
    parcel_key
).call()

if request[3]:
    raise RuntimeError(
        "A transfer is already pending. Do not continue."
    )

print("\n========== BEFORE TRANSFER ==========")
print("Parcel ID:", parcel[0])
print("Current owner:", parcel[1])
print("Proposed buyer:", buyer)

# ==========================================
# 4. TRANSACTION HELPER
# ==========================================

def send_transaction(function, sender, description):

    print("\n" + description)

    tx_hash = function.transact({
        "from": sender,
        "gas": 500000
    })

    receipt = web3.eth.wait_for_transaction_receipt(tx_hash)

    if receipt["status"] != 1:
        raise RuntimeError(description + " failed.")

    print("Status: SUCCESS")
    print("Transaction hash:", Web3.to_hex(tx_hash))
    print("Block number:", receipt["blockNumber"])

# ==========================================
# 5. OWNER REQUESTS TRANSFER
# ==========================================

send_transaction(
    contract.functions.requestTransfer(
        parcel_key,
        buyer
    ),
    owner,
    "STEP 1: OWNER REQUESTS TRANSFER"
)

request = contract.functions.getTransferRequest(
    parcel_key
).call()

print("Pending:", request[3])
print("Buyer approved:", request[1])
print("Registrar approved:", request[2])

# ==========================================
# 6. BUYER APPROVES
# ==========================================

send_transaction(
    contract.functions.approveAsBuyer(parcel_key),
    buyer,
    "STEP 2: BUYER APPROVES TRANSFER"
)

request = contract.functions.getTransferRequest(
    parcel_key
).call()

print("Buyer approved:", request[1])
print("Registrar approved:", request[2])
print("Pending:", request[3])

# ==========================================
# 7. REGISTRAR APPROVES
# ==========================================

send_transaction(
    contract.functions.approveAsRegistrar(parcel_key),
    registrar,
    "STEP 3: REGISTRAR APPROVES TRANSFER"
)

request = contract.functions.getTransferRequest(
    parcel_key
).call()

print("Buyer approved:", request[1])
print("Registrar approved:", request[2])
print("Pending:", request[3])

# ==========================================
# 8. COMPLETE TRANSFER
# ==========================================

send_transaction(
    contract.functions.completeTransfer(parcel_key),
    registrar,
    "STEP 4: REGISTRAR COMPLETES TRANSFER"
)

# ==========================================
# 9. VERIFY NEW OWNER
# ==========================================

updated_parcel = contract.functions.getParcel(
    parcel_key
).call()

updated_request = contract.functions.getTransferRequest(
    parcel_key
).call()

print("\n========== AFTER TRANSFER ==========")
print("Parcel ID:", updated_parcel[0])
print("Previous owner:", owner)
print("New owner:", updated_parcel[1])
print("Ownership changed:", updated_parcel[1].lower() == buyer.lower())
print("Transfer pending:", updated_request[3])

print("\nOWNERSHIP TRANSFER DEMONSTRATION COMPLETED")

