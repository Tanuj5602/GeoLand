
import json
from pathlib import Path
from web3 import Web3

# ==========================================
# 1. CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RPC_URL = "http://127.0.0.1:8545"

CONTRACT_ADDRESS = "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1"

PARCEL_ID = "PARCEL_DEMO_0002"

ABI_PATH = (
    PROJECT_ROOT
    / "blockchain"
    / "artifacts"
    / "contracts"
    / "GeoLandRegistry.sol"
    / "GeoLandRegistry.json"
)

EVENT_NAMES = [
    "ParcelRegistered",
    "TransferRequested",
    "BuyerApproved",
    "RegistrarApproved",
    "OwnershipTransferred",
    "DocumentHashUpdated",
    "TransferRejected"
]

# ==========================================
# 2. CONNECT TO BLOCKCHAIN
# ==========================================

print("\n========== GEOLAND BLOCKCHAIN EVENT HISTORY ==========")

web3 = Web3(Web3.HTTPProvider(RPC_URL))

if not web3.is_connected():
    raise ConnectionError("Hardhat node is not running.")

with open(ABI_PATH, "r", encoding="utf-8") as file:
    artifact = json.load(file)

contract = web3.eth.contract(
    address=Web3.to_checksum_address(CONTRACT_ADDRESS),
    abi=artifact["abi"]
)

parcel_key = Web3.keccak(text=PARCEL_ID)

# ==========================================
# 3. RETRIEVE CONTRACT EVENTS
# ==========================================

all_events = []

for event_name in EVENT_NAMES:

    event_class = getattr(contract.events, event_name)

    logs = event_class().get_logs(
        from_block=0,
        to_block="latest"
    )

    for log in logs:

        if log["args"]["parcelKey"] == parcel_key:

            all_events.append({
                "block": log["blockNumber"],
                "transaction": Web3.to_hex(log["transactionHash"]),
                "event": event_name,
                "details": dict(log["args"])
            })

# ==========================================
# 4. SORT EVENTS BY BLOCK
# ==========================================

all_events.sort(key=lambda item: item["block"])

# ==========================================
# 5. DISPLAY HISTORY
# ==========================================

print("\nParcel ID:", PARCEL_ID)
print("Parcel key:", Web3.to_hex(parcel_key))
print("Latest blockchain block:", web3.eth.block_number)

print("\n========== RECORDED EVENT HISTORY ==========")

if not all_events:
    print("No events found for this parcel.")

else:

    for index, item in enumerate(all_events, start=1):

        print("\nEvent", index)
        print("Event name:", item["event"])
        print("Block number:", item["block"])
        print("Transaction hash:", item["transaction"])

        for key, value in item["details"].items():

            if isinstance(value, bytes):
                value = Web3.to_hex(value)

            print(f"{key}: {value}")

# ==========================================
# 6. FINAL SUMMARY
# ==========================================

print("\n========== HISTORY SUMMARY ==========")
print("Parcel:", PARCEL_ID)
print("Total recorded events:", len(all_events))

print("\nBlockchain event history retrieved successfully.")

