# Item requirements

## Requirements

### Item lifecycle

- The API must create items with unique keys.
- The API shall update existing items.
- As an editor I want to list items so that I can choose one.

#### Acceptance criteria

- Reject duplicate keys.
- Return the updated item after an edit.

### Activity history

- The API must list item activity.
- Sort entries newest first.
- Keep item creation and edit events in the same history.

#### Acceptance criteria

- A newly created item appears in its activity list.
