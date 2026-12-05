import { intake } from "../../packages/api/invoicing-email-intake";
export function pollEmail(invoice: unknown) { intake(invoice); }
