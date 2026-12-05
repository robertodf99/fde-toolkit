// Direct Entrypoint callee, without its own PRD requirement.
export function dispatch(invoice: unknown) { mailer.send(invoice); }
