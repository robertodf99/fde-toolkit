// Synthetic API building block for both PRDs; never executed in tests.
export const routes = ["createItem", "updateItem", "listItems", "getItem", "listActivity"];
export const policies = { uniqueKeys: true, rejectMissingKeys: true, activityOrder: "newest" };
