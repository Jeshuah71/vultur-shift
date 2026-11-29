# Architecture direction

## Consolidated release QA — 2026-11-29

Release packaging explicitly discovers only app* packages; sdk_contract_tests is an optional isolated verification environment, not a backend runtime dependency. Compatibility integration boundaries remain additive; frontend accepts older responses without the object. No successful discovery or persisted registration grants live mutation/restart authorization.

See [RELEASE_READINESS.md](RELEASE_READINESS.md) for commands, evidence and limitations.

## Final backend integration groundwork — 2026-11-28

`target_identity.py` stores passive immutable enrollment in existing private
artifacts, with exact target/incarnation/scope/fixture identity and fresh trusted
probe challenges. It neither installs registry bindings nor authorizes writes;
default restart recovery remains blocked. Real incarnation authentication and
explicit F29 reauthorization still need integration review.

`sdk_observations.py` projects official flag-result getter contracts into typed
redacted fingerprints with exact target/scope and declared cohort context. It
is independent of network/SDK construction; injected contract tests are not
actual SDK, segment membership or multivariate allocation verification. Existing
controlled scalar execution additionally supports Boolean and string/null.
No upstream override/allocation mutation/restoration was added.

`evidence_router.py` adds bounded artifact ID discovery/readiness without exposing
private declarations/enrollment. `complete_demo.py` composes actual ASGI routes,
CLI and read-only MCP stdio for one reproducible workflow; incomplete stages
remain explicit and affect exit status. The shared management read connector
streams2MiB max and checks a cooperative deadline, retaining old safe shapes.
Acceptance35/40;848 backend/32 sandbox tests passed. F10/F16 remain incomplete.

## Controlled consistency and developer interfaces — implemented 2026-11-28

`consistency_models/observer/service/router.py` adds actual TTL-cache observers
around the existing typed scalar F29–F32 lifecycle, not another mutation engine.
A monotonic acknowledgement precedes independent per-instance readings; typed
values, stable observation context, late/unavailable evidence and censored
windows are retained. Exact Boolean versus integer semantics and instance
identity prevent false equality. Outcomes never imply live SDK propagation.
Checksummed consistency artifacts share existing bounded SQLite storage without
changing historical ExperimentRecord schemas.

`scenario_yaml.py` performs safe bounded event parsing then F13 validation;
`scenario_router.py` validates registration/references and permits execution only
for exact server-owned declarations. `cli.py` exposes closed local API commands
and explicit owned local runs. `release_gate.py` is a pure fail-closed evaluator
of trusted results, not deployment authorization or evidence authentication.
`evidence_reader.py` and `mcp_server.py` serve only safe history/provenance through
a genuine read-only SQLite projection and standard MCP stdio lifecycle/tools.
No tool accepts filesystem/network destinations or mutation/replay/recovery.

Scoped acceptance35/40 after831 backend/32 sandbox tests and independent QA.
F10 real Management API and F16 complete SDK/cohort/multivariate integration
remain blocked/partial. Frontend work is separate. Detailed sources, budgets and
protocol references: DISTRIBUTED_CONSISTENCY.md / DEVELOPER_ECOSYSTEM.md.

## Fault intelligence and evidence-backed planning — implemented 2026-11-28

New layers compose the controlled runner without weakening F29–F32:
private immutable scenario manifests → verified replay/reduction → normalized
failure fingerprints and safe diffs → context-bound evidence graph → BFS
candidate → fresh full-path validation → passive release export.

`experiment_manifests.py` adds checksummed append-only SQLite declarations and
artifacts beside existing recovery/history tables. Public history remains a safe
summary without raw HTTP documents; private trusted synthetic declarations retain
workload data necessary for replay. Checksums detect corruption, not a malicious
administrator able to rewrite both data and checksum. Current registered target
identity is independently required; stored URLs do not authorize rebinding.
Legacy records remain readable without mutation but cannot replay without their
private manifests. Configuration hashes are never inverted to invent values.

`remote_config_testing.py` is a separate fixed typed scalar ASGI target with
atomic SQLite CAS, independent evaluation, snapshots, write-ahead intent/attempts
and restoration. It does not implement Flagsmith SDK, segments or multivariate
experiments. See [FAULT_INTELLIGENCE.md](FAULT_INTELLIGENCE.md).

## Controlled execution milestone — 2026-11-28

RunnerTransitionService now composes existing ownership, F29 authorization,
durable F32 intents/attempts and genuine Bank SQLite CAS. Confirmation requires
both fresh control state and F14 ASGI effective-flag observation. The transport's
actual Bank store must be the adapter's exact store. ControlledSequenceRunner
uses F30 originals, conditional pristine reset, F13 ordering, private F14 evidence,
F15 evaluation and explicit F31 handoff outside the execution lock. Uncertain
mutating handlers prohibit automatic recovery; task completion is not quiescence.

