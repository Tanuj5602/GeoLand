
import json
import hashlib
from pathlib import Path
from web3 import Web3

# ==========================================
# 1. CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RPC_URL = "http://127.0.0.1:8545"

CONTRACT_ADDRESS = "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1"

PARCEL_ID = "PARCEL_DEMO_0002"

DOCUMENT_CONTENT = (
    b"GeoLand demonstration document for parcel PARCEL_DEMO_0002"
)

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

print("\n========== GEOLAND NEW PARCEL REGISTRATION ==========")

web3 = Web3(Web3.HTTPProvider(RPC_URL))

if not web3.is_connected():
    raise ConnectionError("Hardhat node is not running.")

with open(ABI_PATH, "r", encoding="utf-8") as file:
    artifact = json.load(file)

contract = web3.eth.contract(
    address=Web3.to_checksum_address(CONTRACT_ADDRESS),
    abi=artifact["abi"]
)

# ==========================================
# 3. IDENTIFY REGISTRAR
# ==========================================

registrar = contract.functions.registrar().call()

registrar_account = next(
    (
        account for account in web3.eth.accounts
        if account.lower() == registrar.lower()
    ),
    None
)

if registrar_account is None:
    raise RuntimeError("Registrar account unavailable.")

seller_account = web3.eth.accounts[1]
buyer_account = web3.eth.accounts[2]

print("Seller:", seller_account)
print("Buyer:", buyer_account)
# ==========================================
# 4. GENERATE PARCEL KEY AND DOCUMENT HASH
# ==========================================

parcel_key = Web3.keccak(text=PARCEL_ID)

document_hash = hashlib.sha256(
    DOCUMENT_CONTENT
).digest()

print("Parcel ID:", PARCEL_ID)
print("Registrar:", registrar_account)
print("Document SHA-256:", document_hash.hex())

# ==========================================
# 5. CHECK DUPLICATE
# ==========================================

existing = contract.functions.getParcel(
    parcel_key
).call()

if existing[3]:
    raise RuntimeError("Parcel is already registered.")

# ==========================================
# 6. REGISTER ON BLOCKCHAIN
# ==========================================

print("\nSubmitting registration transaction...")

tx_hash = contract.functions.registerParcel(
    parcel_key,
    PARCEL_ID,
    seller_account,
    document_hash
).transact({
    "from": registrar_account,
    "gas": 500000
})

receipt = web3.eth.wait_for_transaction_receipt(tx_hash)

if receipt["status"] != 1:
    raise RuntimeError("Registration transaction failed.")

print("Registration successful!")
print("Transaction hash:", Web3.to_hex(tx_hash))
print("Block number:", receipt["blockNumber"])

# ==========================================
# 7. VERIFY STORED RECORD
# ==========================================

registered = contract.functions.getParcel(
    parcel_key
).call()

print("\n========== ON-CHAIN PARCEL RECORD ==========")
print("Parcel ID:", registered[0])
print("Current owner:", registered[1])
print("Document hash:", Web3.to_hex(registered[2]))
print("Registered:", registered[3])

print("\nNEW PARCEL REGISTRATION COMPLETED")


