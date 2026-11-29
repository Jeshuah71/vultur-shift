# Vultur Shift frontend

React 19, strict TypeScript and Vite application. The UI uses the existing Sora font,
#123E4A / #24788A palette, shared controls and React Flow. All 40 catalog features
remain targets. A navigable module does not establish feature acceptance or live safety.

## Run and verify

Use the already provisioned dependencies; this milestone installed none.

```sh
cd frontend
npm run dev
npm run typecheck
npm run lint
npm test
npm run build
npm run preview
```

Development proxies `/api` and `/health` to `http://127.0.0.1:8002`.
Override with `VULTUR_BACKEND_ORIGIN=http://127.0.0.1:8002 npm run dev`.
Production hosting must serve `dist/`, provide SPA history fallback, and proxy those
paths to the backend on the same origin. `vite preview` previews static assets;
it is not the production API proxy. Never place credentials in `VITE_` variables.

The backend normally disables execution. Its operator can launch the existing
opt-in controlled lab from the repository root, using a new private directory:

```sh
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.experiment_server --directory /private/tmp/vultur-demo
```

This is an operator action, not something the frontend launches. Existing backend
safety, registration, admission, snapshot, journal and restoration checks remain
mandatory. Leaving a page cancels its HTTP request, but does not prove that an
already submitted experiment stopped. Inspect immutable history/recovery before
retrying an uncertain execution. No mutation automatically retries.

## Architecture

- `src/app/`: persistent responsive navigation, topbar liveness and route metadata.
- `src/App.tsx`: lazy module routes. Transition Intelligence and Safety and Recovery
  intentionally open the shared Experiment Lab, whose recorded results include
  comparison, restoration and application reset. No recovery mutation API is invented.
- `src/components/ui/`: shared accessible controls, pagination, error/empty states.
- `src/api/client.ts`: same-origin JSON client, abort propagation, stable error codes.
- `src/api/useAsync.ts`: read requests with cancellation and stale-response rejection.
- `src/api/planning.ts`, `experiments.ts`, `intelligence.ts`, `consistency.ts`:
  runtime wire validation followed by internal conversions. Planning and experiments
  use separate wire/internal representations; consistency retains a validated typed
  evidence object. Intelligence preserves bounded JSON evidence alongside validated
  fields used by semantic views. Unexpected shapes fail visibly; no simulated fallback.
- `src/features/`: module-specific components, CSS modules and colocated tests.

Execution actions use an AbortController and ignore stale completions. Mount effects
only read capabilities/history. Runs, replay, reduction, scalar testing and fresh
path validation require an explicit button action and backend-enabled capability.
Passive release exports use GET links and never change configuration.

Planning defaults to the actual backend. Its separately selected offline preview
remains clearly labeled, has distinct IDs, and is never enabled by an API failure.
Generated configurations and candidate sequences are not experimental evidence.

## Available modules and APIs

All paths below are actual inspected backend contracts. Query/cursor and bounds are
validated by the backend; history pages use UUID keyset pagination, not chronological
sorting. Frontend page size is 20 where supported.

| Module | APIs / functionality |
|---|---|
| Connection Studio F01–F04 | `GET /health`, `/api/connection`, `/api/projects`, `/api/environments`, `/api/features`, `/api/targets`, `/api/compatibility`; `POST /api/targets` |
| Planning F05–F09 | `POST /api/planning/states`, `/graph`, `/pairwise`, `/constraints`, `/sequences` |
| Experiment Lab | `GET /api/experiments/capabilities`, `/api/experiments`; explicit `POST /api/experiments`; recorded ordered events, HTTP assertions, structured invariants, selected state details and recovery |
| Comparison / coverage | `POST /api/experiments/compare`, `/coverage`; actual comparable-run results and directed-edge denominator |
| Fault Intelligence F17–F20 | `GET /api/experiments/{id}`, `/{id}/fingerprint`; `POST /api/experiments/failures/group`, `/diff`, `/{id}/replay`, `/{id}/minimize` |
| Remote configuration F16 partial | Explicit `POST /api/experiments/remote-config`: integer, string, Boolean and nullable-string controlled fixtures; typed observation summaries and per-case restoration |
| Release Planning F21–F24 | `POST /api/experiments/shortest-path`; `GET /api/experiments/release-plans/{id}`, `/{id}/risk`, `/{id}/export?format=json\|markdown`; explicit `POST /api/experiments/release-plans/{id}/validate` |
| Distributed Consistency F25–F28 | `GET /api/consistency/experiments`, `/{id}`; explicit `POST /api/consistency/experiments`; 2–4 instance TTL settings and actual measured evidence |
| Developer Tools F37–F40 | Passive verified CLI/YAML/gate/MCP examples with copy controls, documented verification limits; no pretend web execution of command-line integrations |

