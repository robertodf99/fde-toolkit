// Storage plumbing; logical database and bucket have the same declared name.
export function save(fields: unknown, original: unknown) {
  database("docuseal").insert(fields);
  bucket("docuseal").put(original);
}
