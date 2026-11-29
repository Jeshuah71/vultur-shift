# Testing strategy

## Consolidated release QA — 2026-11-29

Release QA actually passed855 backend,32 sandbox,236 frontend and9 separate SDK tests (1,132 total), local quality gate exit0 and frontend typecheck/lint/build exit0. The optional SDK suite has isolated pinned requirements at backend/sdk_contract_tests/requirements.txt. Fresh Python3.13.9 and Node24.22.3 ARM64 source-snapshot verification passed; remote clone/Linux verification is not claimed.

See [RELEASE_READINESS.md](RELEASE_READINESS.md) for commands, evidence and limitations.

## Final backend integration — 2026-11-28

Full regression848 backend/32 sandbox passed; Ruff/diff passed. New tests:
test_final_infrastructure.py11, test_final_integration.py6 (17 total), also
independently passed by QA. Source changes include bounded management reads,
controlled null/Boolean restoration, passive identity/catalog witness validation,
pure SDK-result contracts, additive APIs and complete ASGI/CLI/MCP demonstration.
The6 integration tests were rerun after correcting MCP-success counting, including
a failed-tool reply that must retain workflow_passed:false and4 successes.
No live SDK/CAS or clean install proof is claimed. Frontend was not modified or
retested. Complete reproduction and recorded versions: BACKEND_RELEASE_READINESS.md.

## Consistency/ecosystem milestone — verified 2026-11-28

Final full suites: **831 backend passed**, **32 sandbox passed**. Combined Ruff
and Git diff checks passed.80 new backend tests: test_consistency20,
test_developer_cli15, test_scenario_yaml13, test_release_gate10,
test_mcp_server15, test_ecosystem_router7. All80 independently rerun by QA;
no remaining scoped blocker after three timing/control/baseline fixes.
Actual-cache/ASGI tests are separate from injected-clock deterministic deadline
oracles. Tests cover cancellation, late values/censoring, timeout/poll limits,
typed drift, four TTL instances, unsafe YAML, CLI exits, gate failures/unverified
results, MCP framing/lifecycle/readonly tools/pagination/bounds and API guards.
Subprocess CLI gate and MCP startup/discovery/read were actually exercised.
No external assistant connection, live SDK or hosted CI verification claimed.
See DISTRIBUTED_CONSISTENCY.md and DEVELOPER_ECOSYSTEM.md for reproduction.
Frontend remains owned by the other session and was not retested here.

## Fault/release milestone — final verification 2026-11-28

Complete backend **751 passed**; sandbox **32 passed**; combined Ruff passed.
Git diff checks passed. Seventy added backend tests cover fingerprints/diffs,
replay/minimization, release planning/risk/export, scalar experiments, immutable
storage/legacy compatibility and bounded APIs. Six new test files are listed in
[FAULT_INTELLIGENCE.md](FAULT_INTELLIGENCE.md). Independent QA reviewed the
milestone once, verified three corrected findings, and performed a narrow legacy
codec followup (5 storage +23 history/evidence tests and corruption probes).
No remaining scoped blocker; frontend101 remains previously reported only.
Historical test totals below are superseded by this checkpoint.

## Controlled Experiment Execution milestone — 2026-11-28

Actual full regressions: **681 backend tests,32 sandbox tests passed**, combined
Ruff and diff passed. New backend methods:19 runner/failure,23 evidence/history/
comparison/coverage,9 API. Three sandbox methods exercise conditional pristine
reset and competing writes. Frontend101 remains previously reported, not rerun.

Independent QA discovered and verified fixes for a real slow POST outliving F14
timeout, incorrect business attribution to a later edge, hidden prepared
reservation after failed readback, premature attempted chronology and mismatched
ASGI/store identity. All critical cases are persisted. Other cases cover expiry
at write boundary, attempt/confirmation journal failures, lost CAS response,
cancellation drain/history, F31 conflict, capacity admission, missing/incomparable
records, checksum/SQL guards, strict safe DTOs, cohort/identity-definition binding,
duplicate Host/Origin and all nested OpenAPI references.

Independent selections:19 runner,18 existing F31,22 existing F29,32 sandbox,
23 evidence and9 API tests passed; selections overlap full totals. Passing tests
are not exhaustive proof. Remaining gaps include process termination/rebinding,
repeated cancellation and broader multi-process/public-load behavior.

Standalone tested from root (temporary private databases, no listener):

```bash
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.experiment_demo
```

Schema-first passes, engine-first violates three independent ledger checks,
both restore flags; comparison observes matched divergence. Eight distinct
confirmed edges out of384, with only the shared final edge receiving passed/
failed business checkpoints. Raw response documents stay private. See
EXPERIMENT_EXECUTION.md for opt-in APIs, resource limits and catalog acceptance
boundary (19/40; real Management F10 remains unchecked).