Release plans distinguish candidate, observed complete, freshly validated and
failed/unresolved/unreachable outcomes. Risk includes conflicting, untested,
uncertain and missing-checkpoint edges. JSON and Markdown exports are passive.
Minimization reports observed reduction under attempt/time budgets, never global
minimality. Matching fingerprints are not root-cause proof.

Consistency shows actual per-instance readings, typed effective values, cache hits,
stale counts, censored windows and independent control/restoration outcomes. Its SVG
timeline has an equivalent detailed table. These are controlled local TTL-cache
measurements, not Flagsmith SDK benchmarks.

## Verification and acceptance evidence

Final checks: **220 tests passed across 35 files**; `npm run typecheck`,
`npm run lint`, `npm run build` and frontend `git diff --check` passed.
The build emits one non-failing dependency warning about the `use no memo` directive
in `react-compiler-runtime`; no application error was reported. Independent QA also
passed 20 focused API tests (overlapping the full suite, not additive).
Focused tests use declared fixtures as test inputs; fixtures are not application
fallback data or real run claims.
The full test suite runs files sequentially for the M1 / 8 GB resource limit.

Independent QA compared routes and payloads against backend models. It identified
and prompted corrections for repeated directed-edge evidence loss, stale source/result
attribution and comparison selections surviving pagination. Regressions cover those
cases. Runtime malformed-response tests, disabled execution, explicit initiation,
request cancellation, recorded invariant/timeline/coverage and page routing are covered.

| Feature | Evidence and acceptance boundary |
|---|---|
| F33 Interactive Graph | Planning React Flow renders backend states and directed edges; experiment graph renders recorded transitions, preserves repeated/conflicting observations, supports node details and a keyboard state selector. Regression tests inspect node/edge data and selected details. **Accepted in controlled scope after actual browser inspection of recorded graph interactions.** |
| F34 Execution Timeline | Recorded monotonic event order, actual start/completion timestamps, step IDs, HTTP assertions, invariant outcomes and separate restoration/reset are rendered and tested. **Accepted in controlled scope after actual browser inspection.** |
| F35 Coverage Dashboard | API-derived attempted/confirmed/passed/failed/uncertain/untested edges, exact denominator, percentage and selected run count. Cohort labels and backend comparability restrictions are explicit; overlapping passed/failed evidence stays visible. **Accepted in controlled scope after actual browser inspection.** |

No shared catalog acceptance file was changed: frontend ownership was restricted to
this directory. No backend/sandbox tests were rerun by this frontend task.

### Browser QA follow-up

Native Brave Computer Use now works; direct browser-host access still reports
unavailable. Screenshots and accessibility trees were actually inspected in the
browser at desktop size, 768 px tablet width and 390 × 844 mobile emulation.

Verified against the running app on `http://localhost:5173`:

- Connection Studio correctly reports `missing_credentials`; real authenticated
  Flagsmith discovery is **blocked**, not verified. Flagsmith itself is already
  running on port 8000. No key was read, entered or exposed.
- Live backend planning: two flags produced four states/eight directed edges,
  full pairwise coverage and two ordered candidate sequences. A forbid-both
  rule produced three feasible states, one rejected state and one impossible
  pair interaction; the constrained graph has three nodes/four directed edges.
- Actual React Flow node selection showed assignments and incoming/outgoing
  transitions. Zoom controls worked. Responsive navigation and horizontally
  scrollable planning tabs/code blocks were visually inspected.
- Browser QA found and corrected overlapping planning nodes, a missing gap after
  the overview workflow, invalid paragraph nesting around loading/error blocks,
  and hidden React Flow attribution. Added resize refitting for the planning canvas.
- A fresh overview load after correction showed only the React DevTools
  informational message, no application console error. Expected HTTP 503 messages
  remain when accessing discovery/history without credentials/configured lab.
