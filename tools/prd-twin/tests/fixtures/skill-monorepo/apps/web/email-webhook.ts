// Synthetic Entrypoint: direct plumbing calls must not become Components.
import { intake } from "../../packages/api/invoicing-email-intake";
import { validate } from "../../packages/services/invoice-validator";
import { dispatch } from "../../packages/notifications/receipt-dispatch";
export function emailWebhook(invoice: unknown) {
  validate(invoice);
  intake(invoice);
  dispatch(invoice);
}
