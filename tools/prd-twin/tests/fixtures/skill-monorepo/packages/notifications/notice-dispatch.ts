// Own service behavior: compose the receipt before delegating delivery.
import { send } from "./delivery-client";
export type NoticeItem = { id: string; recipient: string; total: number };
export function dispatch(item: NoticeItem) {
  const receipt = {
    to: item.recipient,
    subject: `Receipt for item ${item.id}`,
    body: `Item ${item.id} accepted. Total: ${item.total.toFixed(2)}.`,
  };
  send(receipt);
  return receipt;
}
