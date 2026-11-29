# Backend release readiness — 2026-11-28

## Codex interoperability update — 2026-11-29

Codex interoperability is **verified by user-observed testing with `codex --no-daemon`**. All five read-only tools were discovered and invoked: list_experiments, get_experiment_results, get_failed_transitions, get_failure_details and get_validated_paths. The client retrieved16 recorded experiments, the original failed banking experiment and three violated business checks, successful HTTP responses despite business failure, verified restoration and application reset, and one validated path (`complete_rerun_passed`) ordered **2 → 1 → 3 → 4 → 5 → 6**. Invalid tool arguments returned JSON-RPC **-32602**. This client verification used no direct SQLite queries or source inspection. Other external MCP clients remain unverified. Personal configuration is private and is not committed. All tools remain read-only; no execution, replay or recovery mutations are exposed.

Earlier verification statements below describe their historical checkpoint.

## Consolidated release QA — 2026-11-29

Superseding consolidated release checkpoint:38/40 scoped accepted;855 backend,32 sandbox,236 frontend and9 SDK tests passed. Historical backend-only evidence below remains valid for its date; current clean-install/browser/security evidence is in RELEASE_READINESS.md.

See [RELEASE_READINESS.md](RELEASE_READINESS.md) for commands, evidence and limitations.

Acceptance remains **35/40**. F10 and F16 retain their original unmet live
criteria. F33–F35 belong to the concurrent frontend session. All40 features
remain mandatory targets; no acceptance criterion was removed or weakened.

## Verified scope

The controlled backend is ready for local demonstration and frontend consumption.
It is not a production controller or a verified live Flagsmith write adapter.

- `sh scripts/local_quality_gate.sh` actually passed against final source:
  full backend848 tests, sandbox32, Ruff and Git diff checks.
-17 new tests cover passive identity groundwork, typed SDK-result contracts,
  controlled Boolean/null restoration, bounded upstream reads, evidence discovery
  and complete real ASGI/CLI/MCP workflow. Independent QA passed17 focused tests.
- Full demo:3-flag planning preview gives8 states/24 directed edges/6 candidate
  sequences. Actual Bank experiments use6 flags; their coverage denominator is
 384 directed edges, with8 confirmed across the two original histories.
- Schema-first completes; engine-first violates independent ledger invariants
  despite HTTP success and equal final Boolean configuration. Both restore flags.
- Failing replay reproduces with a new identity; bounded minimization reproduces
  with5 retained steps. Fresh release-path execution validates; passive export
  retains limitations. Actual consistency/cache experiment converges/restores.
- CLI history reads actual API evidence; all five MCP tools were called through
  an actual stdio subprocess. CI gate exits0 passed,1 failed,4 live-unverified.
- Workflow JSON retains stage outcomes/checks. Incomplete expected stages produce
  workflow_passed:false and command exit1, rather than hiding uncertainty. A
  deliberately failed MCP reply is counted as unsuccessful and preserved.
- Existing backwards-compatible experiment records and legacy history tests pass.

## One-command complete demonstration

From repository root, using the already installed local dependencies:

```sh
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.complete_demo
```

Defaults use isolated temporary private SQLite databases and in-process ASGI,
with no sockets, keys or live Flagsmith calls. To keep synthetic evidence for
later CLI/MCP inspection, supply a NEW explicit owned private directory:

```sh
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.complete_demo --directory /private/tmp/vultur-final-demo
```

The complete JSON includes failing Bank evidence and live_integration:unverified,
not just successful summaries. It generates configurations/sequences, runs both
histories, compares invariants, calculates experimental coverage, fingerprints,
replays, minimizes, validates/exports a release path, measures actual caches,
exercises nullable values, reads CLI/MCP history and demonstrates all gate modes.
The planning preview and actual experimental coverage have different explicitly
labeled flag selections/denominators. No claim of global path safety or global
minimization is made.

MCP uses the standard2025-11-25 stdio lifecycle and five fixed read-only tools.
External coding-assistant interoperability remains unverified: no additional
client was installed or global connection/session configuration changed. Existing
assistant sessions were not interrupted. Portable local CI commands were
exercised; hosted CI and clean-machine installations were not.

## F10 investigation and blockers

Read-only Docker metadata and installed source inspection established:

