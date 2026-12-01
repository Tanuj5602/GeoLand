
import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { network } from "hardhat";
import { keccak256, toBytes } from "viem";

describe("GeoLandRegistry", async function () {

  // Connect to a fresh local Hardhat network
  const { viem } = await network.create();

  const [registrar, owner, buyer, attacker] =
    await viem.getWalletClients();

  const parcelKey = keccak256(toBytes("PARCEL_0001"));

  const documentHash = keccak256(
    toBytes("sample-land-document-content")
  );

  // Helper: deploy a fresh contract for each test
  async function deployRegistry() {
    return await viem.deployContract("GeoLandRegistry");
  }

  // Helper: register a parcel for testing
  async function deployAndRegister() {
    const registry = await deployRegistry();

    await registry.write.registerParcel([
      parcelKey,
      "PARCEL_0001",
      owner.account.address,
      documentHash
    ]);

    return registry;
  }

  // Helper: check that a transaction is rejected
  async function expectRevert(
    action: Promise<unknown>,
    expectedMessage: string
  ) {
    await assert.rejects(
      action,
      (error: unknown) => {
        const message =
          error instanceof Error ? error.message : String(error);

        return message.includes(expectedMessage);
      }
    );
  }

  // ==========================================
  // TEST 1: PARCEL REGISTRATION
  // ==========================================

  it("Should register a new land parcel", async function () {

    const registry = await deployAndRegister();

    const parcel = await registry.read.getParcel([
      parcelKey
    ]);

    assert.equal(parcel[0], "PARCEL_0001");
    assert.equal(
      parcel[1].toLowerCase(),
      owner.account.address.toLowerCase()
    );
    assert.equal(parcel[2], documentHash);
    assert.equal(parcel[3], true);
  });

  // ==========================================
  // TEST 2: DUPLICATE REGISTRATION
  // ==========================================

  it("Should reject duplicate parcel registration", async function () {

    const registry = await deployAndRegister();

    await expectRevert(
      registry.write.registerParcel([
        parcelKey,
        "PARCEL_0001",
        owner.account.address,
        documentHash
      ]),
      "Parcel already registered"
    );
  });

  // ==========================================
  // TEST 3: REGISTRAR ACCESS CONTROL
  // ==========================================

  it("Should prevent unauthorized parcel registration", async function () {

    const registry = await deployRegistry();

    await expectRevert(
      registry.write.registerParcel(
        [
          parcelKey,
          "PARCEL_0001",
          owner.account.address,
          documentHash
        ],
        {
          account: attacker.account
        }
      ),
      "Only registrar can perform this action"
    );
  });

  // ==========================================
  // TEST 4: CURRENT OWNER ACCESS
  // ==========================================

  it("Should prevent anyone except the current owner from requesting a transfer", async function () {

    const registry = await deployAndRegister();

    await expectRevert(
      registry.write.requestTransfer(
        [
          parcelKey,
          buyer.account.address
        ],
        {
          account: attacker.account
        }
      ),
      "Only current owner can request transfer"
    );
  });

  // ==========================================
  // TEST 5: BUYER APPROVAL
  // ==========================================

  it("Should allow the proposed buyer to approve a transfer", async function () {

    const registry = await deployAndRegister();

    await registry.write.requestTransfer(
      [
        parcelKey,
        buyer.account.address
      ],
      {
        account: owner.account
      }
    );

    await registry.write.approveAsBuyer(
      [parcelKey],
      {
        account: buyer.account
      }
    );

    const request = await registry.read.getTransferRequest([
      parcelKey
    ]);

    assert.equal(request[1], true);
    assert.equal(request[3], true);
  });

  // ==========================================
  // TEST 6: UNAUTHORIZED BUYER APPROVAL
  // ==========================================

  it("Should reject approval from an unauthorized buyer", async function () {

    const registry = await deployAndRegister();

    await registry.write.requestTransfer(
      [
        parcelKey,
        buyer.account.address
      ],
      {
        account: owner.account
      }
    );

    await expectRevert(
      registry.write.approveAsBuyer(
        [parcelKey],
        {
          account: attacker.account
        }
      ),
      "Only proposed buyer can approve"
    );
  });

  // ==========================================
  // TEST 7: REQUIRE BOTH APPROVALS
  // ==========================================

  it("Should prevent transfer completion without buyer approval", async function () {

    const registry = await deployAndRegister();

    await registry.write.requestTransfer(
      [
        parcelKey,
        buyer.account.address
      ],
      {
        account: owner.account
      }
    );

    await registry.write.approveAsRegistrar([parcelKey]);

    await expectRevert(
      registry.write.completeTransfer([parcelKey]),
      "Buyer approval missing"
    );
  });

  // ==========================================
  // TEST 8: REQUIRE REGISTRAR APPROVAL
  // ==========================================

  it("Should prevent transfer completion without registrar approval", async function () {

    const registry = await deployAndRegister();

    await registry.write.requestTransfer(
      [
        parcelKey,
        buyer.account.address
      ],
      {
        account: owner.account
      }
    );

    await registry.write.approveAsBuyer(
      [parcelKey],
      {
        account: buyer.account
      }
    );

    await expectRevert(
      registry.write.completeTransfer([parcelKey]),
      "Registrar approval missing"
    );
  });

  // ==========================================
  // TEST 9: COMPLETE OWNERSHIP TRANSFER
  // ==========================================

  it("Should complete ownership transfer after both approvals", async function () {

    const registry = await deployAndRegister();

    // Current owner requests transfer
    await registry.write.requestTransfer(
      [
        parcelKey,
        buyer.account.address
      ],
      {
        account: owner.account
      }
    );

    // Buyer approves
    await registry.write.approveAsBuyer(
      [parcelKey],
      {
        account: buyer.account
      }
    );

    // Registrar approves
    await registry.write.approveAsRegistrar([parcelKey]);

    // Registrar completes transfer
    await registry.write.completeTransfer([parcelKey]);

    // Verify new owner
    const parcel = await registry.read.getParcel([
      parcelKey
    ]);

    assert.equal(
      parcel[1].toLowerCase(),
      buyer.account.address.toLowerCase()
    );

    // Verify transfer request has been cleared
    const request = await registry.read.getTransferRequest([
      parcelKey
    ]);

    assert.equal(request[3], false);
  });

  // ==========================================
  // TEST 10: BUYER REJECTION
  // ==========================================

  it("Should allow the proposed buyer to reject a transfer", async function () {

    const registry = await deployAndRegister();

    await registry.write.requestTransfer(
      [parcelKey, buyer.account.address],
      { account: owner.account }
    );

    await registry.write.rejectTransferAsBuyer(
      [parcelKey, "Buyer declined the proposed transfer"],
      { account: buyer.account }
    );

    const parcel = await registry.read.getParcel([parcelKey]);
    const request = await registry.read.getTransferRequest([parcelKey]);

    assert.equal(
      parcel[1].toLowerCase(),
      owner.account.address.toLowerCase()
    );

    assert.equal(request[3], false);
  });

  // ==========================================
  // TEST 11: REGISTRAR REJECTION
  // ==========================================

  it("Should allow the registrar to reject a transfer", async function () {

    const registry = await deployAndRegister();

    await registry.write.requestTransfer(
      [parcelKey, buyer.account.address],
      { account: owner.account }
    );

    await registry.write.rejectTransferAsRegistrar(
      [parcelKey, "Ownership documents require further verification"]
    );

    const parcel = await registry.read.getParcel([parcelKey]);
    const request = await registry.read.getTransferRequest([parcelKey]);

    assert.equal(
      parcel[1].toLowerCase(),
      owner.account.address.toLowerCase()
    );

    assert.equal(request[3], false);
  });

  // ==========================================
  // TEST 12: UNAUTHORIZED BUYER REJECTION
  // ==========================================

  it("Should prevent an unauthorized account from rejecting as buyer", async function () {

    const registry = await deployAndRegister();

    await registry.write.requestTransfer(
      [parcelKey, buyer.account.address],
      { account: owner.account }
    );

    await expectRevert(
      registry.write.rejectTransferAsBuyer(
        [parcelKey, "Unauthorized rejection"],
        { account: attacker.account }
      ),
      "Only proposed buyer can reject"
    );
  });

  // ==========================================
  // TEST 13: NEW REQUEST AFTER REJECTION
  // ==========================================

  it("Should allow a new transfer request after rejection", async function () {

    const registry = await deployAndRegister();

    await registry.write.requestTransfer(
      [parcelKey, buyer.account.address],
      { account: owner.account }
    );

    await registry.write.rejectTransferAsBuyer(
      [parcelKey, "Buyer declined"],
      { account: buyer.account }
    );

    await registry.write.requestTransfer(
      [parcelKey, buyer.account.address],
      { account: owner.account }
    );

    const request = await registry.read.getTransferRequest([parcelKey]);

    assert.equal(request[3], true);
    assert.equal(request[1], false);
    assert.equal(request[2], false);
  });

  // ==========================================
  // TEST 14: UNAUTHORIZED REGISTRAR REJECTION
  // ==========================================

  it("Should prevent an unauthorized account from rejecting as registrar", async function () {

    const registry = await deployAndRegister();

    await registry.write.requestTransfer(
      [parcelKey, buyer.account.address],
      { account: owner.account }
    );

    await expectRevert(
      registry.write.rejectTransferAsRegistrar(
        [parcelKey, "Unauthorized registrar rejection"],
        { account: attacker.account }
      ),
      "Only registrar can perform this action"
    );
  });

  // ==========================================
  // TEST 15: EMPTY REJECTION REASON
  // ==========================================

  it("Should reject an empty buyer rejection reason", async function () {

    const registry = await deployAndRegister();

    await registry.write.requestTransfer(
      [parcelKey, buyer.account.address],
      { account: owner.account }
    );

    await expectRevert(
      registry.write.rejectTransferAsBuyer(
        [parcelKey, ""],
        { account: buyer.account }
      ),
      "Rejection reason required"
    );
  });

});
