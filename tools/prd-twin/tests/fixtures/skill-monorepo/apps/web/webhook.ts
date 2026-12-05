// Synthetic Entrypoint: direct plumbing calls must not become Components.
import { intake } from "../../packages/api/intake";
import { validate } from "../../packages/services/item-validator";
import { dispatch, type NoticeItem } from "../../packages/notifications/notice-dispatch";
export function eventWebhook(item: NoticeItem) {
  validate(item);
  intake(item);
  dispatch(item);
}
