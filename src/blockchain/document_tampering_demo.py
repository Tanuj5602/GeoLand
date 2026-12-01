
import hashlib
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

DOCUMENT_PATH = (
    PROJECT_ROOT
    / "OCR"
    / "sample_documents"
    / "sample_land_document.png"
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

print("\n========== GEOLAND DOCUMENT INTEGRITY DEMO ==========")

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
# 3. READ ON-CHAIN DOCUMENT HASH
# ==========================================

parcel_key = Web3.keccak(text=PARCEL_ID)

parcel = contract.functions.getParcel(parcel_key).call()

if not parcel[3]:
    raise RuntimeError("Parcel is not registered.")

blockchain_hash = Web3.to_hex(parcel[2]).lower()

# ==========================================
# 4. CALCULATE ORIGINAL DOCUMENT HASH
# ==========================================

if not DOCUMENT_PATH.exists():
    raise FileNotFoundError(
        f"Sample document not found: {DOCUMENT_PATH}"
    )

original_bytes = DOCUMENT_PATH.read_bytes()

original_hash = hashlib.sha256(
    original_bytes
).hexdigest()

original_hash = "0x" + original_hash

# ==========================================
# 5. DISPLAY ORIGINAL VERIFICATION
# ==========================================

print("\n========== ORIGINAL DOCUMENT ==========")
print("Parcel ID:", PARCEL_ID)
print("Document:", DOCUMENT_PATH.name)
print("Blockchain hash:", blockchain_hash)
print("Calculated hash:", original_hash)

original_match = original_hash == blockchain_hash

print("Original document integrity:", 
      "VERIFIED" if original_match else "MISMATCH")

# ==========================================
# 6. SIMULATE DOCUMENT TAMPERING
# ==========================================

# Add one byte in memory.
# The original file is NOT modified.

tampered_bytes = original_bytes + b"ALTERED"

tampered_hash = hashlib.sha256(
    tampered_bytes
).hexdigest()

tampered_hash = "0x" + tampered_hash

# ==========================================
# 7. VERIFY TAMPERED DOCUMENT
# ==========================================

print("\n========== TAMPERED DOCUMENT ==========")
print("Tampered hash:", tampered_hash)

tampered_match = tampered_hash == blockchain_hash

print("Tampered document integrity:",
      "MATCH" if tampered_match else "MISMATCH")

# ==========================================
# 8. FINAL RESULT
# ==========================================

print("\n========== FINAL RESULT ==========")

print("Original document matches blockchain:", original_match)
print("Modified document matches blockchain:", tampered_match)

if original_match and not tampered_match:
    print("SUCCESS: Document tampering was detected.")
else:
    print("RESULT NEEDS INVESTIGATION.")
    print("Check that the original PNG is the registered file.")

print("\nNo blockchain transactions were submitted.")
print("The original document was not modified.")

