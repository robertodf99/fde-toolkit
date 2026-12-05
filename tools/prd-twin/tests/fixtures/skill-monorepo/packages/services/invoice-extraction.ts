// Requirement-realizing service, reached through the shared intake service.
import { readFileSync } from "node:fs";
import { enrich } from "./model-client";
import { save } from "./invoice-repository";
import { map } from "./invoice-mapper";
import { format } from "./invoice-formatter";
import { helper } from "./invoice-helper";
import { normalize } from "./invoice-utils";
import type { Invoice } from "./invoice-dto";
export function extract(invoice: Invoice) {
  const prompt = readFileSync("prompts/extract.md", "utf8");
  const fields = map(enrich(prompt, normalize(invoice)));
  save(format(fields), helper(invoice));
  return fields;
}