## Independently reviewed F15 and Planning API checkpoint — 2026-11-28

Actual review runs: 587 backend tests, 22 sandbox tests, combined backend/sandbox
Ruff and git diff --check passed. Commands from repository root:

```bash
(cd backend && .venv/bin/python -B -m unittest discover -s tests -q)
(cd sandbox-app && ../backend/.venv/bin/python -B -m unittest discover -s tests -q)
backend/.venv/bin/python -B -m ruff check --no-cache backend/app backend/tests sandbox-app
git diff --check
```

F15 adds 109 methods above F14's 422-test baseline. Its generic result/arithmetic
and Bank-specific tests cover strict signed64 integers, Boolean rejection,
missing/null/type errors, collection/arithmetic bounds, immutable projections,
independent balance/ledger/posting/retry checks, baseline history retention and
redacted deterministic results. test_invariant_engine.py supplies ten scenario
tests; test_invariant_bank_integration.py supplies one real F13/F14/F15 ASGI
matched-history test with separate temporary SQLite databases and sockets/DNS
blocked. Same baselines, final flags and balances still yield three independent
ledger integrity violations in engine-first while schema-first passes.

Independent F15 QA ran overlapping invariant/Bank test selections and Ruff;
counts are not additive. Supplemental non-persisted probes verified scenario
idempotency success/duplicate effects, each missing or wrong-slot reference,
synthetic cohort binding/undeclared cohort denial, and refusal to reconcile a
cohort against an environment baseline. No blockers found. Persist these probes
as follow-up regression methods. Evidence provenance is trusted capture, not
authenticated proof; hidden side effects/live SDK cohorts remain unverified.

Planning adds 56 methods: 14 states/graph, 12 pairwise, 15 constraints and 15
sequences. Independent QA reran all 56 and Ruff, plus non-persisted probes for
multi-chunk overflow before retaining excess bytes, actual receive timeout,
disconnects, malformed/deep JSON, resolved nested OpenAPI schemas, maximum safe
browser IDs, exact serialization and cross-endpoint feasibility agreement.
Persist these probes as nonblocking follow-up. Five seconds bounds reception
only; no public-load resilience, overall deadline or admission limit verified.

Frontend 101 tests is prior human-reported evidence, not rerun in this backend
review; concurrent frontend work is preserved. Existing Starlette/Pydantic
warnings remain non-failing. These checks prove neither exhaustive correctness
nor F29–F32 runner wiring, live Flagsmith writes/restoration or a live listener.
F15 accepted in bounded library/in-process scope; count 16/40. Historical
checkpoints below retain their original evidence and scope.

## Current F14 checkpoint — 2026-11-27

Complete backend suite: **422 methods in43 files**; sandbox: **22 methods**.
Primary and independent QA passed both suites, combined Ruff --no-cache and
git diff --check. F14 contributes72 methods across seven test files. Earlier
counts below are historical checkpoints. No dependency installation was needed.

Coverage includes safe result consistency; strict scalar/type matrices;
missing/null and nested object/array traversal; redaction; JSON byte/depth/digit
limits, duplicate/non-finite rejection; current registry binding; destination
escapes; redirects/compression/proxy settings; incremental overflow/early close;
single POST attempts; timeout/transport uncertainty before and after headers;
overall deadline cancellation; deterministic monotonic elapsed time; and real
Bank ASGI observation with temporary SQLite. Socket/DNS requests are blocked.
Supplemental QA Bank POST/GET evidence is in STATUS.md, distinct from persisted
test counts. No full scenario, business invariants or live network verified.

Focused F14 suite from backend/:

```bash
.venv/bin/python -B -m unittest discover -s tests -p 'test_http_*.py' -q
```

Mock responses for streaming must use unread `Response(..., stream=...)`, not
prebuffered content/json shortcuts. Async mocks must cooperate with cancellation.
Status-only and JSON-required execution are tested separately. Only safe
operation results may be exposed; decoded evidence remains private to services.

## Current F13 checkpoint — 2026-11-27

Complete current backend suite: **350 tests in 36 files**; sandbox: **22 tests**.
Primary and independent QA ran both complete suites successfully plus combined
Ruff --no-cache and git diff --check. Historical per-feature totals below are
earlier checkpoints. F13 adds 96 methods across eleven test files and uses the
existing unittest environment, without new dependencies.

Scenario tests cover strict/tagged/immutable structure, serialization, canonical
planning compatibility, bounds and duplicates, nested bypass revalidation,
registry/cohort/operation/invariant relationships, typed retry equality and
all 24 retry-order permutations. Matched Bank fixtures have the same baseline,
workload, assertions/invariants and final flags with opposite initial orders.
Tests block sockets where composing public services/fixtures. No network or
actual scenario execution is needed. This does not validate F14/F15 execution,
live Flagsmith, runtime reset equivalence or SDK transition freshness.

