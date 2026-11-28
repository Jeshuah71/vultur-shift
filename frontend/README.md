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
npm run test         # vitest run — 73 tests passing (15 files)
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

## Status: State Space Explorer preview (milestone 2)

F05–F09 (State Generator, State Graph, Pairwise Generator, Constraint Engine, Transition
Generator) have **no HTTP route in the backend** — confirmed by reading
`backend/app/main.py`, which only defines `/health`, `/api/connection`, `/api/projects`,
`/api/environments`, `/api/features`, `/api/targets[/{id}]` and `/api/compatibility`. This
milestone therefore does **not** call a backend endpoint for any of F05–F09, and does not
mark any of them accepted — `docs/FEATURE_STATUS.md` is unchanged by this work.

Instead, `frontend/src/features/state-space/preview/*.ts` is a small set of pure TypeScript
functions that mirror the *documented shape and limits* of the real Python algorithms
(`state_generator.py`, `graph_models.py`/`state_graph.py`, `pairwise_coverage.py`/
`pairwise_generator.py`, `constraint_models.py`/`constraint_engine.py`,
`sequence_models.py`/`sequence_generator.py`) closely enough to drive a real, interactive UI —
state enumeration, one-flag-flip graph edges, greedy pairwise set-cover with independent
re-verification, forbid-conjunction constraints, and permutation-based candidate sequences.
These are explicitly **previews, not the backend's own code path**: every surface that renders
their output shows the `PreviewBanner` disclaimer
(`frontend/src/features/state-space/preview/PREVIEW_DISCLAIMER.ts`), and generated state ids
are prefixed `preview-state-`/`preview-sequence-` so they can never be mistaken for the
backend's real `state-v1-<sha256>`/`sequence-v1-<sha256>` fingerprints if ever compared by hand
or pasted into a log.

What's implemented:

- **Feature Selection** — reuses the real `GET /api/features` route (via F02's existing
  `src/api/discovery.ts`) to list actually discovered flags, with a manual-entry fallback
  (just an id + label) so the page stays usable with no Flagsmith credentials configured —
  verified in this session: discovery correctly surfaced `missing_credentials` through the
  existing `ErrorState` path, and manual entry remained fully usable alongside it.
- **State Graph** — `@xyflow/react`-rendered directed graph, nodes laid out by Hamming weight
  (a deterministic Hasse-diagram layout, not a force simulation), click-to-select nodes, a
  configuration/transitions detail panel, and a status legend covering
  possible/untested/passing/failing/unknown — only "possible" is ever actually produced today;
  the other four exist so the visual vocabulary is ready for a future real experiment runner
  (F10/F11) without this component needing to change.
- **Pairwise Coverage** — selected/feasible/exhaustive counts, coverage percentage (`null`
  when not applicable, never a fabricated 100%), reduction percentages, and the
  `not_proven` optimality label, exactly mirroring `PairwiseCoverage`'s real fields.
- **Constraints** — a forbid-rule builder (conjunction-only, matching `ForbiddenCombination`'s
  actual semantics) that recomputes feasible/rejected states and feeds the result into the
  graph and pairwise tabs, so declaring a rule visibly removes nodes from the graph.
- **Transition Sequences** — pick an initial/target state from the state table or graph, see
  every candidate permutation order (and how many were blocked by a missing edge), each
  labeled `candidate` — manually verified against this project's own central demo pair,
  `transaction_engine_v2`/`ledger_schema_v2`: both orderings render correctly as two distinct
  candidate sequences.
- Route is lazy-loaded (`React.lazy` + `Suspense` in `src/App.tsx`) since `@xyflow/react` is
  the only consumer of its ~180KB gzipped weight; this keeps every other route's bundle small.

### Verified manually (this session)

With the real backend on `:8002` (no Flagsmith management key configured) and the frontend
dev server on `:5173`: loaded the page, saw the `missing_credentials` error render correctly
from a real `GET /api/features` call, added two manual flags, confirmed the graph renders a
correct 4-node hypercube with node selection and a working detail panel, confirmed Pairwise
Coverage reports 100% coverage / 0% reduction for 2 unconstrained flags (matching the
documented case that 2 flags need all 4 configurations), added a forbid rule and watched the
excluded state disappear from the graph in real time, and confirmed Transition Sequences
produces exactly the two orderings central to this project's own Bank Sandbox demo.

**Not verified this session**: True multi-viewport responsive layout (same tooling limitation
as milestone 1); behavior above ~6 selected flags (64+ nodes) was not visually inspected,
though the preview engine's own tests cover up to 10 flags/1024 states numerically.

### Independent QA

The `qa` subagent reviewed this milestone's preview algorithms against the actual backend
Python source and `docs/ALGORITHMS.md`'s documented verified cases, checked for any rendering
path that could show preview data without the disclaimer, and checked for a quieter kind of
mislabeling than literal "passed"/"tested"/"verified" text: whether shared UI affordances
(color-coded badges) could imply tested status even when the literal text is accurate.

