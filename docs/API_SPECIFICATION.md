# API specification

## Compatibility integration boundaries — release verified 2026-11-29

CompatibilityReport adds integration without changing existing capabilities or routes.
Frontend tolerates its absence from older backends. Fields and fixed values:

- authenticated_discovery: verified | partial | failed | untested (read probes only).
- controlled_execution: separate_opt_in_laboratory.
- typed_configuration: boolean_integer_string_null_controlled_only.
- sdk_read_only, identity_evaluation, segment_evaluation, multivariate_evaluation:
  unverified_for_selected_environment.
- atomic_write: no_verified_contract.
- trusted_target_identity: not_established_by_registration.
- restart_rebinding: not_automatically_authorized.
- live_restoration: unverified; ready_for_live_execution: false.

Compatibility reasons include response_too_large and unsupported_encoding. These are
redacted upstream-read failures; they do not expose body content or credentials.
No new live execution authorization or endpoint is introduced. See RELEASE_READINESS.md.

## Final integration additions — 2026-11-28

GET `/api/evidence/readiness` reports controlled mode, absence of live-write
approval/CAS verification, automatic rebinding disabled and installed SDK package
metadata only; it does not load settings/keys or contact Flagsmith.
GET `/api/evidence/artifacts?kind=remote_config&limit=20&after=UUID` lists IDs
and next_after using bounded keyset pagination. Kinds: replay, minimization,
release_plan, remote_config, consistency. Limit1–50; nil cursor rejected. Requires
trusted configured lab; private declarations and identity enrollment are never
indexed. Individual payload retrieval remains through existing typed endpoints.

POST `/api/experiments/remote-config` additionally supports fixed lab_switch
(Boolean) and nullable_policy (string/null) fixtures. Candidate kinds now include
boolean/null; null is an explicit value, not omitted input. Existing integer and
string contracts are unchanged. All actual mutations remain owned controlled
SQLite CAS with F29–F32; no live SDK or upstream override restoration is claimed.

## Consistency and scenario declaration APIs — verified 2026-11-28

All execution routes require the existing trusted opt-in controlled lab and
local Host/Origin guards. No arbitrary destinations, credentials, configuration
IDs/values or executable expressions can be selected.

| Method/path | Request/result |
|---|---|
| POST /api/consistency/experiments | ConsistencyRequest → persisted ConsistencyReport |
| GET /api/consistency/experiments/{report_id} | Revalidated immutable typed report |
| GET /api/consistency/experiments | limit1–50, optional after UUID → records,next_after |
| GET /api/scenarios/templates/{scenario_id} | One of two current fixed F13 declarations |
| POST /api/scenarios/validate | Same F13 ScenarioDefinition → valid/authorized/experimentally_safe summary |
| POST /api/scenarios/run | Exact current server fixture declaration → ExperimentRecord |

Consistency request example:
`{"feature":"credit_limit","timeout_ms":500,"poll_ms":10,"max_polls":64,"instances":[{"name":"uncached","ttl_ms":0},{"name":"cached","ttl_ms":80}]}`.
Feature allowlist:credit_limit,policy_label,lab_switch.2–4 unique named instances,
TTL0–1000ms, timeout20–2000ms, poll5–100ms no greater than timeout,2–64 rounds.
4KiB streamed request cap/5s receive deadline. Report contains real acknowledgement
elapsed time, baseline/expected typed configuration, control outcome/code, safe
per-instance raw fixture values, first expected times, stale/unavailable/late read
counts, bounded timeline/windows, censoring, recovery and explicit controlled mode.
Late observations retain values but cannot establish timely convergence. Instance
sampling is sequential; timeout/cleanup are cooperative, not hard real time.

Scenario requests:64KiB streamed/5s; same strict F13 models, no HTTP YAML/file
paths. Validation checks current registration, continuity and references but
returns authorized:false and experimentally_safe:false. Execution accepts only
exact current Bank fixtures; arbitrary valid declarations still cannot execute.
YAML CLI parsing is documented separately. Existing ExperimentRecord persistence
and historical reads remain backwards compatible.

