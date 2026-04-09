# Database Proposal

This document proposes the persistence model for the Kanban MVP before Part 6 implementation begins.

## Recommendation

Use SQLite with two core tables:

1. `users`
2. `boards`

Store the full Kanban board as JSON in the `boards.board_json` column.

This keeps the backend simple, matches the current frontend board shape closely, and avoids premature relational modeling for columns and cards before the MVP proves out.

## Why JSON For The Board

The current frontend already treats the board as a single document:

- ordered `columns`
- `cards` lookup map

That same shape is a strong fit for MVP persistence because:

- one signed-in user has one board
- the app usually reads and writes the whole board together
- drag/drop operations naturally produce a new board snapshot
- later AI work will benefit from sending and receiving the board as one JSON object

## Proposed SQLite Tables

### `users`

Purpose: represent application users and support future multi-user expansion.

Proposed columns:

| Column | Type | Notes |
| --- | --- | --- |
| `id` | `TEXT PRIMARY KEY` | UUID or comparable generated id |
| `username` | `TEXT NOT NULL UNIQUE` | login identifier |
| `password_hash` | `TEXT NOT NULL` | hashed password for future non-hardcoded auth |
| `created_at` | `TEXT NOT NULL` | ISO 8601 UTC timestamp |
| `updated_at` | `TEXT NOT NULL` | ISO 8601 UTC timestamp |

Notes:

- Even though the current MVP sign-in is still hardcoded to `user` / `password`, the schema should support real persisted users in Part 6+.
- The backend can seed one `user` record when the database is first created.

### `boards`

Purpose: store one board per user for the MVP.

Proposed columns:

| Column | Type | Notes |
| --- | --- | --- |
| `id` | `TEXT PRIMARY KEY` | UUID or comparable generated id |
| `user_id` | `TEXT NOT NULL UNIQUE` | foreign key to `users.id`; unique enforces one board per user |
| `schema_version` | `INTEGER NOT NULL` | starts at `1`; version lives in SQL, not inside `board_json` |
| `board_json` | `TEXT NOT NULL` | serialized JSON matching the current frontend board model |
| `created_at` | `TEXT NOT NULL` | ISO 8601 UTC timestamp |
| `updated_at` | `TEXT NOT NULL` | ISO 8601 UTC timestamp |

Recommended constraint:

- `CHECK (json_valid(board_json))`

Recommended foreign key:

- `FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE`

## Proposed DDL

```sql
CREATE TABLE users (
  id TEXT PRIMARY KEY,
  username TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE boards (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL UNIQUE,
  schema_version INTEGER NOT NULL,
  board_json TEXT NOT NULL CHECK (json_valid(board_json)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
```

## Persisted Board JSON Shape

`board_json` should match the current frontend `BoardData` shape directly.

That means:

```json
{
  "columns": [
    {
      "id": "col-backlog",
      "title": "Backlog",
      "cardIds": ["card-1", "card-2"]
    }
  ],
  "cards": {
    "card-1": {
      "id": "card-1",
      "title": "Align roadmap themes",
      "details": "Draft quarterly themes with impact statements and metrics."
    }
  }
}
```

Important choice:

- `schema_version` is stored as a SQL column, not inside `board_json`

Reason:

- the frontend already uses the plain `BoardData` shape
- avoiding wrapper metadata keeps API payloads simpler
- migrations can still be controlled centrally by the backend

## Source Of Truth

For Part 6 and Part 7, the source of truth should become:

- SQLite row in `boards.board_json`

The frontend should eventually load that board document after login and send mutations through backend APIs.

## Validation Rules

At the application layer, the backend should validate that:

- `columns` is an ordered array
- every column id is unique
- every card id is unique
- every `cardIds` entry points to a card that exists in `cards`
- no card id appears in more than one column
- card title is non-empty after trimming
- column title is non-empty after trimming

SQLite can verify that the payload is valid JSON, but these board-level integrity rules should stay in backend validation code.

## Seeding Strategy

When the database is created for the first time:

1. Insert the default `user` account record.
2. Insert one board row for that user.
3. Seed `board_json` from the current frontend demo data.

This keeps the first persistent experience consistent with the current demo.

## Tradeoffs

### Benefits

- simplest schema that still supports multiple users later
- aligns directly with the current frontend data model
- easy full-board reads and writes
- easy to pass to the AI as a single JSON document later
- avoids over-modeling cards and columns too early

### Costs

- card-level SQL queries become harder
- board integrity is enforced mostly in backend code, not SQL
- full-board writes may be less granular than a fully relational design

These costs are acceptable for the MVP because the app currently behaves as a single-board document editor.

## Why Not Separate `columns` And `cards` Tables Yet

A fully relational schema is possible, but it would add complexity now:

- preserving column order would need explicit position fields
- preserving card order inside columns would need explicit position fields
- move operations would touch multiple rows every time
- the frontend and planned AI work already think in terms of full board JSON

For this MVP, the simpler JSON document model is the better fit.

## Approval Needed Before Part 6

Part 6 should assume the following unless you want changes now:

- one `users` table
- one `boards` table
- one board per user enforced by `UNIQUE (user_id)`
- board stored as JSON matching current `BoardData`
- board version tracked in SQL via `schema_version`