- Developer Tools rendered at mobile width; its Copy CLI action showed `Copied`.
- Before authorization, disabled execution and unavailable histories were verified.
  After authorization the port-8002 process was identified, its backend Codex thread
  confirmed idle, and it was gracefully replaced with the documented controlled lab.
  Capabilities now report enabled true, controlled mode, live writes false.
- Mobile corrections contain wide tables, wrap long risk identifiers, shrink grid
  cards and refit experiment/release graphs on resize. Graph labels preserve every
  recorded outcome. History labels distinguish original, replay, minimization and
  path-validation provenance. Corrected screenshots were inspected.
- Fresh console inspections show only the React DevTools informational message,
  with no application errors. Discovery still explicitly reports missing_credentials.

### Authorized controlled evidence and acceptance

All execution was explicitly initiated through the actual UI after authorization.
Evidence is isolated in `/private/tmp/vultur-browser-approved-demo`. Existing records
were preserved. Backend, React frontend and local Flagsmith remain running for review.
These are controlled local Bank measurements, not live Flagsmith SDK benchmarks.

| Evidence | Actual result / identifier |
|---|---|
| Schema-first original | `97bcaa16-a1b8-41c5-8248-e2880d601aa5`: completed; all six ledger checks passed; restoration verified |
| Engine-first original | `3ae094da-6bcd-4346-83ff-880dc7e8f0c8`: invariant_failed; workload HTTP responses both 200; account/ledger agreement, conservation and transaction postings each violated; restoration verified |
| Comparison | observed_divergence; equal initial/final configurations; three differing invariant checks, no HTTP assertion difference |
| Coverage of two originals | 384 possible directed edges; 8 attempted/confirmed (2.083%); 1 passing and 1 failing checkpoint; 0 uncertain; 376 untested |
| Fingerprint | `b16061bf874c25723dbda592cb3f04fbb8e199416a50ee494937b92747bd35a9`; source plus replay formed one group of two occurrences |
| Replay | `07e5c018-4ed2-4873-a26e-468b64196470`: reproduced; baseline/configuration/workload matched; recovery verified |
| Bounded minimization | 12 attempts, 30-second limit; 8 steps reduced to 5; budget exhausted, no global minimality claim. Best child `6a14e86b-86d7-4bc6-adb3-82fee45b7999` |
| Fresh release validation | Plan `60db44c6-99c6-51bb-b4c9-e9fe45364f2d`: validated / complete_rerun_passed; child `9dc3848d-32c8-4841-bcd6-208231e5e2ec`; one conflicting edge and five missing checkpoints remain explicit |
| Passive exports | Downloaded and inspected `release-plan.json` and `release-plan.md` in the demonstration directory; no configuration changes |
| Converged consistency | `bad585bc-eaa0-4e75-81ba-746347d22035`: integer 1000 to 2000; uncached first expected 2.531 ms, 80-ms cached first expected 82.606 ms; six stale cached reads; restoration verified |
| Censored consistency | `0f0bb11f-e7da-4730-8477-dc53c53f076f`: 20-ms timeout, non_converged; cached expected value not observed, two stale reads, open censored window; restoration verified |

F33 browser evidence includes directed recorded edges, unknown prefixes, the failed
final checkpoint, selected effective-state details, zoom and keyboard state selection.
F34 shows 28 actual ordered events per original, timestamps, HTTP/invariant outcomes,
restoration and separate application reset; elapsed durations were 0.413 s and 0.316 s.
F35 derives the displayed denominator and outcomes from only the two selected original
histories with Environment defaults cohort labels. An edge can have both passing and
failing evidence; prefix transitions without business checkpoints remain unknown.
Reload retained all 16 Bank histories and both consistency reports. This data set is
below the 20-record page size; Next is correctly disabled. Multi-page behavior is
covered by regression tests, rather than claimed as browser-verified here.

**Recommend accepting F33, F34 and F35 in these controlled scopes and increasing the
shared accepted count from 35/40 to 38/40.** Shared status files were not modified.
F10 and full F16 live integration remain unaccepted. Authenticated real discovery
remains blocked by missing credentials. No credentials or live mutations were used.
Graph interactions were responsive for inspected histories; no maximum-size or FPS
benchmark is claimed.

### Complete local startup commands

