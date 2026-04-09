# Backend Guide

This directory contains the FastAPI backend for the Kanban Studio MVP.

## Current Scope

- Serves the exported frontend at `/` when `frontend/out` exists
- Exposes a JSON health endpoint at `/api/health`
- Exposes demo auth endpoints at `/api/session`, `/api/login`, and `/api/logout`
- Exposes SQLite-backed board endpoints for read, rename, create, edit, move, and delete
- Exposes an authenticated OpenRouter connectivity probe endpoint
- Exposes an authenticated structured AI board-assistant endpoint
- Uses `uv` for Python dependency management
- Falls back to the scaffold page when the frontend export is missing
- Initializes and seeds the SQLite database automatically when first needed
- Includes pytest coverage for store logic, auth, board APIs, AI connectivity, and static serving

## Structure

- `pyproject.toml`: backend dependencies and pytest configuration
- `app/main.py`: FastAPI app entry point, auth endpoints, board API routes, AI connectivity route, and static serving configuration
- `app/config.py`: project-root `.env` parsing and OpenRouter settings loading
- `app/ai.py`: OpenRouter client used for both the Part 8 connectivity check and the Part 9 structured board assistant flow
- `app/store.py`: SQLite initialization, seed logic, validation, and board mutation helpers
- `app/board_seed.py`: initial board data used when seeding a new database
- `app/static/index.html`: fallback scaffold page when the frontend export is missing
- `tests/test_app.py`: route and API behavior tests
- `tests/test_store.py`: persistence helper tests
- `tests/test_ai.py`: OpenRouter config and request construction tests

## Run

From this directory:

```bash
uv run uvicorn app.main:app --reload
```

## Notes

- The backend now serves the built frontend, owns the demo login cookie flow, stores board state in SQLite JSON consumed by the frontend, can perform a simple OpenRouter probe, and can apply validated AI-proposed board replacements.
- The default database path is `backend/data/kanban.db`.
- OpenRouter settings are loaded from the repository root `.env` file or runtime environment variables.
