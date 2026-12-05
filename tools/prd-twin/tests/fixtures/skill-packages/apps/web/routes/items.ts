import { ItemApi } from "@sample/sdk";
import { buildNotice } from "@sample/notices";
export function updateItem(item: string) { return buildNotice(new ItemApi().process(item)); }
