# Project Plan

This document is the execution plan for the Project Management MVP described in the repository root `AGENTS.md`.

## Approval Gate

Part 1 is the planning phase. No implementation work beyond planning documents should start until the user reviews and approves this plan.

## Part 1: Planning and Project Readiness

Goal: turn the high-level outline into an execution-ready plan and document the existing frontend demo accurately.

Checklist:
- [x] Review the repository structure and current frontend demo.
- [x] Create `frontend/AGENTS.md` describing the current frontend code.
- [ ] Review this plan with the user and get explicit approval before implementation starts.

Tests:
- Manual review that each later phase has concrete scope, test expectations, and success criteria.
- Manual review that `frontend/AGENTS.md` matches the code currently in `frontend/`.

Success criteria:
- The plan is detailed enough that each part can be implemented without re-deciding scope from scratch.
- The current frontend behavior and architecture are documented accurately.
- The user approves the plan before Part 2 begins.

## Part 2: Scaffolding

Goal: create the first runnable full-stack container shape with FastAPI, Docker, and local start/stop scripts.

Checklist:
- [x] Create the backend project structure in `backend/`.
- [x] Add a minimal FastAPI app with:
- [x] `GET /` returning example static HTML.
- [x] `GET /api/health` returning a simple JSON payload.
- [x] Add Python project metadata and dependency management using `uv`.
- [x] Add Dockerfile and any supporting container config needed to run the app locally.
- [x] Add start/stop scripts for macOS, Linux, and Windows in `scripts/`.
- [x] Document the scaffold run flow briefly in the relevant README or docs.

Tests:
- Backend unit or smoke test for `/api/health`.
- Local script smoke test proving start and stop scripts work on their target platform format.
- Container smoke test proving `docker build` and local run succeed.
- Manual `curl` verification of `/` and `/api/health`.

Success criteria:
- A containerized FastAPI app runs locally.
- `/` returns example HTML from the backend.
- `/api/health` returns a successful JSON response.
- Scripts give a reliable local start/stop path for the MVP.

## Part 3: Add in Frontend

Goal: serve the existing Next.js demo through the backend so `/` shows the Kanban board instead of placeholder HTML.

Checklist:
- [x] Decide the simplest static build output approach for Next.js and document it in code comments or docs where needed.
- [x] Update the frontend build so production assets can be served by FastAPI.
- [x] Update backend serving so `/` and static assets resolve correctly.
- [x] Keep the current demo behavior intact: five columns, rename, add card, remove card, drag and drop.
- [x] Add or update tests that prove the packaged app serves the frontend correctly.

Tests:
- `npm run build` for the frontend.
- Frontend unit tests for board behavior.
- Frontend Playwright smoke test against the served app.
- Backend integration test that static assets and index HTML are served correctly.

Success criteria:
- The backend serves the built frontend at `/`.
- Existing frontend interactions still work after integration.
- Local and containerized runs both show the Kanban UI.

## Part 4: Add a Fake User Sign In Experience

Goal: require a dummy login before the user can access the board.

Checklist:
- [x] Add a login screen in the frontend.
- [x] Accept only the MVP credentials: `user` / `password`.
- [x] Store authenticated state using the simplest backend-supported approach that fits later phases.
- [x] Add a logout action.
- [x] Prevent unauthenticated access to the board route.
- [x] Keep the UX intentionally minimal and clear.

Tests:
- Frontend unit tests for login form behavior and validation.
- Backend tests for auth/session behavior if auth state is server-managed.
- Playwright tests for login success, login failure, protected route behavior, and logout.

Success criteria:
- Unauthenticated users cannot reach the board.
- Valid dummy credentials allow access.
- Logout returns the app to the signed-out state.

## Part 5: Database Modeling

Goal: define and document the persistence model for boards, columns, cards, and users, while saving Kanban data as JSON.

Checklist:
- [x] Propose the SQLite schema for users and board ownership.
- [x] Define how board JSON is stored and versioned.
- [x] Document tradeoffs and why JSON is the chosen MVP representation.
- [x] Add the schema plan to `docs/`.
- [ ] Get user sign-off before backend persistence implementation begins.

Tests:
- Review the proposed schema against the product requirements.
- Add schema serialization/deserialization tests once the shape is implemented in code.

