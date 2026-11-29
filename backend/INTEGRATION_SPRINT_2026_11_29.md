# Final backend integration sprint — 2026-11-29

This is an additive backend handoff. Shared status/API documents are intentionally
left for coordination after the concurrent frontend sprint; README, LICENSE,
.gitignore, examples, scripts and frontend changes were preserved.

## Acceptance and evidence boundaries

The catalog still records35/40. The human reports frontend verification supporting
proposed38/40; that frontend acceptance is not independently re-reviewed here.
This backend sprint does not add an accepted feature: F10/F16 remain unchecked.
All40 original targets and criteria remain intact.

| Requirement | Actual outcome |
|---|---|
| F10 controlled sequencing/F29–F32 | Implemented; full regressions and fresh demonstration pass |
| F10 live Management API/CAS/restoration | Blocked by missing verified atomic precondition contract and live-write authorization |
| Trusted restart binding | Passive catalog/witness groundwork exists; automatic rebinding still disabled |
| F16 controlled Boolean/integer/string/null | Implemented; actual observation/restoration regression passes |
| Actual Python SDK semantics | Newly verified offline using installed SDK6.7.0/engine11.1.2 |
| SDK identities/traits/segments/multivariate | Actual offline SDK evaluation verified with synthetic environment documents |
| Authenticated live SDK cohorts/allocations | Unverified; no credential access or live requests performed |
| Upstream override/allocation restoration | Unsupported/unverified; existing snapshots cover selected standard defaults |
| External assistant interoperability | Unverified; existing local MCP stdio tests/demo pass |

Offline means the real installed SDK/engine evaluates synthetic documents. It is
stronger evidence than an SDK-shaped mock, but is not evidence about any live
Flagsmith project's fixtures, allocations, identity state or propagation.

## Installed contracts investigated

Docker image48905c664152 labels were rechecked: Flagsmith2.295.2,
revision5369ece3ff3aefbd021d2496f82a7ce0e9cd04d6, ARM64. Installed source was
read as text without importing application settings or accessing databases:

- /app/features/views.py:810–849: fetch/validate/save ordinary partial update;
  PATCH delegates to that implementation. No expected-state precondition there.
- /app/features/serializers.py:674–687: version/created_at/updated_at/status are
  read-only, not mutation compare-and-set tokens.
- /app/features/versioning/views.py:181–188: selected version publish validates
  and saves; it does not establish expected-live-version CAS.
- Targeted source searches found no If-Match/ETag/expected_version handling in
  those files. This does not prove the global absence of every possible API,
  but establishes no supported atomic mutation guarantee suitable for F31.

A version label, timestamp, local lock or GET/PATCH/GET cannot satisfy F31.
No Flagsmith write adapter was fabricated. No PostgreSQL bypass, Docker changes,
production/reference access or existing Sandbox mutation occurred. Trusted
registration remains metadata rather than authorization; external writers and
restart incarnation changes cannot be ignored. A disposable instance contains
experiments but does not supply CAS by itself.

