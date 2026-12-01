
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

print("\n========== GEOLAND TRANSFER REJECTION DEMO ==========")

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

seller = Web3.to_checksum_address(accounts[1])
buyer = Web3.to_checksum_address(accounts[2])

parcel_key = Web3.keccak(text=PARCEL_ID)

# ==========================================
# 3. VERIFY CURRENT OWNER
# ==========================================

parcel = contract.functions.getParcel(parcel_key).call()

if not parcel[3]:
    raise RuntimeError("Parcel is not registered.")

if parcel[1].lower() != buyer.lower():
    raise RuntimeError("Account 2 is not the current parcel owner.")

request = contract.functions.getTransferRequest(parcel_key).call()

if request[3]:
    raise RuntimeError("A transfer is already pending.")

print("Parcel:", parcel[0])
print("Current owner:", parcel[1])
print("Registrar:", registrar)
print("Proposed buyer for both scenarios:", seller)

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

    return receipt

# ==========================================
# 5. SCENARIO 1: BUYER REJECTS
# ==========================================

print("\n========== SCENARIO 1: BUYER REJECTION ==========")

send_transaction(
    contract.functions.requestTransfer(parcel_key, seller),
    buyer,
    "STEP 1: OWNER REQUESTS TRANSFER"
)

send_transaction(
    contract.functions.rejectTransferAsBuyer(
        parcel_key,
        "Buyer rejected the proposed ownership transfer."
    ),
    seller,
    "STEP 2: PROPOSED BUYER REJECTS"
)

parcel = contract.functions.getParcel(parcel_key).call()
request = contract.functions.getTransferRequest(parcel_key).call()

print("Current owner after rejection:", parcel[1])
print("Transfer pending:", request[3])

if parcel[1].lower() != buyer.lower() or request[3]:
    raise RuntimeError("Buyer rejection verification failed.")

print("BUYER REJECTION VERIFIED")

# ==========================================
# 6. SCENARIO 2: REGISTRAR REJECTS
# ==========================================

print("\n========== SCENARIO 2: REGISTRAR REJECTION ==========")

send_transaction(
    contract.functions.requestTransfer(parcel_key, seller),
    buyer,
    "STEP 1: OWNER REQUESTS TRANSFER AGAIN"
)

send_transaction(
    contract.functions.approveAsBuyer(parcel_key),
    seller,
    "STEP 2: PROPOSED BUYER APPROVES"
)

send_transaction(
    contract.functions.rejectTransferAsRegistrar(
        parcel_key,
        "Registrar rejected the transfer after document review."
    ),
    registrar,
    "STEP 3: REGISTRAR REJECTS"
)

parcel = contract.functions.getParcel(parcel_key).call()
request = contract.functions.getTransferRequest(parcel_key).call()

print("Current owner after rejection:", parcel[1])
print("Transfer pending:", request[3])

if parcel[1].lower() != buyer.lower() or request[3]:
    raise RuntimeError("Registrar rejection verification failed.")

print("REGISTRAR REJECTION VERIFIED")

# ==========================================
# 7. FINAL VERIFICATION
# ==========================================

print("\n========== FINAL RESULT ==========")
print("Parcel ID:", parcel[0])
print("Final owner:", parcel[1])
print("Buyer rejection: SUCCESS")
print("Registrar rejection: SUCCESS")
print("Ownership unchanged: True")
print("Pending transfer: False")

print("\nGEOLAND REJECTION DEMONSTRATION COMPLETED")
