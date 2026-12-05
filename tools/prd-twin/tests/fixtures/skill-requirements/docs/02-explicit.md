# Item access requirements

## Requirements

### Item access

- FR-1: The API must list visible items.
  - Include each item's key and label.
- FR-2: The API must retrieve one item by key.
  - Return the item when it exists.
  - AC-1: The API must reject a missing item key.
  - AC-2: The API must reject duplicate item keys on creation.

AC is a common requirement prefix, so each acceptance item remains a record even on its own.