Success criteria:
- The schema supports one board per user now and multiple users later.
- The JSON representation is documented clearly enough for backend implementation.
- The user approves the documented database approach before Part 6 begins.

## Part 6: Backend

Goal: implement backend APIs that load and mutate a user's Kanban board and create the database automatically if missing.

Checklist:
- [x] Add database initialization on startup or first access.
- [x] Implement backend models and persistence helpers.
- [x] Add API routes to:
- [x] load the signed-in user's board.
- [x] rename columns.
- [x] create cards.
- [x] edit cards.
- [x] move cards.
- [x] delete cards if that remains part of the MVP.
- [x] Return clear API errors for invalid input.

Tests:
- Backend unit tests for persistence helpers.
- Backend API tests for load, create, update, move, and delete flows.
- Test that the SQLite database is created automatically when absent.

Success criteria:
- The backend can fully read and mutate the board for the current user.
- Database creation is automatic and reliable.
- API behavior is covered by backend tests.

## Part 7: Frontend + Backend

Goal: replace local-only frontend state with real backend-backed persistence.

Checklist:
- [x] Introduce a frontend API client layer.
- [x] Load the board from the backend on app start after login.
- [x] Replace local mutations with backend writes.
- [x] Refresh or reconcile frontend state after each successful mutation.
- [x] Add loading and error states that keep the UI understandable.
- [x] Remove assumptions that only hold for local in-memory demo state.

Tests:
- Frontend unit tests around data loading and mutation flows.
- Backend integration tests covering the end-to-end request cycle.
- Playwright tests proving persistence across page refreshes and app restarts where appropriate.

Success criteria:
- Board changes persist through refresh and reload.
- The frontend remains responsive and understandable during fetch and save states.
- Local demo-only behavior no longer masks backend integration problems.

## Part 8: AI Connectivity

Goal: prove the backend can make a real OpenRouter call.

Checklist:
- [x] Add OpenRouter configuration loading from the project root `.env`.
- [x] Implement a minimal backend AI client.
- [x] Add a connectivity path that sends a simple prompt such as `2+2`.
- [x] Handle missing API key and upstream failures cleanly.
- [x] Keep this phase focused on connectivity, not Kanban mutation yet.

Tests:
- Backend integration test for request construction.
- Optional mocked test for successful and failed OpenRouter responses.
- Manual connectivity test with a real API key returning the expected answer to `2+2`.

Success criteria:
- The backend can successfully call OpenRouter with the configured model.
- Failures are surfaced clearly and do not crash the app.
- Connectivity is proven before structured Kanban updates are attempted.

## Part 9: AI Kanban Operations via Structured Outputs

Goal: send the board JSON, conversation history, and user request to the model, and accept structured responses that can optionally update the board.

Checklist:
- [x] Define the structured response schema returned by the model.
- [x] Include board JSON and relevant conversation history in the backend prompt.
- [x] Parse and validate the structured output.
- [x] Separate user-facing assistant text from board mutation instructions.
- [x] Apply valid board updates safely on the backend.
- [x] Reject invalid model output without corrupting stored data.

Tests:
- Backend tests for schema validation and malformed output handling.
- Backend tests for safe application of model-requested board changes.
- Mocked AI tests covering no-op replies, valid edits, and invalid edits.

Success criteria:
- The backend can process structured AI responses reliably.
- Invalid model output fails safely.
- Valid model output can update the stored board and return assistant text to the client.

## Part 10: AI Sidebar in the UI

Goal: add a polished sidebar chat experience that can both talk to the user and update the board through backend-mediated AI actions.

Checklist:
- [x] Add a sidebar chat UI to the frontend.
- [x] Show conversation history and pending assistant states.
- [x] Send user prompts to the backend AI endpoint.
- [x] Refresh the board automatically after AI-applied updates.
- [x] Make the AI update flow understandable to the user.
- [x] Keep the board usable while chat interactions are happening.

Tests:
- Frontend unit tests for chat UI states.
- Backend integration tests for combined chat-plus-update responses.
- Playwright tests for asking the AI to create, edit, or move cards and seeing the board refresh.

Success criteria:
- Users can chat with the AI from the sidebar.
- AI-driven board changes appear automatically in the UI.
- The experience remains clear, stable, and test-covered.