Flagsmith is already running; reuse it. If stopped, use its existing Compose
project (path verified from container labels; no environment/credentials inspected):

```sh
docker compose -f /Users/jeshuaherrera/Projects/flagsmith-hackathon/flagsmith/docker-compose.yml up -d
```

From the Vultur Shift repository root, choose ONE backend mode. Do not run both on
8002. Stop the existing server in its own terminal before switching modes.

```sh
# Read-only FastAPI (does not attach the controlled lab):
cd backend
.venv/bin/python -B -m uvicorn app.main:app --host 127.0.0.1 --port 8002
```

```sh
# Controlled Bank lab + the same FastAPI routes, from repository root:
# Preserve this existing evidence directory. For fresh execution use a NEW directory.
# No experiment runs on startup; never delete existing evidence.
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.experiment_server --directory /private/tmp/vultur-browser-approved-demo
```

```sh
# React, in a separate terminal:
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open `http://localhost:5173`. Authenticated read-only discovery additionally needs
the operator's existing server-side configuration in the backend process; no key
belongs in frontend configuration or chat. The controlled lab uses owned in-process
Bank ASGI fixtures and does NOT need a standalone Bank listener. For the separate
Bank UI/manual HTTP demo only, the documented standalone command is:

```sh
cd sandbox-app
../backend/.venv/bin/python -B -m uvicorn bank_sandbox.main:app --host 127.0.0.1 --port 8003 --workers 1
```

That standalone listener is not a live Flagsmith adapter and is not the lab's
private per-experiment database. No standalone Bank process was needed for this QA.

## Remaining limitations and manual checks

- F10 live Management API execution and full F16 SDK/identity/segment/multivariate
  verification depend on backend integration. No live Flagsmith write was performed.
- The controlled lab needs explicit operator setup and existing recorded evidence.
  Restart retrieval does not authorize replay against an untrusted target binding.
- Fresh path synthesis can refuse unsupported workload interleaving; the backend error
  is shown instead of silently changing the workload.
- Hosted CI, external assistant MCP connection and real SDK benchmark claims remain
  unverified. Developer Tools explains the verified local scope.
- Graph layouts are deterministic and bounded; heavy modules are lazy loaded, with
  visible-element rendering for large planning graphs. Maximum-size graph performance
  still needs browser measurement. No calibrated performance claim is made.
- Maximum-size performance and full automated accessibility auditing remain follow-ups.
  Native screenshots, AX trees, responsive layouts, keyboard controls and console were
  inspected; this was not a calibrated performance or screen-reader audit.
- The current process owns trusted target bindings. After restart, persisted history
  remains readable but replay requires trusted rebinding; use a new dedicated directory
  for fresh execution rather than weakening authorization.

## Hackathon walkthrough

1. Open Overview and follow the guided workflow. Show connection capabilities and
   honest disabled/live integration status.
2. In State Space Explorer select two flags, generate the graph, inspect constraints,
   pairwise coverage and the two candidate activation orders. Explain these are untested.
3. In Experiment Lab inspect existing schema-first and engine-first records. If the
   operator explicitly authorizes fresh runs, initiate each fixed controlled scenario.
   Show equal final configurations, different invariant outcomes, timeline and recovery.
4. Compare the matched histories. Open Analytics and calculate recorded directed-edge
   coverage; explain its denominator, unknown prefixes and conflicting checkpoints.
5. In Fault Intelligence select the failed record. Inspect its signature and invariant
   checks. Explicitly initiate replay/minimization only when desired; show provenance,
   budgets, observed reduction and uncertainty.
6. Open saved plan `60db44c6-99c6-51bb-b4c9-e9fe45364f2d`, or select recorded release evidence and initial/target states. Discover the shortest
   tested candidate, inspect risks, explicitly validate the whole path if desired,
   then export passive JSON/Markdown.
7. Inspect a recorded consistency result: uncached versus cached observations, stale
   reads, convergence timeline, censored intervals and restoration. Label local scope.
8. Finish with Developer Tools: copy CLI/YAML/gate/MCP examples and explain local versus
   externally unverified integrations. No CI service or paid infrastructure is required.

AI assistance: Codex implemented/reviewed frontend code and tests with independent QA
subagent review. Third-party libraries retain their existing package licenses; no new
frontend dependency was introduced.
