# MVP Review

## Scope Reviewed

- `docs/PLAN.md`
- backend API, store, AI integration, and tests
- frontend auth flow, board UI, AI sidebar, state management, and tests
- top-level docs and current visual system

## Verification Status

- Confirmed: `frontend` unit tests pass with `npm run test:unit`
- Confirmed: `frontend` production build passes with `npm run build`
- Not verified in this shell: backend tests, because this environment does not currently have `uv`, `pytest`, or `fastapi` installed

## Plan Review

### Missed Or Still Open From `PLAN.md`

1. Approval gates were not actually completed before implementation moved ahead.
   - `docs/PLAN.md:7-8` says no implementation should start before plan approval.
   - `docs/PLAN.md:16` still shows the Part 1 approval item unchecked.
   - `docs/PLAN.md:106` still shows the Part 5 database sign-off unchecked.

2. The plan and the shipped MVP have drifted.
   - `docs/PLAN.md:61` still describes the original frontend behavior as `five columns`.
   - The shipped app and README now describe a six-column board and a broader account model: `README.md:10-18`, `README.md:27`, `README.md:56`.

3. Part 4 scope changed from dummy-only auth to persisted local users.
   - `docs/PLAN.md:81` says only `user` / `password`.
   - The shipped app supports registration and login for any saved local user: `README.md:10-11`, `README.md:56`.
   - This is not necessarily bad, but it means the plan should be updated to match what was built.

## Findings

### High

1. Authentication is effectively just an unsigned username cookie, so any user can impersonate another local user by setting `kanban_studio_session` manually.
   - Cookie creation stores the plain username directly: `backend/app/main.py:198-206`, `backend/app/main.py:220-228`
   - Request auth trusts that cookie if the username exists: `backend/app/main.py:102-129`
   - Impact: account isolation is weak; registration makes this broader than the original dummy-login MVP.
   - Recommendation: replace the raw username cookie with a signed session token or server-side session id.

### Medium

2. The frontend allows overlapping optimistic mutations against stale board state, which can cause lost updates or rollback glitches.
   - `PersistedBoard` snapshots `board` from the render closure and reuses it per action: `frontend/src/components/PersistedBoard.tsx:76-98`
   - Handlers keep using that captured board for add, delete, move, and rename: `frontend/src/components/PersistedBoard.tsx:196-217`
   - The board UI shows a saving banner, but interactions are not broadly disabled while syncing: `frontend/src/components/KanbanBoard.tsx:141-145`, `frontend/src/components/KanbanBoard.tsx:180-189`
   - Recommendation: serialize board mutations, or move to reducer/queue-based reconciliation so rapid actions cannot overwrite each other.

3. Card editing exists on the backend but is missing from the manual UI.
   - Backend endpoint is implemented: `backend/app/main.py:280-296`
   - Store mutation is implemented: `backend/app/store.py:226-247`
   - The card UI only exposes delete, not edit: `frontend/src/components/KanbanCard.tsx:42-49`
   - Recommendation: add inline or modal editing for title/details, or explicitly mark editing as AI-only if that is the intended product decision.

4. Password storage is weak for the expanded local-user model.
   - Passwords are hashed with unsalted SHA-256: `backend/app/store.py:57-58`
   - For a pure demo account this is tolerable, but once registration exists it becomes an avoidable security weakness.
   - Recommendation: use `bcrypt`/`argon2` if persisted local accounts remain part of the MVP.

### Low

5. Drag and drop is pointer-only, so the board is not keyboard-accessible.
   - Only `PointerSensor` is configured: `frontend/src/components/KanbanBoard.tsx:53-57`
   - Recommendation: add `KeyboardSensor` and corresponding accessible drag instructions.

6. The draggable card surface and the delete action share the same sortable listeners, which can make removal feel fragile on touchpads or mobile.
   - Sortable listeners are applied to the whole card container: `frontend/src/components/KanbanCard.tsx:21-31`
   - Delete sits inside that same draggable surface: `frontend/src/components/KanbanCard.tsx:42-49`
   - Recommendation: introduce a dedicated drag handle and keep buttons outside the drag target.

## What Looks Good

- The MVP is meaningfully beyond scaffold stage: auth, persistence, AI integration, and tests are all present.
- Frontend unit coverage is decent for the main flows and passed locally.
- The backend store layer has clear validation and a simple migration path via `schema_version`.
- The UI already has a coherent structure and avoids default-template styling.

## UI Review

### Current Strengths

- The board has a clear visual hierarchy.
- The login and board shells feel consistent.
- The AI sidebar is understandable and fits the product story.

### Current Design Weaknesses

1. The palette is pleasant but generic, and the blue/purple/yellow mix does not create a strong product identity.
   - Theme tokens: `frontend/src/app/globals.css:3-16`

2. Too many surfaces share the same white card treatment, so the page can feel visually flat.
   - Board shell, columns, login card, and AI sidebar all lean on similar white-glass blocks.

3. Column cards do not communicate status strongly enough.
   - Most columns differ only by title; there is not enough stage-specific color, iconography, or mood.

4. The header chips and metadata compete with the actual work area.
   - The board overview is clean, but it could feel more editorial and less dashboard-generic.

5. The AI sidebar reads as an add-on panel rather than a fully integrated collaborator.
   - It would benefit from stronger visual relationship to the board and clearer state emphasis.

## UI Improvement Recommendations

### Theme Direction

Use a more opinionated studio/workbench look:

- Base: warm off-white or soft stone background instead of cool light gray
- Primary: deep ink or forest for structure
- Accent: one confident highlight color, such as amber or coral
- Secondary accent: use sparingly for AI states only

This would make the board feel more premium and less like a default SaaS dashboard.

### Board Presentation

- Give each column a distinct status accent bar or tinted header
- Add subtle card depth differences by state instead of using nearly identical white blocks
- Make the active drag state more dramatic with lift, scale, and column glow
- Increase whitespace between header chrome and the board so the columns own the screen

### Typography

- Keep the condensed display face for headings, but tighten the typographic system
- Reduce all-caps utility text in a few places; there is a lot of uppercase metadata competing for attention
- Increase card title contrast and slightly reduce secondary text gray so details are easier to scan

### AI Sidebar

- Give the AI panel a more distinctive visual identity than just another white card
- Differentiate assistant and user bubbles more strongly
- Add clearer “changed the board” summaries, such as a small diff-style note or highlighted affected column
- Consider a sticky compact composer with a more editorial chat transcript above it

### Login Screen

- The current screen is solid, but it could feel more product-specific with a stronger hero composition
- Add a lightweight board preview or mini workflow illustration so the page sells the experience before sign-in
- Use more deliberate contrast between sign-in and create-account states

## Recommended Next Steps

1. Update `PLAN.md` so it reflects the actual shipped scope and records the missed approval gates honestly.
2. Fix auth before polishing visuals if multi-user local accounts are staying in scope.
3. Decide whether manual card editing belongs in the MVP; if yes, add it before UI polish.
4. Improve board mutation safety so rapid interactions cannot desync state.
5. After the functional gaps are closed, do a focused visual pass on theme, column identity, and AI panel integration.
