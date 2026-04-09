# Frontend Guide

This directory contains the Next.js frontend for the Kanban app. It now integrates with the FastAPI backend for both the demo login flow and persisted board data.

## Stack

- Next.js App Router
- React 19
- TypeScript
- Tailwind CSS v4 via `globals.css`
- `@dnd-kit` for drag-and-drop
- Vitest + Testing Library for unit tests
- Playwright for browser tests
- Static export via `next build` with `output: "export"`

## Current Entry Points

- `src/app/page.tsx`: renders `AuthApp` as the full home page entry.
- `src/components/AuthApp.tsx`: client-side auth gate that checks session state, renders the login screen, and shows the board only after successful sign-in.
- `src/components/PersistedBoard.tsx`: loads the signed-in user's board from the backend and routes board mutations through API calls.
- `src/app/layout.tsx`: sets metadata and loads the display/body fonts.
- `src/app/globals.css`: defines the shared color tokens and global typography.

## Main UI Structure

- `src/components/KanbanBoard.tsx`: top-level client component for the board. Holds all board state in React state, wires up drag-and-drop, and renders the header plus the five columns.
- `src/components/AuthApp.tsx`: handles the demo username/password flow against the FastAPI backend and triggers logout.
- `src/components/PersistedBoard.tsx`: owns board loading, saving state, retry handling, optimistic UI updates for current board actions, and AI conversation state.
- `src/components/KanbanColumn.tsx`: renders one column, its editable title, its cards, and the add-card form. It is both a droppable area and a sortable list container.
- `src/components/KanbanCard.tsx`: renders one draggable card and its remove action.
- `src/components/KanbanCardPreview.tsx`: renders the drag overlay preview for the active card.
- `src/components/NewCardForm.tsx`: local open/close form for adding a card to a specific column.
- `src/components/BoardAssistantSidebar.tsx`: renders the AI chat sidebar, quick prompts, pending state, and backend error feedback.

## Data Model and State Flow

- `src/lib/kanban.ts` defines the core types:
- `Card`: `id`, `title`, `details`
- `Column`: `id`, `title`, `cardIds`
- `BoardData`: ordered `columns` array plus `cards` lookup table
- `initialData` seeds the demo board with five columns and eight cards.
- `PersistedBoard` loads the board from `/api/board` after login.
- `KanbanBoard` is now the display and interaction layer for an externally supplied board state.
- `AuthApp` fetches `/api/session` on load and decides whether to render the login screen, a loading state, or the board.
- Column rename, card creation, card deletion, and card movement are sent to backend API routes and then reconciled with the returned board document.
- AI prompts are sent to `/api/ai/board-assistant`, and the returned board replaces the current client copy when the backend says the board changed.
- Login and logout use backend API calls and an HTTP-only cookie managed by FastAPI.

## Drag-and-Drop Behavior

- `KanbanBoard` sets up a `DndContext` with a `PointerSensor`.
- `KanbanColumn` uses `useDroppable` with the column id so cards can be dropped on a whole column.
- `KanbanCard` uses `useSortable` with the card id so cards can be reordered within a column or moved across columns.
- `moveCard` in `src/lib/kanban.ts` handles:
- reordering within the same column
- moving to another column before a target card
- dropping onto a column container to append to the end

## Styling Notes

- The visual system is defined in CSS variables in `src/app/globals.css`.
- The current palette matches the repository root design guidance:
- accent yellow `#ecad0a`
- primary blue `#209dd7`
- secondary purple `#753991`
- dark navy `#032147`
- gray text `#888888`
- Most styling is inline Tailwind utility classes directly in the components.
- The page is intentionally a polished single-screen demo rather than a production app shell.
- The production packaging path is a static export consumed by the FastAPI backend in Part 3.

## Tests

- `src/components/KanbanBoard.test.tsx` covers:
- rendering five columns
- renaming a column
- adding and removing a card
- `src/components/AuthApp.test.tsx` covers:
- signed-out state
- successful sign-in and logout flow
- invalid credentials
- `src/components/PersistedBoard.test.tsx` covers:
- board loading from the backend
- persisted mutation flow for rename and create
- AI prompt flow with a backend-returned board update
- `src/components/BoardAssistantSidebar.test.tsx` covers:
- rendering chat history, error states, and pending assistant UI
- submit and quick-prompt interactions
- `src/lib/kanban.test.ts` covers the `moveCard` helper for:
- reorder within a column
- move between columns
- append to the end of a column
- `tests/kanban.spec.ts` covers browser-level smoke tests for:
- loading the board
- requiring login before the board appears
- successful sign-in
- invalid credentials
- logout
- adding a card and keeping it through a page reload
- moving a card between columns
- renaming a column through the AI sidebar when OpenRouter config is available

## Current Limitations

- No offline/local-only board mode
- No conflict-resolution layer if a user mutates the board while an AI board update is still in flight
- No edit flow for card content after creation
- The board shape and demo content are hardcoded

## Guidance for Future Changes

- Keep the existing `BoardData` shape stable unless there is a deliberate migration plan, because both the frontend and later backend/API work depend on it.
- Treat `src/lib/kanban.ts` as the current source of truth for board structure and movement logic.
- When backend integration begins, move mutation logic behind API calls incrementally rather than mixing local and remote truth in ad hoc ways.
- Preserve the current tests where possible as regression coverage for core board interactions.
