// Evidence only; never execute deployment in tests.
export const deployments = {
    system: { proxy: "SystemProxy", facets: ["Items", "Transfers"] },
    vaultFactory: { contract: "VaultFactory", createsType: "ItemVault" },
    linkedMath: { library: "LinkedMath", deployToOwnAddress: true }
};