Focused scenario suite from backend/:

```bash
.venv/bin/python -B -m unittest discover -s tests -p 'test_scenario*.py' -q
```

Run complete regression and combined lint commands from the current STATUS.md
for the final gate. Preserve exact scalar types during F14 equality evaluation;
missing/null and object-key/array-index distinctions are part of the contract.

## Independent Bank Sandbox

From `sandbox-app/`, reuse the installed backend virtual environment:

```bash
../backend/.venv/bin/python -B -m unittest discover -s tests -v
../backend/.venv/bin/python -B -m ruff check --no-cache bank_sandbox tests
../backend/.venv/bin/python -B -m bank_sandbox.demo
```

22 sandbox tests pass, alongside the unchanged 254 backend tests. Independent
custom QA reran the 22 tests, combined backend/sandbox Ruff and diff checks
successfully. Tests block socket connections and exercise actual temporary
SQLite transactions through in-process HTTP. Coverage includes repeatable
reset, equal-final-flag/different-persistent-ledger sequences, reopening,
idempotent retries/conflicts, concurrent reservations, deferred settlement,
SQL rollback after partial statement execution and bounded/redacted local HTTP
guards. `demo` reports actual matched-baseline evidence without a listener.
See `sandbox-app/README.md` and STATUS.md for contracts and limitations. This
does not establish live SDK integration, F10/F11/F15 acceptance or real-network
Uvicorn behavior. Existing TestClient deprecation warning remains.
Unit: state counts, stable ordering, constraints, pairwise coverage, BFS, failure fingerprint and minimizer; empty/invalid input, unreachable paths, budgets. Contract: verify real installed Flagsmith endpoints and response schemas; mocked error cases (401/403/404/429/5xx, timeout, malformed response). Integration: approved disposable environment, real flag writes/readback, SDK observation, deterministic target reset, identical final flags with different ledger outcomes, restore verification, interrupted recovery/conflict handling. E2E: UI and CLI show real data, replay, exports, unknown states; MCP reads only. Identity testing uses fixed synthetic identifiers and records effective variant; do not assume assignment distributions without evidence. Local quality gate: pytest, frontend tests, lint/typecheck/build, optional integration script with explicit human approval; no hosted CI dependency. Record commands, versions, actual outcomes and limitations. No fabricated metrics.

## Current backend regression suite

