import { extract } from "../services/invoice-extraction";
export function intake(invoice: unknown) { return extract(invoice); }
