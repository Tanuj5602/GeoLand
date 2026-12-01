
import hashlib
from pathlib import Path
from web3 import Web3

# ==========================================
# 1. CONFIGURATION
# ==========================================

RPC_URL = "http://127.0.0.1:8545"

CONTRACT_ADDRESS = "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1"

PARCEL_ID = "PARCEL_DEMO_0002"

# Demonstration of a revised document.
REVISED_DOCUMENT = (
    b"GeoLand revised demonstration land document "
    b"for parcel PARCEL_DEMO_0002"
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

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

print("\n========== GEOLAND DOCUMENT HASH UPDATE ==========")

web3 = Web3(Web3.HTTPProvider(RPC_URL))

if not web3.is_connected():
    raise ConnectionError("Hardhat node is not running.")

if not ABI_PATH.exists():
    raise FileNotFoundError(f"Contract ABI not found: {ABI_PATH}")

with open(ABI_PATH, "r", encoding="utf-8") as file:
    artifact = __import__("json").load(file)

contract = web3.eth.contract(
    address=Web3.to_checksum_address(CONTRACT_ADDRESS),
    abi=artifact["abi"],
)

# ==========================================
# 3. IDENTIFY AUTHORIZED REGISTRAR
# ==========================================

accounts = web3.eth.accounts

registrar = Web3.to_checksum_address(
    contract.functions.registrar().call()
)

sender = Web3.to_checksum_address(accounts[0])

if sender != registrar:
    raise PermissionError(
        "The first Hardhat account is not the authorized registrar."
    )

print("Connected to blockchain.")
print("Authorized registrar:", registrar)

# ==========================================
# 4. CHECK PARCEL
# ==========================================

parcel_key = Web3.keccak(text=PARCEL_ID)

parcel = contract.functions.getParcel(parcel_key).call()

if not parcel[3]:
    raise ValueError(f"{PARCEL_ID} is not registered.")

old_hash = Web3.to_hex(parcel[2]).lower()

# ==========================================
# 5. CALCULATE REVISED DOCUMENT HASH
# ==========================================

new_hash_bytes = hashlib.sha256(
    REVISED_DOCUMENT
).digest()

new_hash = "0x" + new_hash_bytes.hex()

print("\nParcel ID:", PARCEL_ID)
print("Previous document hash:", old_hash)
print("Revised document hash:", new_hash)

# Prevent unnecessary duplicate updates.
if old_hash == new_hash:
    print("\nThe revised hash is already registered.")
    print("No transaction is required.")
    raise SystemExit(0)

# ==========================================
# 6. UPDATE HASH ON BLOCKCHAIN
# ==========================================

print("\nSubmitting document hash update...")

transaction_hash = contract.functions.updateDocumentHash(
    parcel_key,
    new_hash_bytes,
).transact({
    "from": sender,
})

receipt = web3.eth.wait_for_transaction_receipt(
    transaction_hash
)

if receipt["status"] != 1:
    raise RuntimeError("Blockchain transaction failed.")

print("\nDocument hash update transaction successful.")
print("Transaction hash:", Web3.to_hex(receipt["transactionHash"]))
print("Block number:", receipt["blockNumber"])

# ==========================================
# 7. VERIFY UPDATED HASH
# ==========================================

updated_parcel = contract.functions.getParcel(
    parcel_key
).call()

stored_hash = Web3.to_hex(updated_parcel[2]).lower()

print("\n========== UPDATE VERIFICATION ==========")
print("Expected revised hash:", new_hash)
print("Stored blockchain hash:", stored_hash)

if stored_hash == new_hash:
    print("\nSUCCESS: Revised document hash verified on blockchain.")
else:
    raise RuntimeError("Updated document hash verification failed.")

print("\nThe original PARCEL_0001 record was not modified.")
print("Document hash update demonstration completed.")

