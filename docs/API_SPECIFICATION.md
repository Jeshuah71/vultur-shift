# API specification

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

## F05/F06 pure library capabilities

F05 BooleanStateSpace and F06 build_state_graph are tested pure Python library components, not HTTP routes. Graph outputs reuse state fingerprints and contain directed possible transitions with changed-flag/previous/new metadata. There is no state-generation/graph endpoint, graph visualization, transition execution or BFS path route implemented by these features. Future API adapters must preserve validation, case/node/edge limits and the distinction between possible and experimentally verified edges.

## F07 pure pairwise library

Pairwise selection and independent coverage verification are pure library capabilities; no HTTP endpoint is implemented. PairwiseResult contains selected F05 states, actual PairwiseCoverage metrics, algorithm label and optimality=not_proven. Reports distinguish exhaustive and feasible reduction baselines; no-pair percentage is None. Feasible subsets share the F06 ID interface. No configurations are executed and coverage does not imply passing tests or transition coverage.

## F08 pure constraint library

ConstraintSet and ConstraintEngine are accepted library capabilities, not HTTP endpoints. Evaluations retain satisfied/violated rule IDs and invalid configurations. ConstraintResult supplies feasible IDs and feasible/impossible pair sets for existing graph/pairwise functions. Future API serialization must sort unordered pair sets and preserve the distinction between rule validity and experimentally verified safety. No Flagsmith write permission is granted.

## F09 pure transition planning library

No transition-planning HTTP route is implemented. generate_transition_sequences takes a canonical F06 StateGraph and existing initial/target IDs, with bounded length/order budgets. SequenceGenerationResult reports sequences, candidate_order_count, blocked_order_count, sequence_count and generated/unchanged/no_monotonic_path status. CandidateSequence exposes initial ID, ordered transitions, state IDs, target ID, transition count, versioned fingerprint and fixed candidate status. Missing endpoints and invalid/insufficient budgets raise ValueError; no_monotonic_path describes the bounded monotonic search only. No execution authorization or Flagsmith mutation is involved.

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
