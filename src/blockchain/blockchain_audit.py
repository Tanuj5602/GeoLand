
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

print("\n========== GEOLAND BLOCKCHAIN AUDIT ==========")

web3 = Web3(Web3.HTTPProvider(RPC_URL))

if not web3.is_connected():
    raise ConnectionError("Hardhat node is not running.")

print("Blockchain connection: SUCCESS")
print("Chain ID:", web3.eth.chain_id)
print("Latest block:", web3.eth.block_number)

# ==========================================
# 3. VERIFY SMART CONTRACT
# ==========================================

if not ABI_PATH.exists():
    raise FileNotFoundError(f"ABI not found: {ABI_PATH}")

with open(ABI_PATH, "r", encoding="utf-8") as file:
    artifact = json.load(file)

contract_address = Web3.to_checksum_address(
    CONTRACT_ADDRESS
)

contract_code = web3.eth.get_code(contract_address)

if len(contract_code) == 0:
    raise RuntimeError("Smart contract not found.")

contract = web3.eth.contract(
    address=contract_address,
    abi=artifact["abi"]
)

print("\n========== SMART CONTRACT ==========")
print("Contract deployed: YES")
print("Contract address:", contract.address)

# ==========================================
# 4. VERIFY REGISTRAR
# ==========================================

registrar = contract.functions.registrar().call()

print("\n========== REGISTRAR VERIFICATION ==========")
print("Authorized registrar:", registrar)

# ==========================================
# 5. RETRIEVE PARCEL
# ==========================================

parcel_key = Web3.keccak(text=PARCEL_ID)

parcel = contract.functions.getParcel(
    parcel_key
).call()

print("\n========== PARCEL VERIFICATION ==========")
print("Parcel ID:", parcel[0])
print("Registered:", parcel[3])

if not parcel[3]:
    raise RuntimeError("Parcel is not registered.")

print("Current owner:", parcel[1])
print("Stored document hash:", Web3.to_hex(parcel[2]))

# ==========================================
# 6. VERIFY TRANSFER STATUS
# ==========================================

transfer = contract.functions.getTransferRequest(
    parcel_key
).call()

print("\n========== OWNERSHIP TRANSFER STATUS ==========")
print("Proposed new owner:", transfer[0])
print("Buyer approved:", transfer[1])
print("Registrar approved:", transfer[2])
print("Transfer pending:", transfer[3])

# ==========================================
# 7. FINAL AUDIT SUMMARY
# ==========================================

print("\n========== AUDIT SUMMARY ==========")
print("Network reachable: YES")
print("Smart contract deployed: YES")
print("Registrar identified: YES")
print("Parcel found:", "YES" if parcel[3] else "NO")
print("Current ownership retrieved: YES")
print("Document hash retrieved: YES")
print("Transfer status retrieved: YES")

print("\nREAD-ONLY BLOCKCHAIN AUDIT COMPLETED")

