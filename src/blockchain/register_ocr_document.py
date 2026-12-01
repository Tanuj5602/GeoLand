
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

ABI_PATH = (
    PROJECT_ROOT
    / "blockchain"
    / "artifacts"
    / "contracts"
    / "GeoLandRegistry.sol"
    / "GeoLandRegistry.json"
)

DOCUMENT_PATH = (
    PROJECT_ROOT
    / "OCR"
    / "sample_documents"
    / "sample_land_document.png"
)

PARCEL_ID = "PARCEL_0001"

# ==========================================
# 2. CONNECT TO BLOCKCHAIN
# ==========================================

web3 = Web3(Web3.HTTPProvider(RPC_URL))

if not web3.is_connected():
    raise ConnectionError("Hardhat blockchain is not running.")

print("Blockchain connection: SUCCESS")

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
# 4. IDENTIFY REGISTRAR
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
    raise RuntimeError("Registrar account not available.")

# ==========================================
# 5. HASH ACTUAL DOCUMENT
# ==========================================

if not DOCUMENT_PATH.exists():
    raise FileNotFoundError(
        f"Document not found: {DOCUMENT_PATH}"
    )

document_bytes = DOCUMENT_PATH.read_bytes()

document_hash = hashlib.sha256(document_bytes).digest()

print("Parcel ID:", PARCEL_ID)
print("Document SHA-256:", document_hash.hex())

# ==========================================
# 6. CHECK EXISTING PARCEL
# ==========================================

parcel_key = Web3.keccak(text=PARCEL_ID)

existing_parcel = contract.functions.getParcel(
    parcel_key
).call()

if existing_parcel[3]:
    raise RuntimeError(
        f"{PARCEL_ID} is already registered. "
        "Registration stopped to protect existing data."
    )

# ==========================================
# 7. REGISTER PARCEL
# ==========================================

transaction_hash = contract.functions.registerParcel(
    parcel_key,
    PARCEL_ID,
    registrar_account,
    document_hash
).transact({
    "from": registrar_account,
    "gas": 500000
})

receipt = web3.eth.wait_for_transaction_receipt(
    transaction_hash
)

if receipt["status"] != 1:
    raise RuntimeError("Registration transaction failed.")

print("Registration successful!")
print("Transaction:", Web3.to_hex(transaction_hash))
print("Block:", receipt["blockNumber"])

# ==========================================
# 8. VERIFY REGISTRATION
# ==========================================

registered_parcel = contract.functions.getParcel(
    parcel_key
).call()

print("Registered Parcel:", registered_parcel[0])
print("Registered Hash:", Web3.to_hex(registered_parcel[2]))
print("Parcel Exists:", registered_parcel[3])


