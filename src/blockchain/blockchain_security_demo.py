
import json
from pathlib import Path
from web3 import Web3
from web3.exceptions import ContractLogicError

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
# 2. CONNECT
# ==========================================

print("\n========== GEOLAND BLOCKCHAIN SECURITY DEMO ==========")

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

registrar = contract.functions.registrar().call()
owner = Web3.to_checksum_address(accounts[0])
attacker = Web3.to_checksum_address(accounts[2])

print("Connected to blockchain.")
print("Registrar:", registrar)
print("Attacker account:", attacker)

# ==========================================
# 3. HELPER: EXPECTED REJECTION
# ==========================================

def demonstrate_rejection(title, function, sender, expected_message):

    print("\n" + "=" * 55)
    print(title)

    try:
        function.call({"from": sender})

        print("SECURITY TEST FAILED: transaction was not rejected.")

    except (ContractLogicError, ValueError) as error:

        error_text = str(error)

        if expected_message.lower() in error_text.lower():
            print("SECURITY TEST PASSED: unauthorized action rejected.")
            print("Reason:", expected_message)
        else:
            print("Transaction rejected, but inspect the error:")
            print(error_text[:500])

# ==========================================
# 4. TEST UNAUTHORIZED REGISTRATION
# ==========================================

new_parcel_id = "SECURITY_TEST_PARCEL_001"

new_parcel_key = Web3.keccak(text=new_parcel_id)

test_document_hash = Web3.keccak(
    text="GeoLand security demonstration document"
)

demonstrate_rejection(
    "TEST 1: UNAUTHORIZED PARCEL REGISTRATION",
    contract.functions.registerParcel(
        new_parcel_key,
        new_parcel_id,
        attacker,
        test_document_hash
    ),
    attacker,
    "Only registrar can perform this action"
)

# ==========================================
# 5. TEST DUPLICATE REGISTRATION
# ==========================================

existing_key = Web3.keccak(text=PARCEL_ID)

parcel = contract.functions.getParcel(existing_key).call()

if not parcel[3]:
    raise RuntimeError("The demonstration parcel is not registered.")

demonstrate_rejection(
    "TEST 2: DUPLICATE PARCEL REGISTRATION",
    contract.functions.registerParcel(
        existing_key,
        PARCEL_ID,
        registrar,
        test_document_hash
    ),
    registrar,
    "Parcel already registered"
)

# ==========================================
# 6. TEST UNAUTHORIZED TRANSFER REQUEST
# ==========================================

buyer = Web3.to_checksum_address(accounts[1])

demonstrate_rejection(
    "TEST 3: UNAUTHORIZED OWNERSHIP TRANSFER REQUEST",
    contract.functions.requestTransfer(
        existing_key,
        buyer
    ),
    attacker,
    "Only current owner can request transfer"
)

# ==========================================
# 7. FINAL RESULT
# ==========================================

print("\n========== SECURITY DEMONSTRATION FINISHED ==========")
print("Three security conditions were tested.")
print("No transactions were submitted.")
print("No parcel records were modified.")