- image48905c664152, docker.flagsmith.com/flagsmith/flagsmith:latest;
- release2.295.2, source revision5369ece3ff3aefbd021d2496f82a7ce0e9cd04d6;
- ARM64, application source under /app.

No environment variables, keys, database rows or runtime credentials were read.
Source was inspected as text without importing Django or loading its settings.
Image labels identify the release/revision; no independent source-tree-to-Git
byte comparison is claimed.

Inspected installed standard mutation contracts:

- /app/features/urls.py:20 registers features/featurestates.
- /app/features/views.py:810–849 reads an object, validates partial data and
  saves; PATCH delegates to update. It handles enabled/value changes but has no
  expected-current precondition at this boundary.
- /app/features/views.py:978–1013 uses WritableNestedFeatureStateSerializer and
  standard create/update semantics, with direct-write/versioning restrictions.
- /app/features/serializers.py:674–687 exposes nested multivariate values but
  makes version/created_at/updated_at/status read-only.
- /app/features/versioning/views.py:181–188 publishes a selected version through
  serializer.save; version publication is not an expected-live-version CAS.
- /app/features/versioning/versioning_service.py:13–29 controls direct writes
  based on v2 publication mode, not external-writer ownership/preconditions.

These paths do not establish native expected-value/version/ETag conditional
writes satisfying F31. A read-only version field is not a compare-and-set token.
No authenticated PATCH/PUT/POST or live restoration verification was attempted.
Global absence of every possible upstream conditional API is not proven by these
selected paths; the required guarantee remains unavailable/unverified.

