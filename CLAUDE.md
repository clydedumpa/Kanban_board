# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Kanban Studio — a self-hosted project management app with an AI board assistant. The stack is a **Next.js static frontend** (React 19, TypeScript, Tailwind 4) served by a **FastAPI backend** (Python 3.11+, SQLite, OpenRouter AI). Everything runs in a single Docker container on port 8000.

## Commands

### Frontend (`frontend/`)
```bash
npm run dev          # Dev server
npm run build        # Static export to out/
npm run lint         # ESLint
npm run test:unit    # Vitest
npm run test:e2e     # Playwright
npm run test:all     # Unit + E2E
```

### Backend (`backend/`)
```bash
uv run pytest        # Full test suite
```

### Docker
```bash
./scripts/start-mac.sh   # Build image and run container at http://127.0.0.1:8000
./scripts/stop-mac.sh    # Stop container
# Linux and Windows variants also exist
```

Copy `.env.example` to `.env` and set `OPENROUTER_API_KEY` before starting.

## Architecture

### Request Flow
Browser → FastAPI on port 8000 → static frontend files at `/`, API routes at `/api/*` → SQLite for board/user data, OpenRouter for AI.

### Auth
Cookie-based: `kanban_studio_session` stores a plain username (known security gap — no signing/JWT). A demo account `user`/`password` is always seeded. Password hashing uses unsalted SHA-256 (noted as weak in `REVIEW.md`).

### Board Data Model
The board is stored as a single JSON blob in SQLite (`boards.board_json`). The schema is:
```typescript
{
  columns: [{ id: string, title: string, cardIds: string[] }],
  cards:   { [id: string]: { id: string, title: string, details: string } }
}
```
Every mutation (move, rename, add, delete) rewrites the full JSON — there are no partial patches at the DB level.

### Backend Layers (`backend/app/`)
| File | Responsibility |
|------|---------------|
| `main.py` | FastAPI route handlers, request validation, session logic |
| `store.py` | `KanbanStore` — all SQLite reads/writes, board mutation methods |
| `ai.py` | `OpenRouterClient` — connectivity probe + structured board assistant calls |
| `config.py` | Loads env vars from `.env` or process environment |
| `board_seed.py` | 6-column, 9-card initial board created on user registration |

### Frontend Layers (`frontend/src/`)
| Path | Responsibility |
|------|---------------|
| `app/page.tsx` | Root: `AuthApp` component, session check |
| `components/` | `PersistedBoard` (state + sync), `KanbanBoard` (dnd-kit drag-drop), `BoardAssistantSidebar` (AI chat) |
| `lib/api.ts` | Typed fetch wrappers for all `/api/*` endpoints |
| `lib/kanban.ts` | Pure board state mutation functions (add, move, rename, delete) |

### AI Flow
1. Frontend sends `{ message, history, board }` to `POST /api/ai/board-assistant`
2. Backend calls OpenRouter with a JSON schema requiring a structured response
3. Response includes `{ assistantMessage, board, boardUpdated, model }`
4. If `boardUpdated`, frontend immediately syncs the new board state to `/api/board`

## Key API Routes
```
GET  /api/session
POST /api/login, /api/register, /api/logout
GET  /api/board
POST /api/board/cards
PATCH/DELETE /api/board/cards/{id}
POST /api/board/cards/{id}/move
PATCH /api/board/columns/{id}
POST /api/ai/connectivity
POST /api/ai/board-assistant
```

## Known Issues (from `REVIEW.md`)
- Session cookie is unsigned — any username can be forged
- Concurrent board mutations from the frontend can race on stale state
- Card editing (PATCH `/api/board/cards/{id}`) exists in the backend but is not exposed in the UI