Closed errors:422 malformed/unsupported input,413 size limit,403 local origin,
404 missing report/template,409 busy,503 disabled/unavailable/corrupt evidence.
OpenAPI has nested request/response schemas. Details and reproducible evidence:
[DISTRIBUTED_CONSISTENCY.md](DISTRIBUTED_CONSISTENCY.md),
[DEVELOPER_ECOSYSTEM.md](DEVELOPER_ECOSYSTEM.md).

## Fault intelligence and release APIs — verified 2026-11-28

Implemented in `intelligence_router.py`; same trusted disabled-by-default local
lab and local-write guards as the controlled experiment endpoints. No arbitrary
destination, executable expression or public scenario upload. Existing original
execution endpoint still accepts only the two fixed Bank fixtures; derived
replay/reduction/path declarations are internal trusted constructions.

All paths below begin `/api/experiments`:

| Method/path | Request / result |
|---|---|
| GET /{experiment_id}/fingerprint | Stable safe FailureFingerprint |
| POST /failures/group | `{experiment_ids:[UUID,...]}` → context-separated FailureGroups |
| POST /diff | `{left_id:UUID,right_id:UUID}` → ExperimentDiff |
| POST /{experiment_id}/replay | `{}` → persisted ReplayReport with new child identity/provenance |
| GET /replays/{identifier} | Persisted ReplayReport |
| POST /{experiment_id}/minimize | `{max_attempts:12,max_seconds:30}` → MinimizationReport |
| GET /minimizations/{identifier} | Persisted MinimizationReport |
| POST /release-plans or /shortest-path | `{experiment_ids:[UUID,...],initial_state_id:string,target_state_id:string}` → ReleasePath |
| GET /release-plans/{identifier} | Persisted ReleasePath |
| POST /release-plans/{identifier}/validate | `{}` → fresh complete-path result or explicit refusal/unresolved result |
| GET /release-plans/{identifier}/risk | PathRiskIndicators including conflicting/uncertain evidence |
| GET /release-plans/{identifier}/export?format=json | Passive attachment; `json` or `markdown` only |
| POST /remote-config | `{feature:"credit_limit",candidates:[{kind:"integer",value:2000}]}` → controlled RemoteConfigReport |
| GET /remote-config/{identifier} | Persisted safe RemoteConfigReport |
| POST /remote-config/diff | `{left_id:UUID,right_id:UUID,left_case:0,right_case:0}` → redacted RemoteReportDiff |

Requests are closed strict schemas, streamed4KiB/5s, evidence selection1–50 UUIDs.
Reduction max16 executions/60s cooperative admission; scalar candidates1–8,
fixed `credit_limit` integer or `policy_label` string definitions only. Case
indices0–7. Scalar mode has no SDK/identity/segment/multivariate support.
Validation never silently rewrites an interleaved workload. Unknown target
rebinding, missing manifests and fabricated child evidence cannot authorize
replay or establish a validated path. Risk retains failed-source observations.
Exports include explicit environment and recovery prerequisites, never execute.

Error responses use fixed redacted codes (including409 context/busy conflicts,
404 missing artifacts,422 invalid declarations,503 unavailable/corrupt execution
infrastructure); shared streamed-parser and disabled-lab guards retain their
existing codes. Full typed response/OpenAPI schemas are provided by the models.
See [FAULT_INTELLIGENCE.md](FAULT_INTELLIGENCE.md) for validation and limitations.

## Controlled experiment APIs — independently reviewed 2026-11-28

Implemented in experiment_router.py and registered in main.py. Disabled until
trusted local setup installs ControlledExperimentLab on app.state with the same
registry. Only bank-schema-first/bank-engine-first fixtures execute, using owned
temporary/private Bank databases and real in-process ASGI, never live Flagsmith.
Detailed request/response/error contracts and startup commands:
[EXPERIMENT_EXECUTION.md](EXPERIMENT_EXECUTION.md).

