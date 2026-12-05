import { ItemProcessor } from "@sample/services";
export function syncItem(item: string) { return new ItemProcessor().process(item); }
