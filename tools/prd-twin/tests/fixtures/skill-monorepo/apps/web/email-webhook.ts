// Synthetic Entrypoint: direct plumbing calls must not become Components.
import { intake } from "../../packages/api/invoicing-email-intake";
import { validate } from "../../packages/services/invoice-validator";
import { dispatch, type ReceiptInvoice } from "../../packages/notifications/receipt-dispatch";
export function emailWebhook(invoice: ReceiptInvoice) {
  validate(invoice);
  intake(invoice);
  dispatch(invoice);
}