| Method/path | Implemented capability |
|---|---|
| GET /api/experiments/capabilities | Explicit controlled mode, enabled state, fixed scenarios, no live writes |
| POST /api/experiments | Run one fixed scenario; safe ExperimentRecord with execution/recovery/reset separated |
| GET /api/experiments | Persistent UUID-keyset history, limit 1..50 |
| GET /api/experiments/{experiment_id} | Revalidated immutable result |
| POST /api/experiments/compare | Match recorded IDs and persist ComparisonResult |
| GET /api/experiments/comparisons/{comparison_id} | Retrieve/recompute validated comparison |
| POST /api/experiments/coverage | Canonical graph denominator and actual evidence sets for 1..50 IDs |

POST bodies cap 4096 actual streamed bytes, five-second receive deadline, strict
known fields/types. Local Host/Origin and duplicate-header guards apply; no
arbitrary destinations, scenarios, policies, credentials, adapters or paths.
Unconfigured=503, busy=409, malformed=422, missing record=404. HTTP 200 can report
execution=failed/invariant_failed. Experiment records exclude raw documents,
headers, request keys and expected assertion values. Mode remains controlled,
live_integration=unverified. Identity cohort metadata/definition fingerprints can
be compared by the library; actual execution remains environment-only.

Run deadline is cooperative 60 seconds; cancellation drain is 15 seconds, not a
guarantee of handler completion. Uncertain mutating requests require manual
recovery with reservation retained. SQLite/F31 recovery have their own bounds.
Atomic allocation quota: 64 owned Bank instances per trusted directory; history
caps 1024 records/comparisons, 256 KiB each. No automatic evidence deletion.
No API recovery/replay/minimize/live Management mutation route is implemented.

## Implemented Planning API — independently reviewed 2026-11-28

