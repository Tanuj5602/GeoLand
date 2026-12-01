
import json
from pathlib import Path
from web3 import Web3

# ==========================================
# 1. PROJECT CONFIGURATION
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

# ==========================================
# 2. CONNECT TO HARDHAT BLOCKCHAIN
# ==========================================

print("\n========== GEOLAND BLOCKCHAIN CONNECTION ==========")

web3 = Web3(Web3.HTTPProvider(RPC_URL))

if not web3.is_connected():
    raise ConnectionError(
        "Could not connect to Hardhat blockchain. "
        "Check whether npx hardhat node is running."
    )

print("Blockchain connection: SUCCESS")

# ==========================================
# 3. GET BLOCKCHAIN INFORMATION
# ==========================================

print("\n========== BLOCKCHAIN INFORMATION ==========")

print("Chain ID:", web3.eth.chain_id)

print("Latest block:", web3.eth.block_number)

print("RPC URL:", RPC_URL)

# ==========================================
# 4. LOAD SMART CONTRACT ABI
# ==========================================

if not ABI_PATH.exists():
    raise FileNotFoundError(
        f"Contract ABI not found: {ABI_PATH}"
    )

with open(ABI_PATH, "r", encoding="utf-8") as file:
    artifact = json.load(file)

contract_abi = artifact["abi"]

print("\nContract ABI loaded successfully!")

# ==========================================
# 5. CONNECT TO DEPLOYED CONTRACT
# ==========================================

contract_address = Web3.to_checksum_address(
    CONTRACT_ADDRESS
)

contract_code = web3.eth.get_code(contract_address)

if len(contract_code) == 0:
    raise RuntimeError(
        "No contract found at the configured address. "
        "Check the deployment address and network."
    )

contract = web3.eth.contract(
    address=contract_address,
    abi=contract_abi
)

print("Smart contract connection: SUCCESS")

print("Contract address:", contract.address)

# ==========================================
# 6. READ REGISTRAR ADDRESS
# ==========================================

registrar = contract.functions.registrar().call()

print("\n========== GEOLAND CONTRACT DETAILS ==========")

print("Authorized registrar:", registrar)

print("Contract is responding successfully!")

print("\n========== GEOLAND CONNECTION COMPLETED ==========")