ControlledReadProbe is an explicit server-owned F29 evidence injection; default
live discovery and all classification/grant/protected/expiry checks remain.
ControlledExperimentLab creates separate owned Bank databases, fixed fixtures,
synthetic scope/grants, one-run admission and a durable 64-instance disk quota.
The API is opt-in; no arbitrary scenario or live write adapter is exposed.

Safe experiment DTOs flow into immutable checksum-validated SQLite history.
Comparison checks baseline/workload/interleaving/specification/cohort-definition
equivalence before interpreting divergent outcomes. Coverage uses canonical
directed edges but actual attempted/readback/checkpoint evidence. Prefix edges
remain business-unknown. F11 library/F12/F36 accepted; count 19/40. F10 remains
unchecked pending real Management API and restart identity prerequisites. The
actual runner is environment-only; library identity metadata is not SDK proof.
See EXPERIMENT_EXECUTION.md for complete source inventory, budgets and commands.
Older no-runner descriptions below describe earlier checkpoints.

## Current implemented adapters and invariant evaluation — 2026-11-28

F15 is an internal deterministic evidence library. Generic invariant results,
primitives and checks define bounded outcomes and exact integer algorithms.
Bank fact/projection/balance/posting/receipt/idempotency modules independently
derive business correctness. invariant_evidence.py binds private F14 documents
to exact operations, target UUIDs, contexts and sequence slots;
bank_invariant_evaluator.py composes domain checks; invariant_engine.py resolves
F13 references and dispatches without I/O. Baseline assertions must pass before
reconciliation. Controlled cohort labels do not establish SDK evaluation; an
environment baseline cannot establish cohort reconciliation. Evidence capture
is trusted, not authenticated. No F15 endpoint/UI or full runner is implemented.
Scoped acceptance: 16/40.

planning_router.py, registered in main.py, exposes all five F05–F09 planning POST
endpoints. Bounded streamed JSON reuses canonical domain algorithms and produces
deterministic possible/candidate outputs. Graph and sequence endpoints share
graph construction; constraints also restrict pairwise selection. The deadline
bounds body reception only; thread work/serialization have no overall deadline
or dedicated admission control. The frontend has separately developed state
space integration; its concurrent latest changes were not reviewed here.
Earlier library-only descriptions concern core modules, not absence of these
current HTTP adapters. See API_SPECIFICATION.md for limits and contracts.

F14 implemented internal library: http_assertion_models.py and
http_operation_results.py define safe result contracts; http_assertion_evaluator.py
performs pure typed comparisons; http_response_json.py strictly decodes bounded
UTF-8 JSON. http_request_preparation.py rebinds current trusted targets and
canonical requests; http_streaming_transport.py sends one async bounded request;
http_assertion_engine.py composes the services. Transport injection is trusted
server/test configuration. Private decoded documents support future business
evaluation; report adapters must expose .result only, not the entire execution
record. No scenario runner, public route, UI or live Flagsmith adapter is added.
STATUS.md records15/40 scoped acceptance, tested bounds and validation limits.

F13 implemented library: scenario_configuration.py provides strict Boolean
input wrappers over F05; scenario_assertions.py and scenario_identities.py define
typed declarations; scenario_http.py and scenario_invariants.py declare workload
and business rules. scenario_baseline.py composes F03 contracts; scenario_steps.py
preserves ordered changes/operations. scenario_models.py enforces document-level
budgets. scenario_invariant_validation.py checks references/retry relationships;
scenario_validation.py checks trusted registry binding, cohorts, workload policy
and canonical F05/F06 continuity, returning CandidateSequence planning data.
scenario_bank_fixtures.py supplies matched histories. No route, executor, UI or
live integration is implemented by F13. See STATUS.md for acceptance and limits.

Bank Sandbox implementation: `sandbox-app/bank_sandbox` is an independent
FastAPI target with standard-library SQLite, strict Pydantic requests and a
mock-only SDK-shaped evaluator. Its application data/flags/reset are separate
from backend snapshots and recovery journals. `store.py` owns atomic banking
operations and invariant observation; `main.py` owns bounded local HTTP guards;
`demo.py` reproduces same-final-flags history divergence. BANK-HISTORY-001 is an
intentional persisted writer/schema compatibility defect. See
`sandbox-app/README.md` for contracts, limits and educational explanation.
This does not implement F10, real SDK evaluation or physical schema migration.
React + TypeScript + Vite frontend; FastAPI + Pydantic backend; HTTPX client; Python standard-library algorithms; SQLite history/journal; independent FastAPI demo target using Flagsmith Python SDK; Docker Compose proposed for reproducibility. The application stack, modular monolith and separate Bank Sandbox are approved; exact contracts and versions remain undefined. Pytest, Vitest and Ruff provide local quality checks; React Flow requires compatibility verification. Prefer lightweight dependencies, sequential runs and loopback-bound services. Verify Docker networking when containers need to communicate. No runtime LLM required.