All five POST routes reuse F05–F09 algorithms through planning_router.py. They
perform no target requests, Flagsmith reads/writes or experiment execution.
Require application/json. Requests forbid unknown fields and use strict types.
Selected flag_ids are unique positive integers at most 9007199254740991
(JavaScript's maximum safe integer); up to ten flags and 1024 exhaustive cases.
Input order is canonicalized by the domain algorithms.

| POST path | Additional declaration | Response |
|---|---|---|
| /api/planning/states | max_cases | flag_ids, state_count, states with state_id/assignments |
| /api/planning/graph | max_cases, max_nodes, max_edges, optional constraints | flag_ids, node_count/edge_count, nodes, edges with status=possible |
| /api/planning/pairwise | max_cases, max_selected_states, optional constraints | selected_states, independent coverage, deterministic_greedy_set_cover, optimality=not_proven |
| /api/planning/constraints | max_cases, optional constraints | all state evaluations, feasible/rejected counts, feasible IDs and feasible/impossible pairs |
| /api/planning/sequences | graph fields plus initial_state_id, target_state_id, max_sequence_length, max_candidate_orders | sequences with status=candidate, order/blocked counts, generated/unchanged/no_monotonic_path |

Constraints reuse ConstraintSet: rules contain unique rule_id, kind=forbid and
bounded conditions of flag_id/value. At most 32 rules, ten conditions per rule;
referenced flags must belong to the selected space. Nested domain schemas retain
signed64 ID bounds, but an unsafe/unselected nested ID cannot produce a successful
planning response. No executable expressions are accepted.

The states body cap is 4096 bytes; all other planning routes use 32768 bytes.
Actual chunks are checked before extending the retained body. Body reception has
a five-second cooperative deadline, independent of declared Content-Length.
This does not bound parsing, thread-pool queuing/computation or serialization.
No dedicated concurrent-request admission limit exists. Intended scope is local
learning, not hardened public service availability.

Graph limits: 1024 nodes/10240 directed edges; caller budgets may be lower.
Candidate limits: ten changes and 1024 proposed monotonic orders, including
blocked orders. Six differing flags yield 720 orders; seven reject before
permutation enumeration even if constraints would block many. Present blocked
endpoints return no_monotonic_path; infeasible/missing endpoints reject. Identical
endpoints produce one empty candidate. Contradictory constraints can yield no
feasible states; pairwise coverage_percentage is null when no pairs are required.

Fixed errors: 415/json_required, 413/request_too_large, 408/request_timeout,
400/request_disconnected, 422/invalid_request (JSON/schema), and
422/invalid_planning_request (domain/budget). Errors never echo rejected data.
OpenAPI documents request and response models; current nested request references
resolve. All five endpoints have in-process coverage (56 methods), independent
QA and additional non-persisted stream/schema/consistency probes. No live
listener or frontend execution was tested by this backend review.
Feasibility, mathematical pairwise coverage, possible edges and candidate paths
are not observed transitions, passed experiments or safety authorization.

## F15 implemented invariant library (no HTTP endpoint)

`evaluate_scenario_invariants(declaration, *, evidence, baseline_evidence=None)`
returns a tuple of InvariantEvaluationResult in declaration order. Evidence maps
declared operation IDs to private InvariantOperationEvidence records (maximum32);
sequence slot zero is baseline, program index i uses i+1 including configuration
steps. `baseline_observation_operation(scenario)` builds the canonical GET
declaration without executing it. Exact operation/target/context/slot binding and
recomputed F14 assertions reject inconsistent evidence. Malformed declarations
or evidence mappings raise validation errors; unavailable business evidence
produces structured unevaluable results, never passed.

Bank declarations dispatch balance conservation, ledger conservation, cache
agreement, nonnegative balances, baseline-to-ledger reconciliation, posting
completeness and retry idempotency. Independent integer calculations ignore
target consistency claims. Baseline verification is required for reconciliation;
failed current response assertions do not erase otherwise usable business facts.
Passed/violated/unevaluable outcomes contain stable identifiers, bounded counts
and fixed codes without raw records or request keys. Generic arithmetic and
result libraries remain application-independent; Bank adapters are explicit.

Internal decoded documents must come from bounded trusted F14 capture. Metadata
does not authenticate fabricated evidence or prove reset/chronology. Controlled
cohort labels are bound and returned; an environment baseline is rejected for
cohort reconciliation. No live SDK cohort evaluation, public F15 endpoint or
full experiment orchestration is implemented. ASGI Bank histories are verified
with mock flags and separate temporary SQLite files; F29–F32 runner wiring is
future work. See STATUS.md for scoped acceptance and QA evidence.

## F14 implemented HTTP assertion library (no public endpoint)

HttpAssertionEngine(registry, transport=optional_trusted_async_transport) exposes
`await execute(operation, target, require_json=False)`. Inputs reuse F13
HttpOperation and ScenarioTarget. Current registry binding, safe routes and
numeric loopback connection origins are revalidated before dispatch. Identity
contexts, ordinary reset and /flags operations are rejected before sending.

Returns internal HttpAssertionExecution: .result is a bounded
HttpOperationResult; .document/.document_available provide private decoded
evidence for later F15. Never serialize the entire execution record in an API
or log. A root JSON null is available evidence, distinct from no decoded data.
Status-only assertions can evaluate non-JSON bodies; JSON assertions or
require_json=True enforce bounded strict decoding. F14 evaluates response
assertions, not declared business invariants.

Result statuses: completed, assertion_failed, safety_rejected, timeout,
transport_error, invalid_response, with stable code and request_outcome
not_sent/response_received/unknown. Received responses do not establish business
success. Transport failures remain unknown even with known HTTP status; no
automatic retries. Cancellation propagates for future orchestration/recovery.
duration_seconds measures monotonic total operation elapsed time. Status
assertions must agree with the enclosing HTTP status. Actual strings are
redacted to summaries; expected values are retained internal scenario data.

No arbitrary headers/URLs, environment proxies, redirects or compressed bodies
are accepted. Per-operation transport ownership closes injected transports;
default network transports are constructed per execution. Tests used mocked
streams and Bank ASGI handlers only. No API route, live listener or Flagsmith
mutation is verified; exact bounds and limitations are in STATUS.md.

## F13 implemented scenario library (no HTTP endpoint)

ScenarioDefinition uses schema_version="scenario-v1" and composes target,
baseline, identities, program and invariant declarations. JSON parsing uses
model_validate_json; internal Python input uses strict typed values, including
UUID objects. Future YAML adapters must use an explicit validated serialization
boundary; no YAML loader is supplied. All future external entry points must
bound raw content before parsing and return redacted errors.

validate_scenario(declaration, registry) revalidates the complete model and
returns ScenarioValidationResult with scenario, configuration_sequence and
final_configuration. Results are planning data, not execution tokens. Scenario
input contains no credentials, safety policies or authorization results.
Configuration and HTTP steps use kind tags; HTTP steps declare status/exact
scalar JSON assertions and optional identity evaluation references. Invariants
declare bank consistency or idempotency checks without evaluating them.

The trusted server-side initial workload policy allows GET /health, POST
/transactions, POST /settle and GET of the registered observation path. Ordinary
HTTP steps cannot call the reset path or /flags. Baseline reset/observation
contracts come from an exactly matching F03 registration. No availability probe,
reset, SDK evaluation or mutation occurs during validation.

build_bank_scenarios(target, flag_ids) returns two reusable declarations from
explicit synthetic/verified IDs; callers must separately validate registry
binding. Library tests establish matched declarations, not executed outcomes.
POST /api/scenarios/validate remains proposed, not implemented. No F14/F15/F10
execution capability is implied. Exact budgets and limitations are in STATUS.md.

## Implemented independent Bank Sandbox (mock mode)

`sandbox-app/bank_sandbox/main.py` serves port 8003 separately from the backend.
GET `/health`, GET `/observe`, POST `/reset`, POST `/flags`, POST `/transactions`
and POST `/settle` are implemented and tested in-process. Exact request shapes,
guard/error semantics, flag behaviors and reset scope are documented in
`sandbox-app/README.md`. F03's allowed target can now describe the real reset and
observation route implementations; no live listener/registration or F10 executor
integration is implied. `/flags` changes SQLite mock values only. `/reset`
returns a deterministic application baseline including all-false mock flags,
not restored Flagsmith configuration. Observations explicitly report mock mode,
the intentional defect and business consistency checks.

## Route catalog (/health, /api/connection, F02 discovery and F03 target registration implemented)
GET /health; GET /api/connection; GET /api/projects; GET /api/environments; GET /api/features; POST /api/scenarios/validate; POST /api/experiments/plan; POST /api/experiments; GET /api/experiments; GET /api/experiments/{id}; POST /api/experiments/{id}/replay; POST /api/experiments/{id}/minimize; POST /api/experiments/{id}/recover; GET /api/experiments/{id}/export. Use typed models and explicit run IDs/status. Never expose SDK or management keys. Local-only service initially; protect mutation endpoints, reject concurrent experiments and unknown environments. Proposed routes may change via recorded decision.
Flagsmith external endpoints: GET /api/v1/projects/ verified in learning sandbox; SDK read flags and remote integer verified. Installed discovery schema and human-run local project/environment/feature-context reads verified as documented below; writes and other management operations remain unverified. Consult actual local API schema and official docs; no guessed PATCH payloads. Demo target contract: reset synthetic ledger, observe effective flags/identity, perform deterministic operation, inspect ledger invariants. Define exact schema before implementation.

## Implemented and tested in-process

GET /health is defined in backend/app/main.py and returns HTTP 200 with {"status": "ok"}. It reports process liveness only, not Flagsmith connectivity, and remains available with invalid Flagsmith settings.

GET /api/connection loads validated server-side settings and invokes the read-only adapter. A completed diagnostic returns HTTP 200 with connected (boolean) and code (string), including failed diagnostics. Invalid configuration returns HTTP 503 with {"detail": "invalid_configuration"}. Missing credentials prevent an outbound request. Credentials, upstream bodies and raw exceptions are never part of the response. Connection success currently requires HTTP 200 with an array of JSON objects from the previously observed projects endpoint; this is a deliberately limited sample contract, not environment discovery or a compatibility guarantee.

Both routes have in-process regression tests. The human reported a successful live local adapter check (connected=True, code=connected); the HTTP route is verified in-process, not end-to-end against live Flagsmith. The three discovery routes below are now implemented; experiment routes remain proposed.

Human-reported learning-sandbox evidence: GET /api/v1/projects/ used Authorization: Api-Key and returned a JSON array including Sandbox (project ID 1, organisation ID 1). This is an observed sample, not a complete versioned schema or a guarantee about pagination. Subsequent human-run F02 verification confirmed environment and feature-context reads; writes remain unverified.

Current connector limits: HTTPX timeout is per network phase/inactivity, not an overall deadline. Responses are buffered with no explicit size cap. These limits are acceptable only for the current small local diagnostic, not a claimed general resource guarantee.

## F02 installed-schema verification (read-only)

Source: unauthenticated local Swagger UI at http://localhost:8000/api/v1/docs/ and its declared schema http://localhost:8000/api/v1/swagger.json. OpenAPI 3.1.0; API version v1, exact application release unverified. Schema fingerprint recorded in STATUS.md.

| GET path | Query | Declared response |
|---|---|---|
| /api/v1/projects/ | None | Array of ProjectList |
| /api/v1/environments/ | project (integer), page (integer) | PaginatedEnvironmentSerializerWithMetadataList: count, results, next, previous |
| /api/v1/projects/{project_pk}/features/ | environment (integer), page (integer); optional page_size | PaginatedListFeatureList with environment_feature_state |

Project fields include id/name/organisation; environment fields include id/name/project/api_key. The latter is upstream-only and must never be returned to clients or logs. Contextual feature state includes enabled and feature_state_value; do not expose raw upstream objects. Remote configuration values may themselves be sensitive and need explicit presentation policy. Pagination links must not be blindly followed. The human subsequently verified authenticated discovery reads through the implemented routes; no writes performed. See F02 live acceptance below.

## F02 implemented routes

- GET /api/projects: safe array with id/name/organisation.
- GET /api/environments?project_id={positive_integer}&page={positive_integer}: count/page/has_next/results, with environment id/name/project only; page defaults to 1.
- GET /api/features?project_id={positive_integer}&environment_id={positive_integer}&page={positive_integer}: count/page/has_next/results with feature id/name/project/state_available/enabled/value_type. Raw configuration values are not returned. State unavailable is distinct from disabled; a present null value is labeled null.

Each paginated call fetches one upstream page and does not follow next URLs. Invalid query parameters return 422; invalid configuration returns 503/invalid_configuration. Discovery integration errors return fixed detail codes: missing_credentials and rate_limited -> 503, timeout -> 504, invalid direct-call IDs/page -> 400, remaining integration failures -> 502. F01 /api/connection retains its diagnostic connected/code semantics.

Routes, adapters, redaction and failure mapping have synthetic/mocked regression coverage. Independent QA passed and the human reported successful live discovery in Sandbox/Development. A feature-context request describes environment defaults, not evaluated identity/segment/multivariate assignment outcomes.

## F02 live acceptance

Human-reported route-to-live-Flagsmith verification listed Sandbox project 1, its Development/Production environment metadata, and two available feature states for selected Development environment 1: dark_mode enabled with null value type, and max_login_attempts enabled with integer value type. Both paginated results had has_next False. Public summaries contained no management keys, environment keys, upstream URLs or raw remote values. No write operations or Production feature-state reads were requested by the verification script. Acceptance applies to this local setup; other evaluated cohorts/variants are not implied.

## F03 target registration — accepted as process-local metadata

- POST /api/targets accepts name, allowlisted base_url, reset {path, method: POST} and observation {path, method: GET}. Methods default to their fixed values. Returns HTTP 200 with {id: UUID, registration: declaration}; identical repeats return the same ID. Changed declaration for the same origin returns 409/target_conflict.
- GET /api/targets returns the process-local registration list.
- GET /api/targets/{UUID} returns a registration or 404/target_not_found.

Only http://127.0.0.1:8003 and http://localhost:8003 are accepted origins, with one optional trailing slash normalized away. Paths are plain slash-separated alphanumeric/underscore/hyphen segments. Other destinations, credential/authorization fields, query/fragment data and path escapes are rejected. POST requires application/json (otherwise 415/json_required), and rejects non-allowlisted browser Origin headers (403/unapproved_origin). No-Origin non-browser clients are permitted. These guards are not authentication or authorization to execute operations.

Request validation errors across the app now return HTTP 422 with fixed {"detail": "invalid_request"}; rejected inputs are not echoed. Target routes do not depend on Flagsmith configuration, read credentials, send HTTP, verify target availability, execute reset/observation contracts or authorize feature-flag mutations. Registry is in-memory, one declaration per approved origin; restart clears it. /reset and /observe are example declared target paths, not verified running endpoints. Regression suite is 58 passing tests; independent QA passed and recommended acceptance. No live target call is implied or required for this metadata-only feature.

## F04 compatibility — accepted for local read-only reporting

GET /api/compatibility?project_id={positive_integer}&environment_id={positive_integer}&target_id={optional_UUID} reuses validated settings, the shared connector/discovery services and the process-local target registry. Returns a CompatibilityReport with scope=read_only_discovery, selected IDs, read_status, version and eight capability results. Each result has capability/status/reason with closed vocabularies; raw upstream errors, values and credentials are excluded.

Read probes: connection, projects_read, environments_read, feature_states_read. At most four sequential GETs; discovery uses page 1 only. Dependent probes require the prior selected context to be observed. Empty/unavailable state evidence remains untested, not unsupported. read_status=verified/partial/failed summarizes those reads only, independently of local registration status. target_registration verifies only an existing declaration. configuration_write, target_observation and target_reset stay untested; no target endpoint is contacted.

Version stays {value: null, status: untested, reason: no_verified_version_contract}; the installed schema's v1 is not treated as an application release. Unsupported status is representable but is not inferred without definitive evidence. HTTP 200 is diagnostic completion, not global compatibility or write permission. Query/configuration failures retain fixed redacted 422/503 handling. All 76 regression tests and Ruff pass; independent QA recommends acceptance and the human reported a successful live Sandbox/Development check. Version remains unknown and writes/target execution untested; diagnostic acceptance does not imply those capabilities.

## F05/F06 core library capabilities (also exposed by Planning API above)

F05 BooleanStateSpace and F06 build_state_graph are pure Python core components. The Planning API now exposes state and graph generation. Graph outputs reuse state fingerprints and contain directed possible transitions with changed-flag/previous/new metadata. No transition execution or BFS path route is implemented. API adapters preserve validation, case/node/edge limits and possible-versus-observed distinctions.

## F07 pure pairwise library

Pairwise selection and independent coverage verification are pure core capabilities, now exposed through /api/planning/pairwise. PairwiseResult contains selected F05 states, PairwiseCoverage metrics, algorithm label and optimality=not_proven. Reports distinguish exhaustive and feasible reduction baselines; no-pair percentage is None. Feasible subsets share the F06 ID interface. No configurations are executed and coverage does not imply passing tests or transition coverage.

## F08 pure constraint library

ConstraintSet and ConstraintEngine are accepted core capabilities, now exposed through /api/planning/constraints. Evaluations retain satisfied/violated rule IDs and invalid configurations. ConstraintResult supplies feasible IDs and feasible/impossible pair sets for graph/pairwise functions. API serialization sorts unordered pair sets and preserves rule-validity-versus-observed-safety distinctions. No Flagsmith write permission is granted.

## F09 pure transition planning library

POST /api/planning/sequences now adapts generate_transition_sequences over canonical F06 graphs and initial/target IDs, with bounded length/order budgets. SequenceGenerationResult reports sequences, candidate_order_count, blocked_order_count, sequence_count and generated/unchanged/no_monotonic_path status. CandidateSequence exposes initial ID, ordered transitions, state IDs, target ID, transition count, versioned fingerprint and candidate status. Missing endpoints and invalid/insufficient budgets raise ValueError; no_monotonic_path describes the bounded monotonic search only. No execution authorization or Flagsmith mutation is involved.

## F29 scoped safety library

No safety-policy/grant HTTP route is implemented. EnvironmentSafetyGuard.check(settings, scope, target_id) returns SafetyDecision with a fixed reason; its allowed property is true only for scope_authorized. model_dump returns reason only. Requests never define policy, classify their own environment, select the server clock or submit a compatibility report to this method. The guard obtains fresh F04 evidence internally after policy authorization. It can perform read-only probes for an eligible scope; all tests block real HTTP. No mutation permission is inferred from reads, no execution token is issued and no flags are modified.

## F30 internal snapshot library

No snapshot HTTP route is implemented. SnapshotCaptureService takes a server-owned store, registry and InstanceBinding; capture(settings, scope, target_id, feature_ids) obtains fresh F04 read evidence, reads selected STANDARD defaults via the existing feature endpoint and atomically stores a ConfigurationSnapshot. It returns internal recovery data containing original values; never expose this model publicly. SnapshotStore.get requires expected scope and target, verifies canonical content/checksum and rejects mismatch. Snapshot creation does not require or create a mutation grant.

Installed unauthenticated schema rechecked for F30: fingerprint d53ec32a86840b35b49c009007df85068f3e3a1b6c25198d6413db105fa5c8ae. ListFeature.type declares STANDARD/MULTIVARIATE; FeatureStateSerializerSmall declares id, enabled, feature_state_value (string/integer/Boolean/null), environment, identity and feature_segment. Capture requires explicit scope fields and state ID; missing required recovery data fails closed. This schema observation is not a live authenticated capture result or a verified restoration API contract.

## F32 internal recovery journal

No recovery HTTP endpoint is implemented. RecoveryJournalStore.create(header, prepared_event_id) atomically creates the initial history and environment reservation; duplicate experiment IDs reject without changes. get requires expected scope/target and validates canonical records, snapshot binding, chain/head completeness, lifecycle and reservation. append assigns UTC time/position, requires expected_last_position for new submissions and replays before commit. Same event ID and semantic content returns the original event even after later progress; conflicting content or cross-experiment event-ID reuse fails.

list_unfinished uses ordered UUID keyset pagination, scanning at most 50 records per page. Cancelled journals are omitted; an empty page can still have next_after, which must be followed until None. Prepared and dirty/manual-required histories remain visible. Results are internal metadata and do not authorize execution or certify external outcomes. F31 adds restoration-specific events, including restoration_verified, and adapter-driven orchestration; no live Flagsmith restoration call is implemented.

## F31 adapter-driven restoration library

No restoration HTTP endpoint or Flagsmith mutation endpoint is implemented. RestorationService.restore(settings, experiment_id, scope=..., target_id=...) returns an internal RestorationResult: verified/blocked/manual_required/incomplete with a fixed service reason. application_reset is not_performed and live_integration is unverified. Verification means fresh matching observations from the injected adapter, not a claim that live Flagsmith was tested.

The trusted adapter must implement fresh typed read and atomic compare_and_set with explicit expected/desired field values. Acknowledgment is never sufficient for verification. Journal vocabulary adds restoration_started/intended/attempted/confirmed/unknown/reconciled/verified without changing stored event fields; final observed_digest is the canonical complete configuration fingerprint. Retries require read reconciliation and a durable two-attempt cap. Restored histories are terminal and excluded from unfinished discovery; repeated service calls recheck current data without new writes.

These are internal Python contracts, not invented upstream API schemas. Actual Flagsmith mutation/conditional-update semantics and trusted target identity recovery require verification before any live adapter or runner use.

## Management read resource hardening — final integration

Existing connection/discovery payload shapes are unchanged. Shared upstream
reads now accumulate at most2MiB from streamed responses, request identity
encoding, reject unexpected compressed encodings and check a cooperative
monotonic deadline in addition to socket timeouts. New fixed upstream errors
response_too_large/unsupported_encoding map through the existing redacted502
handling. This is not a hard wall-clock interruption for blocking synchronous
I/O. No credential-backed live calls were rerun for this change.
