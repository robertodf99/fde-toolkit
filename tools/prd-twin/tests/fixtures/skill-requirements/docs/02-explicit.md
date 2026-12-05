# Item access requirements

## Requirements

### Item access

- FR-1: The API must list visible items.
  - Include each item's key and label.
- FR-2: The API must retrieve one item by key.
  - Return the item when it exists.
  - AC-1: The API must reject a missing item key.

The acceptance item has its own explicit ID and remains a separate record.
