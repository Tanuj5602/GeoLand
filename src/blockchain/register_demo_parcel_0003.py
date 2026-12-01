
import json
import hashlib
from pathlib import Path
from web3 import Web3

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RPC_URL = "http://127.0.0.1:8545"
CONTRACT_ADDRESS = "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1"

PARCEL_ID = "PARCEL_DEMO_0003"

DOCUMENT_CONTENT = (
    b"GeoLand dashboard hash update test document "
    b"for parcel PARCEL_DEMO_0003"
)

ABI_PATH = (
    PROJECT_ROOT
    / "blockchain"
    / "artifacts"
    / "contracts"
    / "GeoLandRegistry.sol"
    / "GeoLandRegistry.json"
)

print("\n========== REGISTER PARCEL DEMO 0003 ==========")

web3 = Web3(Web3.HTTPProvider(RPC_URL))

if not web3.is_connected():
    raise ConnectionError("Hardhat node is not running.")

with open(ABI_PATH, "r", encoding="utf-8") as file:
    artifact = json.load(file)

contract = web3.eth.contract(
    address=Web3.to_checksum_address(CONTRACT_ADDRESS),
    abi=artifact["abi"],
)

registrar = Web3.to_checksum_address(
    contract.functions.registrar().call()
)

registrar_account = next(
    (
        Web3.to_checksum_address(account)
        for account in web3.eth.accounts
        if Web3.to_checksum_address(account) == registrar
    ),
    None,
)

if registrar_account is None:
    raise RuntimeError("Authorized registrar account unavailable.")

parcel_key = Web3.keccak(text=PARCEL_ID)

document_hash = hashlib.sha256(
    DOCUMENT_CONTENT
).digest()

existing = contract.functions.getParcel(parcel_key).call()

if existing[3]:
    raise RuntimeError(f"{PARCEL_ID} is already registered.")

print("Parcel ID:", PARCEL_ID)
print("Registrar:", registrar_account)
print("Initial document hash:", "0x" + document_hash.hex())

print("\nSubmitting registration transaction...")

tx_hash = contract.functions.registerParcel(
    parcel_key,
    PARCEL_ID,
    registrar_account,
    document_hash,
).transact({
    "from": registrar_account,
    "gas": 500000,
})

receipt = web3.eth.wait_for_transaction_receipt(tx_hash)

if receipt["status"] != 1:
    raise RuntimeError("Registration transaction failed.")

registered = contract.functions.getParcel(parcel_key).call()

if not registered[3]:
    raise RuntimeError("Parcel registration could not be verified.")

print("\nRegistration successful.")
print("Transaction hash:", Web3.to_hex(tx_hash))
print("Block number:", receipt["blockNumber"])
print("Registered parcel:", registered[0])
print("Current owner:", registered[1])
print("Stored document hash:", Web3.to_hex(registered[2]))

print("\nPARCEL_DEMO_0003 REGISTRATION COMPLETED.")