Layers: API -> scenario validation -> safety guard -> planner -> runner -> Flagsmith adapter / target adapter -> assertions -> persistence -> reporting. Separate pure algorithms from side effects. UI never receives management credentials. CLI and MCP share application services, not duplicated engine logic. MCP read-only. Separate own control project from writable Bank Experiment Lab, reference environment and prior SDK Sandbox. Organization admin key is broad; project separation and app allowlist do not create credential-level isolation. Prefer dedicated disposable instance/organization and narrowly scoped keys where available. No production credentials.

Use Flagsmith boolean flags, remote config, multivariate flags, identities, traits, segments, segment overrides, percentage rollouts, environment management and remote/local evaluation where actual installed edition supports them. Pin tested versions rather than latest; record exact version before choosing pin. Dogfood own control flags for pairwise, minimizer, path discovery, consistency, identity testing, analytics, MCP and exports; remote config for budgets/timeouts subject to hard code limits. Never flag-gate security or restoration.

Proposed code layout: backend/app/{api,domain,algorithms,integrations,services,persistence}; frontend/src/{components,features,styles}; sandbox-app independent target; scenarios reusable fixtures; tests; scripts; infrastructure. Create detailed modules only as needed.

Implemented F05 pure algorithm: backend/app/state_generator.py uses frozen standard-library dataclasses, itertools.product and canonical SHA-256 fingerprints. It consumes selected numeric IDs rather than importing API/discovery models. No HTTP endpoint or side effects are part of this module. Future graph construction must consume validated generator outputs; manually constructed ConfigurationState objects are not an input-validation boundary. See ALGORITHMS.md for limits and empty-input semantics.

Implemented F06 pure graph core: graph_models.py defines internal graph/transition outputs; state_graph.py revalidates F05 plans, indexes Boolean encodings, creates directed one-flag neighbors and returns immutable adjacency maps. The planning router now exposes this core through /api/planning/graph. Future finite-valued neighbor logic can be separate from the graph representation; only Boolean construction is currently implemented. See ALGORITHMS.md for resource and retained-subset contracts.

Implemented F08 pure constraint library: constraint_models.py provides bounded Pydantic declarations; constraint_engine.py evaluates validated F05 configurations and retains all diagnostics. Feasible state IDs reuse the existing F06/F07 subset interface. The core uses no FastAPI, HTTPX, credentials or external services. The planning router now exposes /api/planning/constraints; no execution adapter is implied.

Implemented F09: sequence_models.py defines internal immutable candidate paths; sequence_generator.py validates canonical F06 graph inputs, checks factorial/length budgets, traverses lazy monotonic permutations and returns candidate/blocked counts. F08 feasible graph inputs require no duplicated constraint evaluation. These pure standard-library modules have no HTTP endpoint or execution side effects. F29–F32 safety/recovery are the next priority before F10 live execution.

Implemented F29 uses safety_models.py for immutable scope/grant/decision contracts, safety_policy.py for trusted classifications and allowlists, and safety_guard.py for fail-closed evaluation. It reuses F03 lookup and invokes F04 read compatibility internally, binding that probe to the selected settings/scope. No HTTP endpoint, public policy input, mutation adapter or active real-world allowlist exists. Future adapters must make guard checks mandatory at each mutation boundary; scope approval alone does not satisfy F30–F32 execution prerequisites.

Implemented F30: snapshot_models.py defines typed immutable internal records; snapshot_serialization.py validates canonical JSON/SHA-256; snapshot_store.py provides append-only application persistence through standard-library SQLite; integrations/snapshot_discovery.py reuses F01 HTTP and F02 upstream models to read selected defaults; snapshot_capture.py composes F03 registration, F04 fresh read context, F29 scope/instance types, capture and durable readback. No ORM/dependency, HTTP route, mutation, override capture or restoration added. Future journal writers must preserve snapshot immutability; SQLite triggers alone do not prevent external replacement.

Implemented F32: recovery_models.py binds experiments/intents to F29 scopes and F30 snapshots; recovery_events.py defines strict event shapes; recovery_state.py deterministically replays the finite-state history and expected-value chain; recovery_serialization.py validates canonical records; recovery_store.py shares the F30 SQLite database for atomic headers/events/heads/reservations. Journal append and restart discovery remain internal library methods, not routes or an executor. Live external recovery and trusted target identity rebinding remain unverified; F31 now provides tested adapter-driven orchestration.

Implemented F31 separates restoration_contracts.py (typed internal adapter boundary), restoration_state.py (restoration replay/verification/retry rules), restoration_planner.py (pure known-state differences) and restoration_service.py (authorization/journal/conditional adapter orchestration). Existing recovery events/reducer/store support restoring/restored states and verified reservation release while retaining old serialized event fields. Sidecar flock coordinates services without SQLite lock interference. In-memory adapters are test-only; no live Flagsmith mutation adapter or new dependency exists. F10 automatic invocation and restart target identity remain integration prerequisites.
