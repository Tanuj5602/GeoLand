
import { buildModule } from "@nomicfoundation/hardhat-ignition/modules";

const GeoLandRegistryModule = buildModule(
  "GeoLandRegistryModule",
  (m) => {

    // Deploy GeoLandRegistry smart contract
    const geoLandRegistry = m.contract(
      "GeoLandRegistry"
    );

    return {
      geoLandRegistry,
    };
  }
);

export default GeoLandRegistryModule;
