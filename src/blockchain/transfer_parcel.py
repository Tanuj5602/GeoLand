
import json
from pathlib import Path
from web3 import Web3

# ==========================================
# 1. CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RPC_URL = "http://127.0.0.1:8545"

CONTRACT_ADDRESS = "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1"

PARCEL_ID = "PARCEL_0001"

ABI_PATH = (
    PROJECT_ROOT
    / "blockchain"
    / "artifacts"
    / "contracts"
    / "GeoLandRegistry.sol"
    / "GeoLandRegistry.json"
)

# ==========================================
# 2. CONNECT TO BLOCKCHAIN
# ==========================================

print("\n========== GEOLAND OWNERSHIP TRANSFER ==========")

web3 = Web3(Web3.HTTPProvider(RPC_URL))

if not web3.is_connected():
    raise ConnectionError("Hardhat node is not running.")

# ==========================================
# 3. LOAD SMART CONTRACT
# ==========================================

with open(ABI_PATH, "r", encoding="utf-8") as file:
    artifact = json.load(file)

contract = web3.eth.contract(
    address=Web3.to_checksum_address(CONTRACT_ADDRESS),
    abi=artifact["abi"]
)

# ==========================================
# 4. GET LOCAL TEST ACCOUNTS
# ==========================================

accounts = web3.eth.accounts

if len(accounts) < 2:
    raise RuntimeError("At least two Hardhat test accounts are required.")

registrar = contract.functions.registrar().call()

owner = Web3.to_checksum_address(accounts[0])
buyer = Web3.to_checksum_address(accounts[1])

if owner.lower() != registrar.lower():
    raise RuntimeError(
        "The first Hardhat account is not the contract registrar."
    )

if owner.lower() == buyer.lower():
    raise RuntimeError("Owner and buyer must be different accounts.")

parcel_key = Web3.keccak(text=PARCEL_ID)

# ==========================================
# 5. HELPER TO SEND TRANSACTIONS
# ==========================================

def send_transaction(function, account, description):

    print("\n" + description)

    tx_hash = function.transact({
        "from": account,
        "gas": 500000
    })

    receipt = web3.eth.wait_for_transaction_receipt(tx_hash)

    if receipt["status"] != 1:
        raise RuntimeError(description + " failed.")

    print("Transaction successful!")
    print("Transaction hash:", Web3.to_hex(tx_hash))
    print("Block number:", receipt["blockNumber"])

# ==========================================
# 6. CHECK CURRENT OWNER
# ==========================================

parcel = contract.functions.getParcel(parcel_key).call()

if not parcel[3]:
    raise RuntimeError("Parcel is not registered.")

if parcel[1].lower() != owner.lower():
    raise RuntimeError("Unexpected current owner.")

print("\n========== BEFORE TRANSFER ==========")
print("Parcel ID:", parcel[0])
print("Current owner:", parcel[1])
print("Proposed buyer:", buyer)

# ==========================================
# 7. REQUEST TRANSFER
# ==========================================

send_transaction(
    contract.functions.requestTransfer(
        parcel_key,
        buyer
    ),
    owner,
    "Step 1: Current owner requests transfer"
)

# ==========================================
# 8. BUYER APPROVAL
# ==========================================

send_transaction(
    contract.functions.approveAsBuyer(parcel_key),
    buyer,
    "Step 2: Buyer approves transfer"
)

# ==========================================
# 9. REGISTRAR APPROVAL
# ==========================================

send_transaction(
    contract.functions.approveAsRegistrar(parcel_key),
    registrar,
    "Step 3: Registrar approves transfer"
)

# ==========================================
# 10. COMPLETE TRANSFER
# ==========================================

send_transaction(
    contract.functions.completeTransfer(parcel_key),
    registrar,
    "Step 4: Registrar completes transfer"
)

# ==========================================
# 11. VERIFY NEW OWNER
# ==========================================

updated_parcel = contract.functions.getParcel(
    parcel_key
).call()

print("\n========== AFTER TRANSFER ==========")

print("Parcel ID:", updated_parcel[0])
print("Previous owner:", owner)
print("New owner:", updated_parcel[1])

print(
    "Ownership successfully changed:",
    updated_parcel[1].lower() == buyer.lower()
)

print("\n========== TRANSFER COMPLETED ==========")