From backend/ with the existing virtual environment:

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m ruff check app tests
```

The twenty-five test files contain 254 test methods and use standard-library unittest (also collectable by Pytest). All configuration values are synthetic. Adapter/route tests block real HTTP transport and use HTTPX MockTransport or in-process TestClient. No external service, credential files or real process environment is required. Live read-only F01/F02 evidence is recorded separately as human-reported verification in STATUS.md; unit success alone does not establish live connectivity.

## F03 registration coverage

The same local unittest/Ruff commands cover target contracts, registry and routes. Target route tests replace registry dependencies, reject any Flagsmith settings dependency, and block outbound HTTP. Coverage includes conflict/idempotency, in-memory isolation, short-lived two-thread duplicate registration, disallowed destinations/paths, validation-bypass rechecks, Origin/JSON guards and fixed validation error redaction. No running target, credentials or live Flagsmith required. Current full suite: 254 tests passing; see STATUS.md for review and acceptance.

## F04 compatibility coverage

Compatibility model, service and route tests use only synthetic values and mocked/blocked HTTP. They cover successful/failed/partial reads, prerequisite gating, unavailable evidence, scoped target registration, missing credentials, safe error reasons, redaction, selector validation, unknown application version and writes remaining untested. No target is contacted or Flagsmith state changed. See STATUS.md for the latest actual suite and QA/live evidence.

## F05 state generator coverage

The standard-library-only core has pure regression tests for ordering/count/uniqueness, zero-to-ten flags, the empty configuration contract, invalid inputs and duplicates, caller/hard budgets, pre-generation guards, stable fingerprints across process hash seeds, laziness and immutability. Synthetic F02 feature models verify the selected-ID boundary without importing them into the algorithm. Cross-process checks disable site packages and supply a minimal synthetic environment; no credentials or external services are needed. Current full suite: 254 tests; see STATUS.md for QA and acceptance.

## F06 state graph coverage

Pure tests cover required 1/2/3/6-flag counts plus the hard ceiling, one-flag metadata and reverse edges, F05 identifiers, deterministic adjacency, excluded neighbors checked with an independent small all-pairs oracle, zero/empty/disconnected subsets, resource guards before enumeration/edge allocation, invalid inputs and ID collisions, and immutable possible-only output. Production uses direct integer-neighbor lookup, not the test oracle's pairwise method. Current full suite: 254 tests; see STATUS.md for independent QA and acceptance.

## F07 pairwise coverage

Verifier and selector tests cover complete and deliberately partial coverage, feasible-only denominators, deterministic ties, configuration reduction and uniqueness, zero/one/empty cases, input/resource rejection and F06 identifier compatibility. Fault-injected greedy caches must fail independent verification instead of producing false coverage metrics. The entire suite is local and uses no service credentials. Current full suite: 254 tests; see STATUS.md for QA and acceptance.

## F08 constraint coverage

Seven model tests and eleven engine tests cover declarative parsing/limits, dependency and exclusion truth tables, simultaneous violations, unknown references, contradictory rules, empty inputs, canonical state validation, deterministic diagnostics, retained rejected states and immutable output. Graph/pairwise integration verifies feasible-only nodes and pair denominators, including no feasible configurations. A 10-flag/1024-state fixture exercises the 32-rule ceiling. No external service or configuration execution is required. Current full suite: 254 tests passed; Ruff passed.

## F09 transition generator coverage

Twelve test methods verify 1/2/3/6-flag factorial counts (including 720 orders), endpoint and edge continuity, one changed flag per step, deterministic order/IDs, uniqueness, mixed activation/deactivation, constrained intermediates, blocked targets, valid longer detours outside monotonic scope, zero-transition plans, strict inputs, malformed graphs, immutable results and pre-enumeration resource rejection. Candidate budgets include orders blocked by constraints. Full suite: 178 tests passed; Ruff passed. No configurations are executed.

## F29 safety coverage

Twenty-two tests cover strict/bounded immutable policy models, positive grants and fail-closed defaults, protected/unknown environments, own-control project exclusion, exact instance/destination/project/environment/target binding, expired/future/stale grants, malformed clocks, expiry during probes, malformed/incomplete/failed compatibility results and fixed redacted decisions. Actual F04 service composition is exercised with synthetic discovery services; real HTTP transport is blocked. No credentials, real allowlist, grant endpoint or Flagsmith mutation is involved. Current full suite: 254 passed; Ruff passed.

### F29 daylight-saving regressions

The original time comparisons failed two DST-fallback regressions. The human corrected duration arithmetic and clock comparisons to normalize all instants to UTC. The latest primary run passes all 178 tests, including both regressions; Ruff passes. Independent QA revalidated all 178 tests and recommended scoped library acceptance. Supplemental QA checked 64 DST lifetime combinations and 80 clock comparisons against UTC oracles.

## F30 snapshot coverage

Twenty tests in test_snapshots.py cover strict typed models, UTC normalization, canonical JSON/digests, malformed/duplicate/missing data, limits, corruption detection, private SQLite records, idempotency/conflicts, append-only UPDATE/DELETE guards, failed-insert rollback, context checks and reopening. Capture tests compose real F01/F04/discovery services with HTTPX MockTransport and temporary SQLite files; real HTTP is blocked. Selected original values are internal only; synthetic management/environment keys and unselected remote values are absent from stored records. Latest complete suite: 198 passed; Ruff passed. Independent QA accepted the scoped library after independently running all 198 tests/Ruff and eleven supplemental round trips. Direct external SQL replacement remains outside the append-only application API guarantee.

## F32 recovery journal coverage

Twenty-nine methods cover strict event shapes, canonical serialization, UTC, typed value digests, snapshot binding, finite-state transitions, interrupted prefixes and unresolved operations, SQL atomicity and ordering, conflicts/idempotent retries, stale positions, two concurrent writers, capacity limits, append-only/replace guards, corruption and tail detection, clean cancellation, database reopen and bounded restart discovery including empty filtered pages. Temporary SQLite databases only; no external requests or credentials. Latest complete suite: 227 passed; Ruff and diff checks passed. Independent QA accepted the scoped journal library and independently reran these checks. Supplemental concurrent-creation and event-replacement checks also passed.

## F31 restoration coverage

Twenty-seven tests cover restoration journal states/retry limits/reservation release, pure desired-state planning, and orchestration using in-memory conditional writes plus temporary SQLite. Service cases include all four supported original value types, no-op/repeated recovery, lost response and non-applied requests, crash after apply, readback outage, denied/lost authorization, untrusted restart identity, mismatches/corruption, partial recovery, unsupported adapter, final-verification failure and cooperative locking. A focused regression ensures holding the sidecar advisory lock does not block SQLite transactions. Complete backend suite: 254 passed; Ruff/diff checks passed. Independent QA accepted the scoped library after independently running 254 tests/Ruff/diff checks. Supplemental production denial, unsupported observation, journal failure before writes and cross-process locking also passed. No live restoration is verified.
