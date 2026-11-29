# Vultur Shift frontend

## Consolidated release checkpoint — 2026-11-29

F33–F35 are now formally accepted in controlled evidence scope (38/40 overall),
with F10/F16 live criteria still incomplete. Release QA reran236 frontend tests
(including2 compatibility integration regressions), TypeScript, ESLint and build.
Fresh locked installation and production build succeeded in an isolated source
snapshot. Existing browser evidence was preserved and inspected without new runs.
See [release readiness](../docs/RELEASE_READINESS.md) for exact scope and commands.
The historical sprint records below are retained as evidence of their checkpoints.

React 19, strict TypeScript and Vite application. The UI uses the existing Sora font,
#123E4A / #24788A palette, shared controls and React Flow. All 40 catalog features
remain targets. A navigable module does not establish feature acceptance or live safety.

## Run and verify

Use Node24 LTS and the declared locked dependencies (`npm ci`). Release QA verified a fresh temporary installation; your existing environment was preserved.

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
Static hosting must serve `dist/` with SPA history fallback. Any backend proxy
requires a separate deployment/security review; do not publicly expose the
enabled controlled laboratory. Local Host/Origin checks are not authentication. `vite preview` previews static assets;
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
- `src/App.tsx`: distinct lazy routes for Experiment Lab, Transition Intelligence,
  Safety and Recovery, Analytics and the other modules. Existing route paths remain valid.
- `src/features/experiments/RecordedEvidence.tsx`: shared graph, phase-grouped timeline,
  summary, HTTP assertions and independent invariant views. All consumers use the same
  validated records; there is no duplicate mutation or comparison implementation.
- `TransitionIntelligencePage.tsx`, `SafetyRecoveryPage.tsx`, `CoverageWorkspace.tsx`
  and `AnalyticsPage.tsx` own focused analysis surfaces. Safety is read-only and explicitly
  limits snapshot/journal inspection to events exposed in the experiment DTO.
- `src/components/workspace/Workspace.tsx`: retained-state tabs with arrow/Home/End
  keyboard navigation, visible active tabs on narrow screens, explicit explanatory
  popovers, expandable/copyable identifiers and focus/scroll result regions.
  Panels remain mounted when hidden to preserve form state and pending requests.
- `src/features/intelligence/HistoryPicker.tsx`: shared bounded experiment selection
  across Lab, comparison, analytics, failure and release views. Scenario/outcome/purpose
  filters and identifier search apply ONLY to the loaded page; selections survive filters
  and pagination. Each picker has an independent radio group.
- `src/api/artifacts.ts` and `ArtifactPicker.tsx`: runtime-validated passive report index
  with UUID keyset pagination, cancellation and explicit Open actions. Replays, reductions,
  scalar reports and release plans can be inspected without rerunning them.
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
| Passive report discovery | `GET /api/evidence/artifacts?kind=replay\|minimization\|release_plan\|remote_config&limit=20&after=UUID`; reports remain individually retrieved through their existing endpoints |
| Comparison / coverage | `POST /api/experiments/compare`, `/coverage`; actual comparable-run results and directed-edge denominator |
| Fault Intelligence F17–F20 | `GET /api/experiments/{id}`, `/{id}/fingerprint`, `/api/experiments/replays/{report_id}`, `/api/experiments/minimizations/{report_id}`; `POST /api/experiments/failures/group`, `/diff`, `/{id}/replay`, `/{id}/minimize` |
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

Final polishing checks: **234 tests passed across 39 files**; `npm run typecheck`,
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

### Earlier browser acceptance checkpoint (before this polishing sprint)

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
F10 and full F16 live integration were not accepted by this controlled evidence.
Authenticated discovery was blocked by missing credentials at that checkpoint. No credentials or live mutations were used.
Graph interactions were responsive for inspected histories; no maximum-size or FPS
benchmark is claimed.

## Final frontend engineering audit — 2026-11-29

### Findings and confirmed defects

- Three routes explicitly rendered the same ExperimentLabPage. They now have distinct
  module responsibilities, sharing validated evidence components instead of full pages.
- Experiment selection was duplicated and mixed original histories with derived child
  runs. Shared filters, provenance, selected rows, bounded search and full-ID copy now
  make those differences visible. Comparison selection remains bound to its submitted pair.
- Remote scalar testing was unrelated to failure fingerprinting. It now belongs to Lab.
- Result cards previously appeared far below their triggers. Inspection now selects the
  corresponding view and focuses a labeled result region; newly loaded risk evidence does
  the same. Loading/errors remain visible and responses retain submitted provenance.
