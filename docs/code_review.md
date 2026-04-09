# Kanban Studio — Comprehensive Code Review

**Date**: 2026-04-08
**Scope**: Full MVP codebase (backend + frontend)
**Reviewer**: Claude Code

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Critical Issues](#2-critical-issues)
3. [Backend Review](#3-backend-review)
4. [Frontend Review](#4-frontend-review)
5. [Architecture Assessment](#5-architecture-assessment)
6. [Test Coverage](#6-test-coverage)
7. [Recommended Actions](#7-recommended-actions)

---

## 1. Project Overview

Kanban Studio is a self-hosted project management app with an AI board assistant. The MVP ships as a single Docker container exposing port 8000, with a Next.js static frontend served by FastAPI, SQLite for persistence, and OpenRouter for AI.

**Stack summary:**

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 16 (React 19, TypeScript, Tailwind 4) — static export |
| Backend | FastAPI 0.119+, Python 3.11+ |
| Database | SQLite — board stored as a single JSON blob |
| AI | OpenRouter API — structured output |
| Container | Single Docker image, port 8000 |

---

## 2. Critical Issues

These are the most urgent findings, ordered by severity.

### 2.1 Unsigned Session Cookie — Authentication Bypass (HIGH)

**Files**: `backend/app/main.py`, `backend/app/store.py`

The session cookie stores the raw username as its value:

```python
# main.py — login handler
response.set_cookie(key=SESSION_COOKIE_NAME, value=username, ...)
```

There is no signing, no server-side token, no JWT. Any client can forge a session by setting `kanban_studio_session=<target_username>` in their browser, instantly impersonating any registered user and reading or overwriting their board.

**Fix**: Replace the cookie value with a randomly generated session ID stored in a `sessions` table, or use a signed JWT via `python-jose`. Minimum viable change:

```python
import secrets
session_id = secrets.token_hex(32)
# Store {session_id: username} in DB or in-memory cache
response.set_cookie(key=SESSION_COOKIE_NAME, value=session_id, httponly=True, samesite="lax")
```

### 2.2 Unsalted SHA-256 Password Hashing (MEDIUM-HIGH)

**File**: `backend/app/store.py`

```python
hashlib.sha256(password.encode("utf-8")).hexdigest()
```

No salt is added before hashing. This means:
- Identical passwords produce identical hashes, exposing duplicates.
- Pre-computed rainbow tables can crack common passwords instantly.
- The demo credentials `user/password` produce a well-known hash.

**Fix**: Replace with `bcrypt` or `argon2`. Add `passlib[bcrypt]` to `pyproject.toml` and update both `store.py` and the test fixtures:

```python
from passlib.context import CryptContext
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
pwd_context.hash(password)          # store
pwd_context.verify(password, hash)  # verify
```

### 2.3 Concurrent Board Mutation Race Condition (HIGH)

**File**: `frontend/src/components/PersistedBoard.tsx`

All mutation handlers follow the same optimistic update pattern:

```typescript
const previousBoard = board;   // captures stale closure
setBoard(newBoard);            // immediate UI update
try {
  await api.someAction(...);
} catch {
  setBoard(previousBoard);     // rollback
}
```

If two mutations are triggered quickly (e.g. create a card then immediately drag it), the second mutation's `previousBoard` closure holds stale state. When either API call resolves, the last write wins and silently discards the other change.

**Example failure scenario:**
```
T0  User creates card → optimistic UI update, API in-flight
T1  User drags card   → captures T0 board (has new card), API in-flight
T2  Create resolves   → board updated
T3  Move resolves     → board overwritten with T1 snapshot (card may be lost)
```

**Fix options** (ascending complexity):
1. **Disable UI during sync** — simplest, slightly degraded UX.
2. **Serialize mutations** — queue operations; process one at a time.
3. **Operation log reconciliation** — track pending ops; reapply on conflict.

---

## 3. Backend Review

### 3.1 `main.py` — Route Handlers

- Route coverage is complete and maps 1:1 to the UI actions.
- Pydantic models handle request validation cleanly; errors surface as 422.
- HTTP status codes are correct throughout (401, 404, 409, 502, 503).
- The AI board-assistant endpoint validates the structured response *before* persisting the updated board — this prevents a bad LLM response from corrupting storage.
- No route-level logging makes debugging production failures difficult. Recommend adding structured logging with `logging` or `loguru`.

**Minor issues:**
- Some handlers lack return type annotations.
- `get_current_user` dependency raises `HTTPException(401)` on missing cookie, which is correct, but the error message (`"Not authenticated"`) leaks internal semantics. Low risk.

### 3.2 `store.py` — SQLite Persistence Layer

Overall this is the strongest file in the codebase.

**Positives:**
- All SQLite queries are parameterized — no SQL injection risk.
- `PRAGMA foreign_keys = ON` is set on every connection.
- `UNIQUE (user_id)` on the boards table enforces one board per user at the DB level.
- `deepcopy()` before every mutation prevents accidental shared-state bugs.
- `board_validate()` is comprehensive: checks duplicate column IDs, orphan card references, cards in multiple columns, and empty titles. Clear error messages.
- Schema versioning (`SCHEMA_VERSION = 2`) with a working `upgrade_board_data()` migration function.

**Issues:**
- Password hashing (see §2.2 above).
- `mutator: callable[...]` annotation should be `Callable` from `typing` for correctness.
- No rate limiting or lockout on repeated failed logins — this is a concern once the service is network-exposed.

### 3.3 `ai.py` — OpenRouter Client

- Error types are well-differentiated: `OpenRouterConfigError` (503) vs `OpenRouterUpstreamError` (502).
- Conversation history capped at 8 turns to bound token usage.
- Structured output schema uses `additionalProperties: false` — good discipline.
- Response parsing checks types field-by-field before extraction, preventing crashes on partial responses.
- No logging anywhere in this file; debugging a silent OpenRouter failure is hard without it.

**One concern:** The board JSON is embedded inline in the prompt as a raw string. For large boards (hundreds of cards), this will approach model context limits. Consider summarising or truncating card `details` in the prompt when the board is large.

### 3.4 `config.py` — Settings Loading

- `.env` values are overridden by real environment variables (correct for Docker usage).
- Quote stripping logic is basic and does not handle escaped quotes, but this is acceptable for the narrow config use case.

### 3.5 `board_seed.py` — Initial Data & Migrations

- Clean, readable seed data (6 columns, 9 cards).
- `upgrade_board_data()` adds missing columns/cards forward-compatibly — this is the right approach.
- `deepcopy` of `INITIAL_BOARD_DATA` prevents mutation of the module-level constant.

---

## 4. Frontend Review

### 4.1 `AuthApp.tsx` — Authentication UI

- Three-state machine (`loading` / `anonymous` / `authenticated`) is clean and explicit.
- Session check on mount uses an `isActive` flag to avoid setState-after-unmount — correct pattern.
- Uses `credentials: "same-origin"` — correct; prevents cross-origin cookie leaks.
- No client-side input validation (blank username, etc.) — backend rejects these, but the UX is slightly rough.
- Demo credentials are shown in the UI — intentional and appropriate for an MVP.

### 4.2 `PersistedBoard.tsx` — State Management

- Good separation: `PersistedBoard` (state + sync) is the parent; `KanbanBoard` is a pure presenter.
- Optimistic updates improve perceived performance but introduce the race condition described in §2.3.
- AI board updates bypass the normal mutation path and call `setBoard` directly — this avoids the queue issue for AI-originated changes but inconsistently skips any future validation logic.
- The card edit endpoint (`PATCH /api/board/cards/{id}`) exists in the backend but is never called from the UI. This is not a bug but represents incomplete feature coverage.

### 4.3 `KanbanBoard.tsx` — Drag and Drop

- Only `PointerSensor` is registered. This means the board is **completely inaccessible to keyboard-only users**, failing WCAG 2.1 criterion 2.1.1.
- Fix: add `KeyboardSensor` from `@dnd-kit/core` with `sortableKeyboardCoordinates`.

```typescript
import { KeyboardSensor, PointerSensor } from "@dnd-kit/core";
import { sortableKeyboardCoordinates } from "@dnd-kit/sortable";

const sensors = useSensors(
  useSensor(PointerSensor),
  useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates })
);
```

### 4.4 `KanbanCard.tsx` — Card UI

- The delete button is nested inside the draggable surface. On a touchpad or mobile, beginning a drag on the delete button area can trigger the delete action instead of a drag.
- Fix: add a dedicated drag handle (e.g. `⠿` icon) and remove the drag listeners from the full card surface, or use `useDraggable` with an `activationConstraint` minimum distance.

### 4.5 `BoardAssistantSidebar.tsx` — AI Chat

- Clear, usable UI with model name attribution on each response.
- Quick prompt buttons lower friction — good for discoverability.
- Conversation history is lost on page reload. This is acceptable for MVP but should be documented as a known limitation.
- No streaming — the user sees a "Thinking..." placeholder until the full response arrives. For responses that trigger board updates, this can feel slow.

### 4.6 `api.ts` — HTTP Client

- Generic `requestJson<T>` wrapper is clean and type-safe.
- Checks `Content-Type` before attempting JSON parse — avoids crashes on HTML error pages.
- Custom `ApiError` class carries the HTTP status code — allows callers to branch on 401 vs 500 cleanly.
- No issues identified.

### 4.7 `kanban.ts` — Pure Board Mutations

- All functions are pure (return new state, never mutate input) — correct.
- Same-column reorder and cross-column move are both handled.
- Client-side ID generation (`Math.random() + Date.now()`) is used only for optimistic UI IDs; the server assigns canonical IDs on create — this is safe.
- Missing edge-case handling: moving a card to an empty column (verified working) but no guard if `column` or `card` is `undefined` mid-flight.

---

## 5. Architecture Assessment

### What works well

- **Single JSON blob for the board** is simple and matches the AI round-trip model perfectly. The full board can be sent to the model and returned as a structured update without incremental diffing.
- **Validation at the store layer** (`board_validate`) means corrupted state cannot be persisted regardless of where the mutation originates.
- **FastAPI + static export** keeps the deployment footprint minimal — one process, one port, one container.
- **Schema versioning** means future data migrations are already accounted for.

### Structural concerns

- **Full board rewrite on every mutation** — every card move, rename, or create rewrites the entire `board_json` blob. For MVP scale this is fine; for multi-user concurrent access it creates write contention. If the user base grows, consider moving to a normalised schema (cards and columns as rows) or optimistic locking with a version counter.
- **No request logging or tracing** — there is no middleware that records request IDs, latencies, or error rates. Adding even basic access logging would dramatically reduce time-to-diagnose in production.
- **Single-user assumption in AI flow** — the prompt construction embeds the entire board for the current user. This is correct, but there is no context window budget check. A user with a large board and long conversation history could silently hit the model's input limit.

---

## 6. Test Coverage

### Backend (41 tests total)

| Suite | Tests | Assessment |
|-------|-------|-----------|
| `test_app.py` | 23 | Good coverage of all endpoints; happy path + error cases |
| `test_store.py` | 8 | Covers CRUD, validation, schema upgrade |
| `test_ai.py` | 10 | Covers request construction, response parsing, error types |

- All tests use `httpx.AsyncClient` with the FastAPI `TestClient` — no mocking of the DB layer, so integration fidelity is high.
- The demo user is seeded consistently via `conftest.py`.
- Missing: concurrent mutation tests, large-board tests, and invalid-cookie tests.

### Frontend

| Suite | Notes |
|-------|-------|
| Vitest unit tests | Basic `moveCard` scenarios covered; error paths and edge cases sparse |
| Component tests | Main render and interaction paths covered; error states partial |
| Playwright E2E | Happy path only based on spec structure |

**Overall coverage estimate: ~65% backend, ~50% frontend.** Adequate for MVP; needs reinforcement before production.

---

## 7. Recommended Actions

Actions are grouped by priority. Each includes an effort estimate and the file(s) affected.

### Priority 1 — Fix Before Any Multi-User Deployment

| # | Action | Effort | Files |
|---|--------|--------|-------|
| 1 | Replace unsigned session cookie with signed session ID | 3–4 h | `main.py`, `store.py` |
| 2 | Replace SHA-256 with bcrypt for password hashing | 1 h | `store.py`, `conftest.py` |
| 3 | Serialize board mutations to eliminate race condition | 4–6 h | `PersistedBoard.tsx` |

### Priority 2 — MVP Hardening

| # | Action | Effort | Files |
|---|--------|--------|-------|
| 4 | Add `KeyboardSensor` for WCAG 2.1 keyboard accessibility | 2–3 h | `KanbanBoard.tsx` |
| 5 | Separate drag handle from delete button on cards | 2 h | `KanbanCard.tsx` |
| 6 | Add rate limiting on auth endpoints | 1–2 h | `main.py` (add `slowapi`) |
| 7 | Add structured request logging middleware | 1 h | `main.py` |

### Priority 3 — Post-MVP

| # | Action | Effort | Files |
|---|--------|--------|-------|
| 8 | Expose card title/details editing in the UI | 3–4 h | `KanbanCard.tsx`, `PersistedBoard.tsx` |
| 9 | Persist AI conversation history to SQLite | 3–4 h | `store.py`, `main.py`, `PersistedBoard.tsx` |
| 10 | Add SSE streaming for AI responses | 4–6 h | `main.py`, `ai.py`, `BoardAssistantSidebar.tsx` |
| 11 | Add context-window budget check in AI prompt builder | 1 h | `ai.py` |
| 12 | Increase test coverage to 80%+ (unit) | 4–6 h | All test files |
| 13 | Add property-based tests for board mutation functions | 2 h | `kanban.test.ts` |

---

## Summary

Kanban Studio is a well-structured MVP. The architectural choices — JSON-backed board, structured AI output, optimistic UI updates, schema versioning — are sound and appropriate for the problem. Code quality is consistent and the separation of concerns is clean throughout.

**The three issues in Priority 1 are blockers for any deployment beyond a single trusted user.** The unsigned session cookie in particular is a trivial attack vector that grants full account takeover with no tooling required. Fix these before exposing the service to a network.

Everything else is ordinary hardening work. The codebase is in good shape to build on.
