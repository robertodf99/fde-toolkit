// Requirement-realizing service, reached through the shared intake service.
import { readFileSync } from "node:fs";
import { enrich } from "./model-client";
import { save } from "./item-repository";
import { map } from "./item-mapper";
import { format } from "./item-formatter";
import { helper } from "./item-helper";
import { normalize } from "./item-utils";
import type { Item } from "./item-dto";
export function extract(item: Item) {
  const prompt = readFileSync("prompts/extract.md", "utf8");
  const fields = map(enrich(prompt, normalize(item)));
  save(format(fields), helper(item));
  return fields;
}