- Live State Space inspection state was local to an unmounted graph section. Initial and
  target configuration choices already lived in the parent and were not confirmed lost.
  The inspected node now also lives in the parent and is clamped to the current graph.
- Compact icon/scroll navigation concealed too many modules. A Modules disclosure now
  exposes labeled links with active-route feedback, closes on navigation and supports Escape.
- Input hint text lacked its programmatic description link. Hints now use aria-describedby.

### Final module organization and retained feature mapping

| Existing route | Workflows / original targets |
|---|---|
| `/` | Real liveness/connection/capability summaries, guided workflow and Bank evidence links; no global invented metrics |
| `/connection-studio/*` | Existing Connector, Environments, Targets, Compatibility; F01–F04 unchanged |
| `/state-space-explorer` | Existing Features, Graph, Pairwise, Constraints, Sequences; F05–F09, planning versus execution distinctions retained |
| `/transition-intelligence` | Matched-history side-by-side orders, actual HTTP/invariant checks and experimental coverage; F11–F12; F09 planning stays in State Space |
| `/experiment-runner` | Scenarios/runner, filtered history, selected results and typed remote configuration; F10, F13–F16, F36 within actual supported contracts |
| `/fault-intelligence` | Source selection, fingerprint/replay, minimization, groups/diff and passive persisted reports; F17–F20 |
| `/safe-path-discovery` | Evidence/discovery and recorded plans; separate path, risk, validation/export views; F21–F24 |
| `/distributed-consistency` | History, measurement configuration and propagation/drift/cache analysis; existing measured SVG/table evidence retained; F25–F28 |
| `/safety-and-recovery` | Capability guard and recorded restoration/snapshot/journal chronology; F29–F32 within the public evidence boundary |
| `/visualization-and-analytics` | API-derived coverage metric cards plus shared graph/timeline inspection; F33–F36 |
| `/developer-ecosystem` | CLI, YAML, CI/CD and MCP tabs with copy feedback and verification limits; F37–F40 |

Ordinary titles omit feature numbers; mapping stays here, in source comments and acceptance
references. All 40 targets remain. No shared acceptance/status document was modified.

### Actual verification in this sprint

- Full suite: **234 tests / 39 files passed**, including 14 additional tests beyond the
  previous 220-test checkpoint. TypeScript, ESLint, production build and frontend diff
  whitespace checks passed. Existing non-failing react-compiler-runtime bundler warning remains.
- Regression coverage: distinct routes/no execution on mount; retained tabs and keyboard
  navigation; result focus; identifier copy fallback; page-only filters and hidden selections;
  cursor cancellation; comparison provenance across pages; explicit passive report reads;
  malformed artifact indexes; compact menu/Escape; live graph inspection across tab changes.
- Native Brave screenshots and accessibility trees were inspected at desktop, 768-pixel
  tablet width and 390 × 844 mobile emulation. No browser automation dependency installed.
- Real original Bank comparison again returned observed_divergence. Side-by-side evidence
  showed activation order 2→1 versus 1→2, identical initial/final state IDs, HTTP 200 workloads
  and the three independently violated engine-first checks. Flags remain numeric because
  these records do not expose a separately verified feature-name mapping.
- Lab Inspect opened/focused Results; graph edge selection exposed the failing final
  checkpoint; grouped timeline retained all 28 ordered events. Live planning node inspection
  survived Graph → Pairwise → Graph in the browser.
- Analytics recalculated only the two selected originals: 384 possible directed edges,
  eight confirmed (2.083%), one passing and one failing checkpoint, one conflict, 376 untested.
  These values are API-derived; they are never dashboard defaults.
- Passive index/read flow reopened replay report `3fa83390-addb-4f01-bd39-c2bcdc323fc5`
  and minimization `ddd5fde2-cdac-487c-84c2-e78a9a6863d0`. The latter retained its actual
  8→5 reduction, 12 attempts and exhausted budget; no new reproduction was executed.
- Saved validated release plan opened from its index; risk displayed actual 0.906–1.746 ms
  latency observations with exact seconds retained in expandable evidence. Validation remained
  disabled for the already validated plan, and exports remained passive links.
