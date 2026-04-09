# Kanban Studio

## Part 4 integration

This repository now packages the Next.js Kanban frontend together with the FastAPI backend. The container serves:

- `GET /`: the exported Kanban frontend
- `GET /api/health`: JSON health check
- `GET /api/session`: current login state
- `POST /api/login`: sign in with any saved local user
- `POST /api/register`: create a new local user and seed a personal board
- `POST /api/logout`: clear the demo session
- `GET /api/board`: load the signed-in user's board
- `PATCH /api/board/columns/{column_id}`: rename a column
- `POST /api/board/cards`: create a card
- `PATCH /api/board/cards/{card_id}`: edit a card
- `POST /api/board/cards/{card_id}/move`: move a card
- `DELETE /api/board/cards/{card_id}`: delete a card
- `POST /api/ai/connectivity`: authenticated OpenRouter connectivity probe
- `POST /api/ai/board-assistant`: authenticated structured AI endpoint that can optionally replace the board

If the frontend export does not exist yet in local development, the backend falls back to the small scaffold page from Part 2.

After sign-in, the frontend now loads the board from the backend and persists board changes through the API. Card creation, deletion, drag-and-drop moves, and column rename changes survive page refreshes.
The frontend also includes an AI sidebar that sends prompts to the structured backend AI route and refreshes the board automatically when the AI applies a change.

Each account gets its own SQLite-backed board, and the seeded board now includes six columns with starter cards.

## Local run

From the project root:

```bash
./scripts/start-mac.sh
```

or

```bash
./scripts/start-linux.sh
```

On Windows, run:

```bat
scripts\start-windows.bat
```

Stop the container with the matching `stop-*` script.

## Deployment

The app is already packaged for a single-container deployment:

- the Docker image builds the exported Next.js frontend
- FastAPI serves the frontend and the `/api/*` routes from one service
- SQLite can be kept on a mounted persistent disk

Recommended runtime settings:

- `PORT`
  - optional on platforms that set it automatically
- `KANBAN_DB_PATH`
  - set this to a persistent path such as `/var/data/kanban.db`
- `OPENROUTER_API_KEY`
  - required if you want the AI assistant enabled
- `OPENROUTER_MODEL`
  - optional model override
- `OPENROUTER_APP_NAME`
  - optional app name sent to OpenRouter
- `OPENROUTER_SITE_URL`
  - set this to your deployed public URL
- `SESSION_COOKIE_SECURE=true`
  - recommended for HTTPS deployments

Suggested deployment checklist:

1. Push this repository to GitHub.
2. In Render, create a Blueprint or new Web Service from the repo.
3. If you use the included [`render.yaml`](/Users/clyde.dumpa/Documents/Projects/Kanban/pm-main/render.yaml), Render will create the web service, attach a persistent disk, and preload the core environment variables.
4. Fill in the secret values for `OPENROUTER_API_KEY` and `OPENROUTER_SITE_URL`.
5. Deploy, then open `/api/health` on the public URL to confirm the service is live.
6. Register a test user and verify board changes survive a refresh and a redeploy.

## Accounts

- Starter account:
  - Username: `user`
  - Password: `password`
- You can also create a new local user from the sign-in screen.

## Frontend build

From [`frontend/`](/Users/clyde.dumpa/Documents/Projects/Kanban/pm-main/frontend):

```bash
npm run build
```

## Backend tests

From [`backend/`](/Users/clyde.dumpa/Documents/Projects/Kanban/pm-main/backend):

```bash
uv run pytest
```

The SQLite database is created automatically at `backend/data/kanban.db` when the backend first needs it.

## OpenRouter connectivity

Part 8 adds a backend-only OpenRouter probe. The backend reads configuration from the project root `.env` file or from runtime environment variables.

Example `.env`:

```dotenv
OPENROUTER_API_KEY=your-openrouter-api-key
OPENROUTER_MODEL=openai/gpt-4o-mini
OPENROUTER_APP_NAME=Kanban Studio
OPENROUTER_SITE_URL=http://127.0.0.1:8000
```

After signing in, you can test connectivity with:

```bash
curl -X POST http://127.0.0.1:8000/api/ai/connectivity \
  -H "Content-Type: application/json" \
  -b "kanban_studio_session=user" \
  -d '{"prompt":"What is 2+2? Reply with only the answer."}'
```

The Docker start scripts now pass the root `.env` file into the container automatically when it exists, so the API key does not need to be baked into the image.

## Structured AI board operations

Part 9 adds a backend-only structured AI endpoint for Kanban actions:

- it receives the latest user message plus recent `user`/`assistant` history
- it sends the current board JSON to OpenRouter with a strict JSON schema
- it returns user-facing assistant text separately from any board update
- it only persists a board replacement when the returned board passes backend validation

The endpoint is:

```text
POST /api/ai/board-assistant
```

Request shape:

```json
{
  "message": "Rename Backlog to Ideas and tell me what changed.",
  "history": [
    { "role": "user", "content": "Help me tidy the board." },
    { "role": "assistant", "content": "Sure, what would you like changed?" }
  ]
}
```

Response shape:

```json
{
  "assistantMessage": "I renamed Backlog to Ideas.",
  "board": { "...": "full board document" },
  "boardUpdated": true,
  "model": "openai/gpt-4o-mini"
}
```

## AI sidebar

Part 10 adds a sidebar chat UI in the frontend. It:

- shows conversation history and pending assistant states
- sends prompts to `POST /api/ai/board-assistant`
- updates the visible board immediately from the backend response
- keeps the board available while the assistant is working

For live AI browser tests, `scripts/run-e2e-server.sh` now passes the repo root `.env` into the Docker test container when it exists.
