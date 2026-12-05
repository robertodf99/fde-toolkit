// Pure forwarding wrapper: evidence for an External, never a Component.
export const TARGET_SYSTEM = "delivery";
export type Receipt = { to: string; subject: string; body: string };
export function send(receipt: Receipt) { return delivery.send(TARGET_SYSTEM, receipt); }