Source reference:
[installed revision](https://github.com/Flagsmith/flagsmith/tree/5369ece3ff3aefbd021d2496f82a7ce0e9cd04d6/api/features).

F31 requires comparison and assignment to be atomic at the adapter boundary.
GET→PATCH→GET cannot satisfy it. Advisory local ownership prevents cooperating
Vultur writers, not dashboard/SDK/admin/external writers. Drift readback can
reveal changes but does not eliminate the race; value-only CAS also does not
prove absence of ABA history. No direct PostgreSQL writes or fake atomic adapter
were introduced. A disposable instance contains damage but does not itself
create CAS guarantees. Live F10 remains unaccepted.

## Persistent identity groundwork

`target_identity.py` stores immutable enrollment through existing private
checksummed SQLite artifacts. It binds target UUID, incarnation UUID, exact
registration, scope and fixture fingerprint. Verification generates a fresh
nonce and invokes a trusted independent witness probe, rejecting replaced
incarnations, mismatched scopes/fixtures, stale observations and replayed nonces.
Nested scopes/registrations are revalidated; probe errors are redacted.

This passive library does NOT auto-enroll targets, install registry bindings,
issue F29 grants, authenticate an untrusted responder or resume recovery. A
matching URL/echoed nonce alone is insufficient. Its successful result explicitly
says binding_installed:false/write_authorized:false. There is no enrollment or
witness-submission HTTP endpoint. Default registry/lab restart still fails closed
for prior execution identities. A real trustworthy incarnation observation
contract and detailed rebinding integration review remain required.

## F16 progress and remaining criteria

Controlled remote tests now support fixed Boolean and nullable string/null
fixtures alongside integer/string. Null is distinct from missing. These use
actual SQLite CAS, F30 typed snapshots, F32 intents/attempts, independent F14
observation and F31 verified restoration. They are not Flagsmith mutation proof.

`sdk_observations.py` adds a pure injected result projection matching official
is_feature_enabled/get_feature_value contracts. It preserves typed values as
redacted fingerprints, exact target/scope, declaration identity and explicit
cohort-definition fingerprints. Unsupported values (including floating-point
numbers), duplicate bindings and invalid contexts are rejected. Identity context
is declaration/evidence binding, not a claim that SDK identity evaluation ran.
Effective values cannot prove segment membership or multivariate allocations;
those limitations are explicit in every projection.

The Python Flagsmith SDK is absent from the backend environment. No dependency
was installed in this milestone. Real SDK evaluation, segments, identity traits,
multivariate allocation experiments, float support and override/allocation
snapshot/restoration remain incomplete. Existing F30/F31 support selected
standard defaults, not arbitrary segment/identity/allocation restoration.

Official [SDK contracts](https://docs.flagsmith.com/integrating-with-flagsmith/sdks/server-side)
state that remote identity evaluation persists traits; local evaluation uses
provided traits without identity-evaluation network requests. Therefore remote
get_identity_flags is not authorized as an innocuous read. No live SDK call,
identity creation or trait mutation occurred. SDK getters are injected trusted
contracts here; no client construction or automatic network evaluation exists.

## Required user review after return

1. Review/passive identity design and specify an independently trustworthy
   incarnation witness before enabling actual restart rebinding. No stored
   metadata should self-authorize recovery or bypass current F29 policy/grants.
2. Approve a reviewed/pinned Python Flagsmith SDK dependency if desired. A future
   installation command is `backend/.venv/bin/python -m pip install flagsmith`;
   resolve/review the release and pin it before use. This command was NOT run.
3. For SDK verification, approve a dedicated disposable environment and a
   human-supplied server-side key in the operator's own process. Do not paste keys
   into chat, CLI arguments, logs or fixtures. Begin with environment evaluation;
   disable analytics and verify SDK networking behavior. Identity experiments
   should use local evaluation against an approved environment document first.
   Do not assume remote identity methods are read-only.
4. Before ANY live writes, establish a supported atomic precondition API or a
   reviewed upstream conditional-write implementation. An exclusive gateway
   would need genuine fencing of EVERY writer and verified atomic semantics;
   simply serializing Vultur requests is insufficient. No such guarantee is
   implemented by this milestone.
5. Only after that review, separately authorize an isolated verification plan:
   capture typed originals, journal pending/attempt before CAS, acknowledge,
   independently observe, inject an external conflicting write, confirm stale
   CAS rejection, cancel/interrupt/reconcile, and independently verify restoration.
   No executable live-write command is supplied while the required contract is
   missing; approval alone cannot turn an unconditional PATCH into safe CAS.

Safe commands already available without live credentials:

```sh
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli --help
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli yaml-check examples/scenarios/bank-schema-first.yaml
sh scripts/local_quality_gate.sh
```

## Installation and resource reproducibility

Observed platform: Apple Silicon ARM64, Python3.13.9. Existing project minimum is
Python>=3.11; the exact verified package set is recorded in
`backend/requirements-verified.txt`, including FastAPI0.165.0, HTTPX0.28.1,
Pydantic2.14.4, PyYAML6.0.4 and Ruff0.17.6. This is an observed exact-version
manifest, not a hash lock or cross-platform compatibility proof. Optional pytest
is declared by the project but not needed/installed for unittest verification.

For a fresh operator-managed environment (not executed during this milestone):

```sh
python3.13 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements-verified.txt
# Run module commands with PYTHONPATH; editable project install is optional.
```

Do not overwrite an existing venv when following fresh setup instructions.
Dependency installation remains user-controlled; clean install resolution,
Python3.11, Linux and non-ARM64 builds are unverified. Native ARM64 versions
already installed executed all local suites successfully.

Single worker, bounded algorithms, sequential regression suites and temporary
SQLite keep the workflow practical on the8GB M1. No new background services,
models, containers or competing listeners were started. .env/venv/SQLite/WAL/SHM
and configured audit log paths are ignored; git ls-files showed no tracked
SQLite databases or logs. .env.example and audit-hook source are intentionally
tracked, not read for credentials. The existing user .gitignore modification was
preserved; no staging or commits occurred. Explicit demo directories are private
operator data; do not publish them. Requirements metadata includes no keys or
private package-index URLs.

## QA findings and readiness limits

Independent QA passed17 focused tests/Ruff/diff. Corrected nested-scope
validation bypass, falsey SDK-context fallback and unredacted probe errors;
strengthened demo per-stage checks and corrected successful MCP-call counting.
A failed-MCP-response regression preserves workflow failure and counts4 of5
successful replies. No safety blocker remains for these local additions.
Nonblocking future tests include interrupted null restoration, more catalog
witness failures and artifact corruption/pagination combinations.

The default management read connector now streams a2MiB maximum, rejects
unexpected compressed encodings, retains finite socket timeouts and checks a
cooperative monotonic deadline. Existing safe error redaction and no-proxy/
redirect behavior remain. This is not a hard real-time synchronous interruption.
No credential-backed connection/discovery was rerun; prior human live evidence
remains historical. Frontend contracts are additive/backwards compatible;
frontend files and tests belong to the other session and were not changed here.