- Mobile Modules menu, labeled links, active route, automatic close and censored consistency
  selection were inspected. The non-converged report retained Not observed and open/censored
  windows with verified restoration. Developer MCP tab retained local/external distinctions;
  Copy MCP configuration displayed Copied. Native keyboard Right and End selected YAML
  and MCP tabs with focus retained. The final console view showed only React DevTools
  information, no application errors and No issues.
- The running backend's read-only connection response now reports connected. This differs
  from the earlier missing_credentials checkpoint: backend integration is being managed by
  another session. No credential was read/entered by this frontend sprint, and no authenticated
  discovery or live mutation acceptance is inferred from that one status response.
- No new mutation experiment, replay, reduction, validation or measurement was executed in
  this polishing sprint. Existing evidence and running services were preserved. Disabled and
  unavailable execution/error paths are regression-tested; the active backend was not stopped
  to simulate outages. Earlier independent QA is historical; it was not rerun by another agent.

### Changed file inventory

New production files: `components/workspace/Workspace.tsx` and its CSS;
`api/artifacts.ts`; `features/intelligence/ArtifactPicker.tsx`;
`features/experiments/{RecordedEvidence,CoverageWorkspace,TransitionIntelligencePage,
SafetyRecoveryPage,RemoteConfigurationPanel}.tsx`; `useExperimentAction.ts`.

Updated production files: `App.tsx`, `app/Sidebar.tsx` and CSS, `components/ui/Input.tsx`,
`styles/global.css`, experiment Lab/Analytics/CSS, Fault/Release/HistoryPicker/ResultSummary
and intelligence CSS, Consistency, Developer Tools, Overview, State Space page and four
live planning sections. API contracts and runtime experiment/consistency parsers were preserved.

New tests: `api/artifacts.test.ts`, `components/workspace/Workspace.test.tsx`,
`app/Sidebar.test.tsx`, `features/intelligence/HistoryPicker.test.tsx`.
Updated route, experiment, intelligence, consistency, developer and State Space regressions.
This README is the only documentation modified by this frontend sprint.

### Remaining integration actions and limits

- Keep backend ownership separate. Full snapshot/journal records and manual recovery do not
  have a public browser API; only actual chronology/outcomes are exposed. No placeholder
  recovery buttons were added. Scenario building remains limited to supported server fixtures.
- The artifact index endpoint must be available for passive report browsing. Its failures
  remain visible; manual known-ID retrieval is retained without fabricated fallback data.
- Filters/search are page-scoped. No database-wide query or chronological sort is claimed.
- Frontend selections survive related tab changes, not a full route departure or browser reload.
- Maximum-size graph benchmarking, a complete screen-reader audit and external MCP client
  integration remain follow-ups. Observed responsiveness is not a calibrated performance score.
- Backend/source/root/shared documents and unrelated uncommitted files were left to their owners.
  No new dependency, commit, push, live write or evidence deletion was performed.

### Complete local startup commands

Flagsmith is already running; reuse it. If stopped, use its existing Compose
project (path verified from container labels; no environment/credentials inspected):

```sh
docker compose -f /PATH/TO/flagsmith/docker-compose.yml up -d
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
3. In Experiment Lab open History, filter Purpose to Original experiments and inspect existing schema-first and engine-first records. If the
   operator explicitly authorizes fresh runs, initiate each fixed controlled scenario.
   Show equal final configurations, different invariant outcomes, timeline and recovery.
4. Open Transition Intelligence and compare the matched histories. Open Analytics and calculate recorded directed-edge
   coverage; explain its denominator, unknown prefixes and conflicting checkpoints.
5. In Fault Intelligence select the failed record, or open existing reports from Recorded reports. Inspect its signature and invariant
   checks. Explicitly initiate replay/minimization only when desired; show provenance,
   budgets, observed reduction and uncertainty.
6. In Recorded release plans, open saved plan `60db44c6-99c6-51bb-b4c9-e9fe45364f2d`, or select recorded release evidence and initial/target states. Discover the shortest
   tested candidate, inspect risks, explicitly validate the whole path if desired,
   then export passive JSON/Markdown.
7. Inspect a recorded consistency result: uncached versus cached observations, stale
   reads, convergence timeline, censored intervals and restoration. Label local scope.
8. Finish with Developer Tools: copy CLI/YAML/gate/MCP examples and explain local versus
   externally unverified integrations. No CI service or paid infrastructure is required.

AI assistance: Codex implemented/reviewed frontend code and tests with independent QA
subagent review. Third-party libraries retain their existing package licenses; no new
frontend dependency was introduced.
