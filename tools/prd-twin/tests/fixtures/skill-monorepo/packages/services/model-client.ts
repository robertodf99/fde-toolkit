// This adapter is evidence for an External relation, not a Component.
export const targetSystem = "model";
export function enrich(invoice: unknown) { return modelApi.generate(targetSystem, invoice); }