QA found one real combinatorics bug and confirmed it was reachable through the shipped UI, not
just a contrived test case: `verifyPreviewCoverage` originally accepted a pre-filtered
candidate array and inferred `exhaustiveStateCount` from its first element, which collapsed to
`2^0=1` whenever every state had been filtered out (e.g. two contradictory F08 constraints on
the same flag) — producing a nonsensical "100% reduction vs. full state space" in the Pairwise
Coverage panel. Fixed by changing the function's signature to match the backend's real one:
it now always iterates the full Boolean space internally via `generatePreviewStates`, with
`includedStateIds` as a filter rather than a pre-filter the caller applies — so
`exhaustiveStateCount` is correct regardless of how many states survive filtering. A regression
test (`pairwise.test.ts`, `'reports the correct exhaustiveStateCount even when zero states are
feasible'`) and an integration test exercising the exact Constraints→Pairwise path
(`constraints.test.ts`) were added.

QA also flagged that `ConfigurationStateTable`, `NodeDetailsPanel`, `ConstraintResultSummary`
and `TransitionSequencePanel` reused the shared `Badge` component's `passed`/`failed` tones
(documented elsewhere in this app as meaning real executed-test outcomes, e.g. F04
Compatibility Check) for concepts that are never test outcomes — a flag's own on/off value,
constraint feasibility, and sequence-generation status. The literal text was always accurate,
but the color convention risked a quick visual misread in a project whose own mandate is
"never fabricate test results." Fixed by switching those four components to `neutral`/
`warning`/`untested` tones, reserving `passed`/`failed` app-wide for genuine executed
evidence.

Two lower-severity findings were also fixed: `evaluatePreviewConstraints` now defensively
re-validates `MAX_CONSTRAINTS`/duplicate-rule-id/duplicate-flag-per-rule itself (previously
relied entirely on `ConstraintBuilder`'s UI-layer enforcement), and `buildPreviewGraph`'s edge-
budget check now only pre-estimates against the closed-form hypercube formula when there is no
`includedStateIds` filter — matching `backend/app/state_graph.py`'s actual conditional
short-circuit — and always verifies the real post-build edge count, so a constrained subset is
no longer rejected more conservatively than the real backend would.

## Proposed backend API contracts: F05–F09 (not implemented — frontend request only)

These mirror `frontend/src/types/stateSpace.ts` field-for-field, which itself mirrors the
actual Python dataclasses. No route below exists; the frontend's preview engine
(`frontend/src/features/state-space/preview/`) is a stand-in until one does, and nothing in
this frontend calls any of these paths.

- `POST /api/state-space/generate` — body `{ flag_ids: number[], max_cases?: number }` →
  `{ flag_ids: number[], state_count: number, states: ConfigurationState[] }`, wrapping
  `BooleanStateSpace` (`backend/app/state_generator.py`).
- `POST /api/state-space/graph` — body `{ flag_ids: number[], included_state_ids?: string[] }`
  → a `StateGraph`-shaped response (`backend/app/graph_models.py`/`state_graph.py`): nodes
  keyed by state id, adjacency as ordered transition lists, each transition's `status` always
  `"possible"`.
- `POST /api/state-space/pairwise` — body
  `{ flag_ids: number[], included_state_ids?: string[], max_selected_states?: number }` →
  a `PairwiseResult` (`backend/app/pairwise_generator.py`): selected states, coverage, fixed
  `algorithm`/`optimality` literals.
- `POST /api/state-space/constraints/evaluate` — body
  `{ flag_ids: number[], constraints: ConstraintSet }` → a `ConstraintResult`
  (`backend/app/constraint_engine.py`): per-state satisfied/violated rule ids, feasible state
  ids, feasible/impossible pair sets.
- `POST /api/state-space/sequences` — body
  `{ flag_ids: number[], included_state_ids?: string[], initial_state_id: string,
  target_state_id: string, max_sequence_length?: number, max_candidate_orders?: number }` →
  a `SequenceGenerationResult` (`backend/app/sequence_generator.py`): candidate sequences, each
  `status` always `"candidate"`, plus `candidate_order_count`/`blocked_order_count`.

All five should reuse the exact field names, bounds (`MAX_FLAGS=10`, `MAX_CASES=1024`,
`MAX_CONSTRAINTS=32`, etc.) and status literals already enforced by the backend's own Pydantic
models — the frontend types in `stateSpace.ts` are written to need zero changes if a route
returning exactly these shapes is added later.

## Recommended next milestone

Either (a) a backend route exposing one of the F05–F09 libraries above, so the preview engine
in `src/features/state-space/preview/` can be swapped for a real `fetch` call behind the exact
same component props, or (b) Transition Intelligence (F10 Sequence Runner) once a route exists
to apply an ordered sequence and observe effective state — both are currently pure Python with
no HTTP endpoint.
