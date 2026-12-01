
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

# Fictional test parcel
PARCEL_ID = "PARCEL_0001"

# Fictional document content for testing only
DOCUMENT_CONTENT = (
    b"GeoLand sample land registration document PARCEL_0001"
)

# ==========================================
# 2. CONNECT TO BLOCKCHAIN
# ==========================================

print("\n========== GEOLAND PARCEL REGISTRATION ==========")

web3 = Web3(Web3.HTTPProvider(RPC_URL))

if not web3.is_connected():
    raise ConnectionError("Hardhat blockchain is not running.")

print("Blockchain connection: SUCCESS")

# ==========================================
# 3. LOAD CONTRACT ABI
# ==========================================

with open(ABI_PATH, "r", encoding="utf-8") as file:
    artifact = json.load(file)

contract_abi = artifact["abi"]

contract_address = Web3.to_checksum_address(
    CONTRACT_ADDRESS
)

contract = web3.eth.contract(
    address=contract_address,
    abi=contract_abi
)

print("Smart contract loaded successfully.")

# ==========================================
# 4. IDENTIFY AUTHORIZED REGISTRAR
# ==========================================

registrar = contract.functions.registrar().call()

available_accounts = web3.eth.accounts

registrar_account = next(
    (
        account for account in available_accounts
        if account.lower() == registrar.lower()
    ),
    None
)

if registrar_account is None:
    raise RuntimeError(
        "Registrar account is not available. "
        "Check that the correct Hardhat node is running."
    )

print("Authorized registrar:", registrar_account)

# ==========================================
# 5. GENERATE PARCEL KEY AND DOCUMENT HASH
# ==========================================

parcel_key = Web3.keccak(text=PARCEL_ID)

document_hash = hashlib.sha256(
    DOCUMENT_CONTENT
).digest()

print("\n========== DOCUMENT INFORMATION ==========")

print("Parcel ID:", PARCEL_ID)

print("Parcel key:", Web3.to_hex(parcel_key))

print("Document SHA-256:", document_hash.hex())

# ==========================================
# 6. CHECK FOR EXISTING PARCEL
# ==========================================

existing_parcel = contract.functions.getParcel(
    parcel_key
).call()

if existing_parcel[3]:
    raise RuntimeError(
        "This parcel is already registered. "
        "Use a new parcel ID for another test."
    )

# ==========================================
# 7. REGISTER PARCEL ON BLOCKCHAIN
# ==========================================

print("\nSubmitting parcel registration transaction...")

transaction_hash = (
    contract.functions.registerParcel(
        parcel_key,
        PARCEL_ID,
        registrar_account,
        document_hash
    ).transact({
        "from": registrar_account,
        "gas": 500000
    })
)

receipt = web3.eth.wait_for_transaction_receipt(
    transaction_hash
)

if receipt["status"] != 1:
    raise RuntimeError("Parcel registration transaction failed.")

print("Parcel registration: SUCCESS")

print("Transaction hash:", Web3.to_hex(transaction_hash))

print("Block number:", receipt["blockNumber"])

# ==========================================
# 8. RETRIEVE REGISTERED PARCEL
# ==========================================

parcel = contract.functions.getParcel(
    parcel_key
).call()

print("\n========== REGISTERED PARCEL DETAILS ==========")

print("Parcel ID:", parcel[0])

print("Current owner:", parcel[1])

print("Document hash:", Web3.to_hex(parcel[2]))

print("Parcel exists:", parcel[3])

print("\n========== GEOLAND REGISTRATION COMPLETED ==========")


