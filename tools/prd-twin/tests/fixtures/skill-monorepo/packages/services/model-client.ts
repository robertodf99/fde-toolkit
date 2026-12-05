// This adapter is evidence for an External relation, not a Component.
export const targetSystem = "model";
export function enrich(prompt: string, item: unknown) { return modelApi.generate(targetSystem, prompt, item); }
