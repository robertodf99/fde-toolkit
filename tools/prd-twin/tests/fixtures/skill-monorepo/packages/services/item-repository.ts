// Storage plumbing; logical database and bucket have the same declared name.
export function save(fields: unknown, original: unknown) {
  database("assets").insert(fields);
  bucket("assets").put(original);
}
