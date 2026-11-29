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

Final checks: **218 tests passed across 34 files**; `npm run typecheck`,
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
| F33 Interactive Graph | Planning React Flow renders backend states and directed edges; experiment graph renders recorded transitions, preserves repeated/conflicting observations, supports node details and a keyboard state selector. Regression tests inspect node/edge data and selected details. **Implementation criteria demonstrated in tests; final visual/browser acceptance pending.** |
| F34 Execution Timeline | Recorded monotonic event order, actual start/completion timestamps, step IDs, HTTP assertions, invariant outcomes and separate restoration/reset are rendered and tested. **Controlled recorded-evidence scope demonstrated; browser acceptance pending.** |
| F35 Coverage Dashboard | API-derived attempted/confirmed/passed/failed/uncertain/untested edges, exact denominator, percentage and selected run count. Cohort labels and backend comparability restrictions are explicit; overlapping passed/failed evidence stays visible. **Controlled recorded-evidence scope demonstrated; browser acceptance pending.** |

No shared catalog acceptance file was changed: frontend ownership was restricted to
this directory. No backend/sandbox tests were rerun by this frontend task.

Browser checks were attempted through existing computer-use tools. Inventory reported
`The browser access host is unavailable`; native Brave access timed out twice. No
screenshots, viewport checks or browser console results could be obtained. Existing
local HTTP checks reached the Vite proxy: capabilities returned `enabled:false`,
`live_writes:false`; experiment and consistency history returned HTTP 503
`controlled_lab_not_configured`. This proves the disabled backend contract, not visual
rendering. Unavailable and disabled UI paths are verified by component/route tests.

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
- Manually inspect 390 px, 768 px and desktop widths; keyboard focus, tab arrows,
  long IDs, table scrolling, graph zoom/selection and export downloads. Check the
  browser console. These are the remaining release-readiness actions, not completed QA.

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
6. Select recorded release evidence and initial/target states. Discover the shortest
   tested candidate, inspect risks, explicitly validate the whole path if desired,
   then export passive JSON/Markdown.
7. Inspect a recorded consistency result: uncached versus cached observations, stale
   reads, convergence timeline, censored intervals and restoration. Label local scope.
8. Finish with Developer Tools: copy CLI/YAML/gate/MCP examples and explain local versus
   externally unverified integrations. No CI service or paid infrastructure is required.

AI assistance: Codex implemented/reviewed frontend code and tests with independent QA
subagent review. Third-party libraries retain their existing package licenses; no new
frontend dependency was introduced.