Source reference: [installed server revision](https://github.com/Flagsmith/flagsmith/tree/5369ece3ff3aefbd021d2496f82a7ce0e9cd04d6/api).

The SDK is installed in the separate sibling sandbox environment, not backend:
`../sandbox/.venv/lib/python3.13/site-packages/flagsmith/`.
Metadata independently confirms Flagsmith6.7.0 and flagsmith-flag-engine11.1.2.
No installation, path injection into the backend runtime or environment/key
loading was needed. Backend still reports its own missing SDK dependency rather
than pretending the sibling installation is a configured backend client.

Inspected flagsmith.py/offline_handlers.py/local_evaluation.py/mappers.py and
api/types.py establish:

- Offline mode accepts an offline handler without a key/session or polling.
- Environment results and identity evaluation use the actual local engine.
- Segment membership is available through get_identity_segments with local
  evaluation context; remote-only clients reject that operation.
- Remote environment evaluation uses GET on each call; no implicit remote
  caching was assumed. Local evaluation may poll/reload separately.
- Remote identity evaluation uses POST, including transient=True.
- Default API failures propagate without a configured fallback; an offline
  handler/default handler can change error semantics and must not be silently
  added to live experiments.
- SDK supports a float as well as Boolean/integer/string/null in the tested
  fixture. Vultur snapshots still reject floats; no silent conversion was added.

Official references: [SDK behavior/configuration](https://docs.flagsmith.com/integrating-with-flagsmith/sdks/server-side),
[Python SDK repository](https://github.com/Flagsmith/flagsmith-python-client).

## Important identity safety finding

HTTP GET alone does not prove read-only behavior. Installed
/app/environments/identities/views.py:177–188 takes a transient branch only when
requested; its default GET otherwise calls get_or_create_for_sdk. Therefore an
unqualified identity GET can persist an identity.

SDK6.7.0 accepts transient=True on get_identity_flags, but sends POST.
Installed /app/environments/sdk/serializers.py:140–175 distinguishes transient
from persisted requests. Its transient branch uses
get_identified_transient_identity_and_traits; /app/environments/sdk/services.py:37–60
marks incoming traits transient, reads existing identity state if present or
generates traits with persist=False for a new in-memory identity.
This is source-level evidence of intended non-persistence, not a live
non-persistence/side-effect verification. Existing stored traits can influence
that evaluation. No live identity request was made or treated as authorized.

Any future live verifier must use an explicitly approved environment and a
verified non-persisting contract, with bounded transport, no proxies/redirects,
analytics/events disabled, no retries/fallback masking and redacted errors.
Do not infer safe identity probing from an HTTP verb or a connected badge.

## Implementation changes

1. `app/sdk_contract_probe.py`: optional, standard-library-only entry point that
   invokes the real SDK in an SDK-equipped interpreter. Fixed synthetic document
   only; sockets/background threads blocked; no external file/URL/key input.
   Redacted fingerprints, version metadata and passed/failed checks are output.
   A missing SDK returns explicit dependency-unavailable JSON and exit4; failures
   return exit1. It does not install dependencies or fall back to fake values.
2. `sdk_contract_tests/test_sdk_contract.py`:9 real SDK tests, isolated from the
   backend suite because the environments deliberately have different packages.
   All network/session requests and background threads are blocked. Remote GET/
   POST/error contracts are mocked without sending requests; offline evaluations
   execute the actual engine.
3. `app/compatibility_models.py` / `app/compatibility.py`: additive typed
   integration boundaries; preserve the original eight capability entries and
   version contract. Bounded-read errors retain exact allowlisted reason codes.
4. `tests/test_integration_boundaries.py`:7 backend regressions proving successful
   mocked discovery still cannot enable live execution, missing credentials cause
   no requests, error redaction is closed and the HTTP addition is compatible.

## API addition for frontend coordination

GET /api/compatibility keeps every existing request parameter and response field.
Only a new `integration` response object is added:

```json
{
  "authenticated_discovery": "verified",
  "controlled_execution": "separate_opt_in_laboratory",
  "typed_configuration": "boolean_integer_string_null_controlled_only",
  "sdk_read_only": "unverified_for_selected_environment",
  "identity_evaluation": "unverified_for_selected_environment",
  "segment_evaluation": "unverified_for_selected_environment",
  "multivariate_evaluation": "unverified_for_selected_environment",
  "atomic_write": "no_verified_contract",
  "trusted_target_identity": "not_established_by_registration",
  "restart_rebinding": "not_automatically_authorized",
  "live_restoration": "unverified",
  "ready_for_live_execution": false
}
```

The sample authenticated_discovery value is set from the report's actual
read_status (verified/partial/failed/untested). It does not imply a new live
request was performed during this sprint; tests use mock transports. Controlled
read probes retain authenticated_discovery:untested by default so synthetic
reads are not labeled authenticated live discovery. No selected environment is
upgraded by an offline SDK test. No write permission can be supplied through
these literal fields. Frontend may ignore the additional object or render it;
it must not enable execution from discovery/registration alone.

`response_too_large` / `unsupported_encoding` are now precise allowlisted
compatibility failure reasons rather than generic unexpected_response. Existing
fields, eight capability names/statuses and HTTP error contracts are unchanged.
There are no new public mutation/evaluation endpoints.

## Reproduction and actual verification

From project root, using existing environments (no installs):

```sh
# Actual SDK offline probe; all10 checks must be true.
PYTHONPATH=backend ../sandbox/.venv/bin/python -B -m app.sdk_contract_probe
# Nine SDK tests, separate from backend counts.
PYTHONPATH=backend ../sandbox/.venv/bin/python -B -m unittest discover -s backend/sdk_contract_tests -q
# Backend and sandbox regression/quality commands.
sh scripts/local_quality_gate.sh
# Optional SDK tests are also linted explicitly.
backend/.venv/bin/python -B -m ruff check --no-cache backend/app backend/tests backend/sdk_contract_tests sandbox-app
# Fresh temporary complete workflow, never an existing evidence directory.
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.complete_demo
```

Actually performed:

- Final full backend:855 tests passed (848 baseline +7 new).
- Complete Bank Sandbox:32 tests passed.
- Separate real SDK contracts:9 passed; standalone probe10/10 checks passed.
- Independent narrow QA ran8 SDK tests and7 backend tests, and the standalone
  actual SDK probe. The additional SDK timeout test and float-value equality
  refinement were subsequently verified locally.
- Ruff passed including optional SDK tests. Backend-scoped diff check passed.
- Global git diff --check reports `.gitignore:42: new blank line at EOF` in an
  existing unrelated user modification. The final global recheck also reports a
  trailing blank line at frontend/src/features/experiments/ExperimentLabPage.tsx:27
  from the concurrent frontend work. Both were preserved. Consequently the
  portable quality script exits2 at its final diff check despite passing all
  suites/Ruff; a globally clean working-tree check is NOT claimed.
- Complete demo workflow_passed:true: schema-first passes, engine-first violates
  business invariants, both restore, replay/minimization reproduce, fresh path
  validates, consistency converges, five MCP tools succeed, gates0/1/4.
- MCP remains genuine read-only stdio over existing private SQLite; the five
  required tools have current regression and actual demo invocations. External
  assistant connection remains unverified. Example paths remain placeholders.

The ten real offline SDK checks cover exact typed values, separate enablement,
identity/trait-based segment selection, explicit segment membership, identity
specific overrides, multivariate selection, deterministic identity buckets,
missing flag exceptions, retained document snapshots and explicit reconstruction.
Remote request method and timeout/failure behavior are contract-tested with
mocks, not network observations. No real cache TTL/propagation claim follows from
an offline retained document.

## Security and remaining work

No credentials, personal identity data, real feature values, .env files or
existing experiment databases were read by the probe. Only synthetic data is
constructed. Source inspection did not import Django/settings or query Flagsmith
storage. No live mutations, Docker configuration changes, installations,
commits/pushes, frontend edits or destructive Git operations occurred.

Default SDK remote transport behavior is not the hardened Vultur transport:
future integration must explicitly review proxy inheritance, redirects, retry
policy, response bounds and errors. Existing Vultur CAS/journal/snapshot/
authorization/readback/recovery contracts were untouched. Successful enrollment
or SDK evaluation cannot become a write authorization. No automatic rebinding,
identity mutation, segment allocation edit or upstream restoration is enabled.

Next release verification:

1. Have the frontend owner consolidate F33–F35 acceptance evidence and the
   proposed38/40 total; do not count F10/F16 from these backend additions.
2. Merge this additive API contract/evidence into shared status/specification
   documents after the parallel frontend sprint. Preserve user README/LICENSE.
3. Resolve the unrelated .gitignore whitespace intentionally, then rerun the
   global diff/quality gate. Do not delete demonstration databases/evidence.
4. Select/explicitly approve a dedicated disposable live verification target;
   approve credential use in a server-owned verifier without exposing keys.
   No existing Sandbox project is implicitly selected or authorized.
5. Before live writes, establish a genuine supported atomic conditional API and
   independent target incarnation/rebinding contract. Approval alone cannot
   turn unconditional PATCH into CAS. Preserve manual recovery escalation.
6. For F16, approve backend SDK dependency integration if desired (no install is
   necessary for the existing offline probe), then verify authorized real
   environment values/cohorts/segments/multivariate definitions and restoration
   boundaries. Source-level transient support does not substitute for this proof.
