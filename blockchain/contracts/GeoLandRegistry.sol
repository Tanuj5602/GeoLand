
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

/**
 * GeoLand - Land Registry Smart Contract
 *
 * Stores parcel references and document hashes.
 * Records ownership transfer requests, approvals and rejections.
 *
 * Experimental audit mechanism.
 * Does not establish legal ownership.
 */

contract GeoLandRegistry {

    // ==========================================
    // 1. DATA STRUCTURES
    // ==========================================

    struct Parcel {
        string parcelId;
        address currentOwner;
        bytes32 documentHash;
        bool exists;
    }

    struct TransferRequest {
        address newOwner;
        bool buyerApproved;
        bool registrarApproved;
        bool pending;
    }

    // ==========================================
    // 2. STATE VARIABLES
    // ==========================================

    address public registrar;

    mapping(bytes32 => Parcel) private parcels;

    mapping(bytes32 => TransferRequest)
        private transferRequests;

    // ==========================================
    // 3. EVENTS
    // ==========================================

    event ParcelRegistered(
        bytes32 indexed parcelKey,
        string parcelId,
        address indexed owner,
        bytes32 documentHash
    );

    event TransferRequested(
        bytes32 indexed parcelKey,
        address indexed currentOwner,
        address indexed newOwner
    );

    event BuyerApproved(
        bytes32 indexed parcelKey,
        address indexed buyer
    );

    event RegistrarApproved(
        bytes32 indexed parcelKey,
        address indexed registrar
    );

    event TransferRejected(
        bytes32 indexed parcelKey,
        address indexed rejectedBy,
        string rejectedByRole,
        string rejectionReason
    );

    event OwnershipTransferred(
        bytes32 indexed parcelKey,
        address indexed previousOwner,
        address indexed newOwner
    );

    event DocumentHashUpdated(
        bytes32 indexed parcelKey,
        bytes32 oldHash,
        bytes32 newHash
    );

    // ==========================================
    // 4. ACCESS CONTROL
    // ==========================================

    modifier onlyRegistrar() {
        require(
            msg.sender == registrar,
            "Only registrar can perform this action"
        );
        _;
    }

    // ==========================================
    // 5. CONSTRUCTOR
    // ==========================================

    constructor() {
        registrar = msg.sender;
    }

    // ==========================================
    // 6. REGISTER LAND PARCEL
    // ==========================================

    function registerParcel(
        bytes32 parcelKey,
        string calldata parcelId,
        address initialOwner,
        bytes32 documentHash
    ) external onlyRegistrar {

        require(
            parcelKey != bytes32(0),
            "Invalid parcel key"
        );

        require(
            !parcels[parcelKey].exists,
            "Parcel already registered"
        );

        require(
            bytes(parcelId).length > 0,
            "Parcel ID required"
        );

        require(
            initialOwner != address(0),
            "Invalid owner address"
        );

        require(
            documentHash != bytes32(0),
            "Invalid document hash"
        );

        parcels[parcelKey] = Parcel({
            parcelId: parcelId,
            currentOwner: initialOwner,
            documentHash: documentHash,
            exists: true
        });

        emit ParcelRegistered(
            parcelKey,
            parcelId,
            initialOwner,
            documentHash
        );
    }

    // ==========================================
    // 7. REQUEST OWNERSHIP TRANSFER
    // ==========================================

    function requestTransfer(
        bytes32 parcelKey,
        address newOwner
    ) external {

        require(
            parcels[parcelKey].exists,
            "Parcel does not exist"
        );

        require(
            msg.sender == parcels[parcelKey].currentOwner,
            "Only current owner can request transfer"
        );

        require(
            newOwner != address(0),
            "Invalid new owner"
        );

        require(
            newOwner != msg.sender,
            "New owner must be different"
        );

        require(
            !transferRequests[parcelKey].pending,
            "Transfer already pending"
        );

        transferRequests[parcelKey] = TransferRequest({
            newOwner: newOwner,
            buyerApproved: false,
            registrarApproved: false,
            pending: true
        });

        emit TransferRequested(
            parcelKey,
            msg.sender,
            newOwner
        );
    }

    // ==========================================
    // 8. BUYER APPROVAL
    // ==========================================

    function approveAsBuyer(
        bytes32 parcelKey
    ) external {

        TransferRequest storage request =
            transferRequests[parcelKey];

        require(
            request.pending,
            "No pending transfer"
        );

        require(
            msg.sender == request.newOwner,
            "Only proposed buyer can approve"
        );

        request.buyerApproved = true;

        emit BuyerApproved(
            parcelKey,
            msg.sender
        );
    }

    // ==========================================
    // 9. REGISTRAR APPROVAL
    // ==========================================

    function approveAsRegistrar(
        bytes32 parcelKey
    ) external onlyRegistrar {

        TransferRequest storage request =
            transferRequests[parcelKey];

        require(
            request.pending,
            "No pending transfer"
        );

        request.registrarApproved = true;

        emit RegistrarApproved(
            parcelKey,
            msg.sender
        );
    }

    // ==========================================
    // 10. BUYER REJECTION
    // ==========================================

    function rejectTransferAsBuyer(
        bytes32 parcelKey,
        string calldata reason
    ) external {

        TransferRequest storage request =
            transferRequests[parcelKey];

        require(
            request.pending,
            "No pending transfer"
        );

        require(
            msg.sender == request.newOwner,
            "Only proposed buyer can reject"
        );

        require(
            bytes(reason).length > 0,
            "Rejection reason required"
        );

        emit TransferRejected(
            parcelKey,
            msg.sender,
            "BUYER",
            reason
        );

        delete transferRequests[parcelKey];
    }

    // ==========================================
    // 11. REGISTRAR REJECTION
    // ==========================================

    function rejectTransferAsRegistrar(
        bytes32 parcelKey,
        string calldata reason
    ) external onlyRegistrar {

        TransferRequest storage request =
            transferRequests[parcelKey];

        require(
            request.pending,
            "No pending transfer"
        );

        require(
            bytes(reason).length > 0,
            "Rejection reason required"
        );

        emit TransferRejected(
            parcelKey,
            msg.sender,
            "REGISTRAR",
            reason
        );

        delete transferRequests[parcelKey];
    }

    // ==========================================
    // 12. COMPLETE OWNERSHIP TRANSFER
    // ==========================================

    function completeTransfer(
        bytes32 parcelKey
    ) external onlyRegistrar {

        require(
            parcels[parcelKey].exists,
            "Parcel does not exist"
        );

        TransferRequest storage request =
            transferRequests[parcelKey];

        require(
            request.pending,
            "No pending transfer"
        );

        require(
            request.buyerApproved,
            "Buyer approval missing"
        );

        require(
            request.registrarApproved,
            "Registrar approval missing"
        );

        address previousOwner =
            parcels[parcelKey].currentOwner;

        address newOwner = request.newOwner;

        parcels[parcelKey].currentOwner = newOwner;

        delete transferRequests[parcelKey];

        emit OwnershipTransferred(
            parcelKey,
            previousOwner,
            newOwner
        );
    }

    // ==========================================
    // 13. UPDATE REGISTERED DOCUMENT HASH
    // ==========================================

    function updateDocumentHash(
        bytes32 parcelKey,
        bytes32 newDocumentHash
    ) external onlyRegistrar {

        require(
            parcels[parcelKey].exists,
            "Parcel does not exist"
        );

        require(
            newDocumentHash != bytes32(0),
            "Invalid document hash"
        );

        bytes32 oldHash = parcels[parcelKey].documentHash;

        parcels[parcelKey].documentHash = newDocumentHash;

        emit DocumentHashUpdated(
            parcelKey,
            oldHash,
            newDocumentHash
        );
    }

    // ==========================================
    // 14. GET PARCEL DETAILS
    // ==========================================

    function getParcel(
        bytes32 parcelKey
    )
        external
        view
        returns (
            string memory parcelId,
            address currentOwner,
            bytes32 documentHash,
            bool exists
        )
    {
        Parcel storage parcel = parcels[parcelKey];

        return (
            parcel.parcelId,
            parcel.currentOwner,
            parcel.documentHash,
            parcel.exists
        );
    }

    // ==========================================
    // 15. GET TRANSFER REQUEST DETAILS
    // ==========================================

    function getTransferRequest(
        bytes32 parcelKey
    )
        external
        view
        returns (
            address newOwner,
            bool buyerApproved,
            bool registrarApproved,
            bool pending
        )
    {
        TransferRequest storage request =
            transferRequests[parcelKey];

        return (
            request.newOwner,
            request.buyerApproved,
            request.registrarApproved,
            request.pending
        );
    }
}
