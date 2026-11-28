# Vultur Shift — Frontend

React + TypeScript (strict) + Vite frontend for Vultur Shift. Owned by the frontend agent;
see the root `AGENTS.md` / `CLAUDE.md` for cross-agent ownership boundaries (this agent does
not modify `backend/`, `sandbox-app/`, or shared docs).

## Status: Frontend Foundation + Connection Studio (milestone 1)

Implements the application shell and the four Connection Studio features (F01–F04) against
the backend routes that actually exist today. Every other product module (State Space
Explorer, Transition Intelligence, Experiment Runner, Fault Intelligence, Safe Path
Discovery, Distributed Consistency, Safety and Recovery, Visualization and Analytics,
Developer Ecosystem) has a navigation entry and an explicit "not implemented yet" placeholder
page — building these pages does **not** imply the corresponding F05–F40 features are
accepted; see `docs/FEATURE_STATUS.md` for actual acceptance.

### Run locally

```bash
cd frontend
npm install        # already run once during this milestone
npm run dev         # Vite dev server on :5173, proxies /api and /health to the backend
```

The dev proxy target defaults to `http://127.0.0.1:8002` (the backend's documented port) and
can be overridden with `VULTUR_BACKEND_ORIGIN` without editing source:

```bash
VULTUR_BACKEND_ORIGIN=http://127.0.0.1:8002 npm run dev
```

No backend origin, credential or API key is ever hardcoded or placed in a `VITE_` env var.

### Checks

```bash
npm run typecheck   # tsc -b, strict mode
npm run lint         # eslint, flat config
npm run test         # vitest run — 12 tests passing
npm run build        # tsc -b && vite build — verified working
```

## What's implemented

- **App shell**: responsive sidebar (10 modules from `docs/FEATURES.md`), top bar with a
  one-time backend liveness check, React Router v7 routing.
- **Design tokens**: `src/styles/tokens.css` mirrors the palette/type scale in
  `docs/DESIGN_SYSTEM.md` and `docs/BRAND_IDENTITY.md` exactly (primary `#123E4A`, secondary
  `#24788A`, semantic passed/failed/warning/untested colors, Sora typography via
  `@fontsource/sora`, locally bundled — no CDN font loading, no purple branding, no emojis).
- **UI kit** (`src/components/ui/`): Button, Input, Badge, Card, Table (generic, typed
  columns), Pagination, Spinner, EmptyState/ErrorState, Dialog (built on native `<dialog>` for
  a correct focus trap and Escape handling).
- **Typed API client** (`src/api/`): one `request()` function with centralized error
  handling (`ApiError` carries the backend's fixed `detail` code; `NetworkError` covers an
  unreachable backend), per-resource modules, and a `useAsync` hook providing a
  loading/success/error discriminated union to every page.
- **Pages**, each wired to real, inspected backend response schemas (no invented fields):
  - **Overview** — static accepted-feature count (from `docs/FEATURE_STATUS.md`, not
    computed), live backend/connection status, links to available modules.
  - **F01 Instance Connector** — `GET /health`, `GET /api/connection`.
  - **F02 Environment Explorer** — `GET /api/projects` → `GET /api/environments` →
    `GET /api/features`, each paginated per the backend's actual one-page-at-a-time contract.
  - **F03 Target Registration** — `GET /api/targets`, `POST /api/targets` via a dialog form
    restricted to the backend's allowed origins (`127.0.0.1:8003` / `localhost:8003`).
  - **F04 Compatibility Check** — `GET /api/compatibility`, rendering the actual
    `CapabilityResult` vocabulary (verified/unsupported/untested/failed) with reasons, and the
    explicit `version: untested` result — never a fabricated version string.
- **9 unavailable modules**: visible, labeled "Soon" in the sidebar, route to an explicit
  placeholder page.

## Verified manually (this session)

With the backend already running on `:8002` (no `FLAGSMITH_MANAGEMENT_KEY` configured in this
environment) and the frontend dev server on `:5173`:

- Overview, Connection Studio tabs, and all four Connection Studio pages render against the
  live backend.
- `missing_credentials` connection/compatibility failures render through the real
  `ErrorState`/badge paths (expected, since no management key is configured here) — this
  incidentally confirms the error-handling path end-to-end, not just the happy path.
- Registered a real target (`POST /api/targets`) through the dialog form and saw it appear in
  the table with its backend-issued UUID.
- Ran a live Compatibility Check (`project_id=1, environment_id=1`) and saw the actual
  8-capability table with real status/reason codes.
- Placeholder pages for unavailable modules render and are visually distinct.

**Not verified this session**: responsive layout at narrow viewport widths. The CSS media
queries (`src/app/Layout.module.css`, `src/app/Sidebar.module.css`, breakpoint 860px) are
written and reviewed, but the available browser automation tool could not resize the actual
viewport in this environment, so the mobile layout should be spot-checked by hand (e.g.
browser DevTools responsive mode) before this milestone is considered fully verified.

## Independent QA

The `qa` subagent reviewed this milestone (read-only: types/api.ts vs. backend Pydantic
models, api client error handling, useAsync race/race-free behavior, page-level endpoint
correctness, honesty of placeholders, accessibility). No blocking defects found; the schema
match between `src/types/api.ts` and the backend's actual response models was independently
verified field-by-field. One low-severity finding was applied: `CapabilityResult.reason` is
now a closed `ReasonCode` union mirroring `backend/app/compatibility_models.py` instead of a
loose `string`. The other low-severity note (Topbar/Overview/InstanceConnector each issuing
their own one-time `/health` check) was left as-is — harmless duplication, not a correctness
issue. QA also flagged missing component tests for the three more stateful pages
(EnvironmentExplorer, TargetRegistration, CompatibilityCheck) as a gap to close in a future
pass, not a blocker for this milestone.

## Backend contracts this frontend needs next (not yet implemented by Codex)

These are *requests*, not implementations — per the ownership rules, API contracts for
backend work are documented here, not built by this agent:

- F10 Sequence Runner needs a route to apply an ordered transition sequence and return
  per-step observations (no such route exists yet; `POST /api/experiments` is listed as
  "proposed" in `docs/API_SPECIFICATION.md`, not implemented).
- F13/F14 scenario/assertion libraries exist as internal Python libraries with no HTTP route
  (`POST /api/scenarios/validate` is proposed, not implemented) — the Experiment Runner module
  cannot be built against real data until a route exists.
- F33 Interactive Graph will need either a graph-shaped response (nodes/edges with
  possible/untested/passed/failed per `docs/API_SPECIFICATION.md`'s F06 note) or enough raw
  data to build one client-side; no such route exists yet.
- F36 Experiment History needs a list/detail route backed by the existing SQLite recovery
  store; none exists yet.

## Recommended next milestone

State Space Explorer (F05 State Generator, F06 State Graph) once a backend route exposes
`BooleanStateSpace`/`build_state_graph` output — these are currently pure Python libraries
with no HTTP endpoint (see `docs/API_SPECIFICATION.md`). Until that route exists, the
frontend has no real data to render for this module beyond its current placeholder.
