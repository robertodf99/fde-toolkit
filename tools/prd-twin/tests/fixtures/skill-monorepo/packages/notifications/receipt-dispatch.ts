// Own service behavior: compose the receipt before delegating delivery.
import { send } from "./mailer-client";
export type ReceiptInvoice = { id: string; recipient: string; total: number };
export function dispatch(invoice: ReceiptInvoice) {
  const receipt = {
    to: invoice.recipient,
    subject: `Receipt for invoice ${invoice.id}`,
    body: `Invoice ${invoice.id} accepted. Total: ${invoice.total.toFixed(2)}.`,
  };
  send(receipt);
  return receipt;
}
