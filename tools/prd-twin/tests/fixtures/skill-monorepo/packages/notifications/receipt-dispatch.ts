// Direct Entrypoint callee in a package consumed only by web.
export const TARGET_SYSTEM = "mailer";
export function dispatch(invoice: unknown) { mailer.send(TARGET_SYSTEM, invoice); }
