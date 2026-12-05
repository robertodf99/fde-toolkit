// Evidence only; never execute deployment in tests.
export const deployments = { system: { proxy: "SystemProxy", facets: ["Items", "Transfers"] } };
