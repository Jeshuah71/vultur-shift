# Current status

## Final showcase integration — 2026-11-29

Codex interoperability is **verified by user-observed testing with `codex --no-daemon`**. All five read-only tools were discovered and invoked: list_experiments, get_experiment_results, get_failed_transitions, get_failure_details and get_validated_paths. The client retrieved16 recorded experiments, the original failed banking experiment and three violated business checks, successful HTTP responses despite business failure, verified restoration and application reset, and one validated path (`complete_rerun_passed`) ordered **2 → 1 → 3 → 4 → 5 → 6**. Invalid tool arguments returned JSON-RPC **-32602**. This client verification used no direct SQLite queries or source inspection. Other external MCP clients remain unverified. Personal configuration is private and is not committed. All tools remain read-only; no execution, replay or recovery mutations are exposed.

Scoped acceptance remains38/40; F10/F16 are unchanged. Guided demo and README showcase navigation are complete. No suitable existing screenshot assets were available; none were fabricated.

## Consolidated release QA — 2026-11-29

Release QA consolidated **38/40 scoped accepted features** after F33–F35 review. Actual tests:855 backend,32 Bank Sandbox,236 frontend and9 separate SDK contracts (**1,132 total**). Local quality gate, Ruff, TypeScript, ESLint, builds and Git diff checks passed. Fresh isolated source installation and Node24 ARM64 verification passed after fixing setuptools package discovery. Actual Brave controlled-evidence inspection and independent QA support acceptance. F10/F16 live criteria remain incomplete. No live mutations or publication actions occurred.

See [RELEASE_READINESS.md](RELEASE_READINESS.md) for commands, evidence and limitations.

## Final backend integration checkpoint — 2026-11-28

Acceptance remains **35/40**, with all40 original criteria retained. F10 real
Management API execution and F16 full SDK/identity/segment/multivariate criteria
remain unaccepted; F33–F35 are separate frontend ownership.

Actual final `sh scripts/local_quality_gate.sh` passed: **848 backend tests**,
**32 sandbox tests**, Ruff and Git diff checks.17 new focused tests independently
passed QA. After
the final small MCP summary correction, the6 integration tests were rerun,
including a deliberately failed MCP response; actual successes are counted,
workflow failure remains visible. No frontend test result is newly claimed.

Read-only Docker metadata identified installed Flagsmith2.295.2, image48905c664152,
revision5369ece3ff3aefbd021d2496f82a7ce0e9cd04d6, ARM64. Selected installed
update/serializer/version-publication source establishes no native CAS contract
satisfying F31: version is read-only and ordinary updates lack expected-state
preconditions. No PostgreSQL/data reads, credentials, authenticated mutations or
live restoration were performed. F10 remains blocked rather than using fake CAS.

New target_identity.py persists passive incarnation/scope/fixture enrollment and
checks fresh independent witness challenges. It installs no binding or write
grant; default restart recovery still fails closed. sdk_observations.py projects
trusted official SDK-result getter contracts into typed redacted fingerprints
with explicit context/cohort definitions; it performs no client construction or
real identity/segment/multivariate evaluation. Python SDK is absent; no dependency
was installed. Controlled Boolean and string/null candidate CAS, observation and
restoration now pass real in-process tests; floats/overrides remain unsupported.

Added bounded evidence artifact discovery/readiness APIs and hardened upstream
read streaming to2MiB with cooperative deadlines and redacted errors. Existing
API shapes/history remain compatible. Documentation updated immediately for new
routes. requirements-verified.txt records actual Python3.13.9/ARM64 package
versions; fresh installation was not attempted or claimed.

The new complete_demo exercises real ASGI planning/execution/coverage/fault/path/
consistency APIs, CLI history/gates and all five actual MCP stdio tools. Planning
preview:3 flags,8states/24edges/6orders. Actual Bank evidence:6 flags,384 possible
edges and8 confirmed across the original matched histories. Replay/minimization
reproduce; release rerun validates; consistency restores; gate outcomes0/1/4.
Both failing business evidence and unverified live status remain in output.

QA found no remaining safety blocker after nested-scope/context/probe-error
hardening and per-stage demo checks. Further interruption/corruption combinations
are nonblocking. No global assistant configuration changed or external assistant
connection verified. No installs, live mutations, frontend edits, staging,
commits or pushes; existing user/harness work preserved. See
[BACKEND_RELEASE_READINESS.md](BACKEND_RELEASE_READINESS.md) for exact evidence,
commands, limitations and user-review prerequisites.

## Distributed Consistency and Developer Ecosystem — 2026-11-28

**35/40 accepted within explicit scopes.** F25–F28 and F37–F40 accepted after
independent QA and actual final validation. All40 original catalog requirements
remain targets. F10 and F16 remain incomplete; frontend F33–F35 are separate
concurrent work, untouched by this backend milestone.

Final checks actually performed: **831 backend tests passed** (80 added),
**32 Bank Sandbox tests passed**, combined Ruff and Git diff checks passed.
Frontend101 remains a previously reported result; frontend was not changed or
retested here. Existing non-failing Starlette/Pydantic warnings and asyncio
slow-task diagnostics remain.

Controlled consistency uses actual independently primed TTL caches in 2–4 ASGI
application instances, real monotonic observations and original typed SQLite CAS
with F29–F32 reuse. Acknowledgement, observed convergence, independent control
verification and restoration are separate evidence. One final run: uncached vs
cached first expected observations were integer0.633/75.049ms,
string0.713/85.921ms, Boolean0.694/86.663ms. Cached stale reads6/7/7; all three
converged and restored successfully. These are local samples, not calibrated
benchmarks or Flagsmith SDK measurements. Late values remain visible but cannot
establish timely convergence; windows preserve incomplete/censored intervals.

CLI supports bounded fixed local APIs, owned Bank execution, history, comparison,
coverage, fingerprints/replay, evidence-backed planning and passive exports.
Safe YAML reuses F13; both complete examples validate structurally but their
example target UUID does not authorize execution. Server template declarations
validate against current registration; only exact current fixtures execute.

Actual local CI demonstration: schema-first runner/gate0 (passed), engine-first
runner/gate1 (failed), live-required gate4 (unverified). Gates do not deploy and
assume trusted input provenance. MCP initialization/discovery/read were verified
in an actual local stdio subprocess; all five read-only tools have tool tests,
with SQLite mode=ro/query_only. No external coding-assistant connection or hosted
CI execution is claimed.

Independent QA reviewed this milestone once and independently passed all80 new
tests. Fixed three blockers: post-measure verification failure appeared successful;
baseline observation failure prevented report creation; a blocking late read
could establish convergence after timeout. Also corrected uniform unexpected
value labeling and duplicate JSON policy parsing. No remaining scoped blocker.
Further restoration-conflict/cancellation-stage tests and reducing real-clock
test assumptions are nonblocking improvements. Deadlines are cooperative;
synchronous reads and safe cleanup can extend wall-clock completion.

Human approved PyYAML dependency/installation; version6.0.4 verified. No other
new dependencies, credential access, live writes, frontend edits or Git
stage/commit/push/stash/branch/reset operations. Existing user changes preserved.
See [DISTRIBUTED_CONSISTENCY.md](DISTRIBUTED_CONSISTENCY.md) and
[DEVELOPER_ECOSYSTEM.md](DEVELOPER_ECOSYSTEM.md) for sources, APIs and commands.

## Fault Intelligence and Validated Release Planning — 2026-11-28

**27/40 scoped accepted features.** F17–F24 are accepted after independent QA;
F16 is partially implemented and remains unchecked. F10 remains unchecked: live
Management API conditional-write guarantees and trusted restart rebinding are
unresolved. All 40 original requirements remain targets.

Actual final validation: **751 backend tests passed** (70 new), **32 sandbox
tests passed**, combined Ruff and Git diff checks passed. Frontend101 is an
older reported result; frontend was not changed or retested for this milestone.
Existing Starlette/Pydantic warnings and asyncio slow-task diagnostics are
non-failing.

The real in-process Bank workflow executes both matched histories with separate
SQLite databases. Schema-first passes; engine-first violates independent ledger
invariants despite HTTP success and identical final Boolean configurations.
Failure replay reproduced with a new identity; bounded minimization reproduced
with 5 retained steps from 8 in 12 executions. A fresh complete release-path
execution validated successfully. Conflicting-history and missing-checkpoint risk
indicators remain visible. Two integer scalar candidates matched independently
observed values and both restored successfully. These are controlled adapters,
not live Flagsmith integration.

Independent QA found and verified fixes for interleaved workload reordering,
empty reduction-candidate handling, and the 64-source-plus-validation risk
boundary. No blocking findings remain in the scoped milestone. A narrow followup
verified legacy history compatibility: original bytes remain immutable, only
new optional provenance fields may be absent, and replay still requires a trusted
private declaration. Remaining service-level adversarial test opportunities
include cancellation during scalar observation, simultaneous Bank/scalar
admission and external restoration conflicts; shared recovery contracts already
have underlying coverage. No crash-recovery/live SDK proof is claimed.

See [FAULT_INTELLIGENCE.md](FAULT_INTELLIGENCE.md) for architecture, API contracts,
commands, resource limits and remaining work. No dependencies installed, live
mutations, credentials accessed, frontend edits, commits or pushes.

## Accelerated controlled Experiment Execution milestone — 2026-11-28

The human explicitly authorized direct application/test implementation, related
local refactoring and continuous milestone work. Guided transcription is
suspended for ordinary reversible work; human commit/push ownership remains.
Existing frontend, user changes and harness configuration were preserved.

Implemented controlled F10 composition: RunnerTransitionService enforces active
thread/task ownership, current F29 policy/grants and a second authorization at
the write boundary; commits F32 intent/attempt before genuine Bank CAS; requires
independent control and actual ASGI effective-flag observations before journal
confirmation. ControlledSequenceRunner captures F30 originals, prepares the
journal/reservation, conditionally resets only a pristine all-false fixture,
verifies baseline, executes ordered F13 steps with F14 evidence and F15 checks,
hands ownership to F31 and reports execution/restoration/reset separately.
F29 now supports an explicitly injected controlled read-evidence provider;
default live discovery behavior and all policy/protected/expiry gates remain.
No synthetic report is presented as live verification. Store/ASGI instance
identity is checked at construction and authorization time.

F11 comparison requires matched context/cohort identity-definition fingerprint,
verified equivalent baseline, workload and HTTP interleaving, assertion/invariant
specifications, initial/final configurations and complete comparable evidence;
different transition orders then permit an observed divergence report. F12 uses
canonical directed-edge denominators and actual transition records. Only explicit
downstream business checkpoints receive passed/failed labels; confirmed prefix
edges stay business-unknown. F36 persists bounded safe records/comparisons in the
existing recovery SQLite architecture with checksums, immutable writes, restart
retrieval and UUID-keyset queries. Raw HTTP documents, headers, request keys and
expected assertion values are not stored by experiment history.

Actual verification after implementation and corrections:

- Complete backend: **681 tests passed** (51 added in this milestone).
- Complete Bank Sandbox: **32 tests passed** (3 added to the actual prior29).
- Combined backend/sandbox Ruff and Git diff checks passed.
- Standalone app.experiment_demo with temporary databases passed: schema-first
  completed/passed, engine-first failed/invariant_failed; both recovery=verified;
  comparison=observed_divergence. No sockets or live Flagsmith calls used.
- Full matched tests verify equal baseline/workload/final Boolean configuration
  and account balances, but2 versus1 ledger postings. Engine-first independently
  violates ledger conservation, account reconciliation and posting completeness.
  Both restore flags to all-false; engine-first application corruption persists.
- Six-flag graph denominator384; matched histories observed8 distinct directed
  edges (2.083333% confirmed),376 untested. The same final edge has one passed and
  one failed downstream checkpoint in different histories; prefixes are unknown.
- Frontend101 is previously reported evidence; frontend was not changed or rerun.

Independent execution and evidence/API QA found and verified corrections for:

1. A real slow POST handler outliving F14 timeout: uncertain mutating requests
   now prohibit automatic restoration, retain reservation and require manual
   recovery; task completion is not proof of handler quiescence.
2. Business assertions occurring before a later edge: that edge remains unknown.
3. Lost preparation readback hiding committed reservation: journal_failed and
   incomplete recovery now retain the unresolved obligation.
4. Premature attempted chronology: transition_started is distinct; attempted is
   emitted at the adapter dispatch boundary after write-ahead/authorization.
5. Accidental different ASGI/adapter stores: exact runtime identity is enforced.

QA independently passed19 runner tests,18 F31 tests,22 F29 tests,32 sandbox tests,
23 evidence tests,9 API tests, focused Ruff/diff, plus adversarial probes. These
selections overlap the full suite and are not additive. No remaining blocker
within controlled scope. All discovered critical regressions are persisted.

F11 comparison library, F12 and F36 are accepted within explicit verified scopes:
**19/40**. F10 remains unchecked because its catalog criterion requires actual
Management API execution; live atomic conditional writes and trusted target
rebinding remain unresolved. The requested20/40 is not claimed. Controlled
identity metadata comparison is tested; actual runner/live SDK identity cohorts
remain unverified. All40 original features remain targets.

Experiment APIs are disabled by default. Explicit trusted setup offers only two
server-owned in-process fixtures, with local Host/Origin guards,4KiB streamed
JSON bodies, no arbitrary URLs/scenarios/keys, one admitted run per lab and an
atomic64-instance disk allocation quota. History has1024-record/comparison caps,
256KiB records and50-item pages. Execution uses a cooperative60s deadline; POST
cancellation drain is15s, and synchronous SQLite/F31 recovery can extend elapsed
time. Recovery retains existing184-step/two-attempt-per-field caps. No automatic
cleanup of recovery evidence or abandoned Bank directories occurs.

See EXPERIMENT_EXECUTION.md for source inventory, exact commands, API contracts
and limitations. No new dependencies, credentials, live mutations, production/
reference changes, frontend edits, hook changes, destructive Git operations,
commits or pushes. Next backend priorities: F17/F18/F20 evidence workflows and
trusted restart identity; frontend experiment integration is separate work.
Older Guided/incomplete checkpoints below are historical.

## F10 caller ownership correction validated — 2026-11-28

Reviewed human's corrected single contextmanager decorator and new thread/task
ownership checks. Added three tests: ownership absent/bound/revoked and wrong
context/thread denial, another async task denial, and current owner denial after
recovery starts. All12 coordination tests and focused Ruff passed; complete
backend630 passed; diff checks passed. Latest sandbox29 pass remains the prior
checkpoint (not rerun for this backend-only correction). No transition service
implemented yet. Ownership remains an internal correctness boundary, not F29
authorization. Next runner_transition.py must enforce ownership, fresh F29,
durable intent/attempt, genuine CAS and independent evidence before confirmation.
No app/frontend edits by agent, live operations, credentials, installations,
commits or pushes; F10 incomplete, acceptance16/40.

## F10 execution coordination checkpoint — 2026-11-28

Reviewed human-transcribed runner_coordination.py; nine new tests passed using
real sidecar locks and temporary journals. Verified normal/exception/cancellation
handoff, competing ownership rejection, recovery-state entry denial, no duplicate
recovery request, fixed handoff failure retaining records/reservation, persistent
sidecar, unsafe permissions, invalid context and mutual exclusion with F31's
actual lock implementation. F31 orchestration itself was not invoked by these
lock tests. Complete backend627/sandbox29 passed; combined Ruff/diff passed.
Handoff persistence failure can leave a prepared journal: callers must require
explicit recovery, never automatically retry execution. Crashes can skip finally;
this cooperative library does not prove crash recovery or exclusive external
access. Next journaled transition integration must enforce F29, ownership,
intent/attempt durability, atomic CAS and independent observations. F10 remains
unchecked; acceptance16/40. Only tests/docs edited by agent; no live operations,
credentials, dependencies, frontend edits, commits or pushes.

## F10 journal preparation checkpoint — 2026-11-28

Reviewed human-transcribed runner_preparation.py; seven new tests passed using
real temporary snapshot/journal stores. Verified complete durable preparation
without Bank effects, duplicate and environment-reservation conflicts, invalid
registry/context/dependencies, partial/unsaved/substituted snapshots, scope
mismatch and failed/inconsistent readback retaining committed records and
reservations. Complete backend618/sandbox29 passed; combined Ruff/diff passed.
Preparation grants no mutation permission and is not a mutation intent. Next
review cooperative execution/recovery coordination before journaled transitions;
F31 acquires its own sidecar lock, so execution must not call it while holding
another lock on that sidecar. F10 remains incomplete, acceptance16/40. Tests/docs
only edited by agent; no network, credentials, dependencies, frontend changes,
commits or pushes. Independent integration QA remains reserved for later.

## F10 controlled snapshot capture checkpoint — 2026-11-28

Reviewed human-transcribed controlled_snapshot_capture.py. Added eight tests
covering complete canonical durable originals, unchanged Bank data, malformed
selections/bindings, stale/incomplete/mismatched observations, nested validation
bypasses, unsupported remote values, fixed read/storage errors, failed readback
retaining saved originals, substituted valid records and invalid clocks.
Actual regression: 611 backend/29 sandbox passed; combined Ruff/diff passed.
Only tests/documentation edited by agent; no live reads/writes, credentials,
installations, frontend changes, commits or pushes. Capture is not authorization,
reservation or execution. Next prepare F32 journal/reservation from the verified
snapshot before any mutation; F10 remains incomplete, acceptance16/40.

## F10 controlled Bank adapter checkpoint — 2026-11-28

Reviewed human-transcribed controlled_bank_adapter.py; added eight tests with
real temporary SQLite and sockets blocked. Verified fresh canonical reads,
forward/restoration CAS, scope/target/current-registry binding, complete unique
explicit mappings, strict bounded selections, unsupported remote-value writes,
bypass-model revalidation, fixed uncertain errors without retries, and both
matched history effects through the adapter. Complete backend603/sandbox29,
combined Ruff and diff checks passed. Test-only resets are setup, not runner
authorization examples. No F31 service integration, F29/journal wiring or live
execution is claimed. Current adapter reads use the Bank's evaluated flags;
trusted storage/provenance and restart identity limits remain. Next establish
controlled snapshot/journal protection before implementing reset orchestration.
F10 remains unchecked; acceptance16/40. Agent changed tests/docs only; no network,
credentials, dependencies, frontend edits, commits or pushes.

## F10 controlled CAS storage checkpoint — 2026-11-28

Reviewed human-transcribed runner_contracts.py and BankStore conditional flag
methods without application edits. Added eight backend contract tests and seven
sandbox CAS tests. Actual regression: 595 backend and 29 sandbox passed; combined
Ruff and diff checks passed. CAS tests cover fresh read/reopen, no-op/disable,
conflict with unchanged data, strict types, corrupt stored state, SQLite-trigger
rollback after the flag update, two competing connections with exactly one
winner, and matched histories retaining persistent missing-debit divergence.
The concurrency test uses threads/separate connections, not separate processes.
Value-based CAS retains the ABA limitation. No adapter binding, runner wiring,
live integration or F10 acceptance is claimed; independent integration QA is
reserved for the later checkpoint. Next is a controlled Bank adapter mapping
trusted numeric IDs/scope/target to this genuine CAS and existing F31 contracts.
All40 targets retained; acceptance remains16/40. No frontend/application edits
by agent, network, credentials, installations, commits or pushes.

## Context recovery, F15 acceptance and Planning API QA — 2026-11-28

Recovered actual source, tests, shared documentation and Git history after human
Guided Implementation and concurrent frontend work. Branch main; latest inspected
commit ad31cce. F15 modules/tests, planning_router.py and router registration
remain uncommitted. Existing .gitignore, README and frontend changes preserved.

Checks actually run during this review:

- Backend: `.venv/bin/python -B -m unittest discover -s tests -q` — 587 passed.
- Sandbox: `../backend/.venv/bin/python -B -m unittest discover -s tests -q` — 22 passed.
- Root: `backend/.venv/bin/python -B -m ruff check --no-cache backend/app backend/tests sandbox-app` — passed.
- `git diff --check` — passed; repeated after documentation updates.
- Frontend101 is prior human-reported evidence, not rerun here; concurrent
  frontend changes remain outside this review.

F15 is accepted within its deterministic internal library and in-process Bank
integration scope, bringing scoped acceptance to **16/40**. It added109 methods
above F14's422 (531 before56 Planning API methods). Independent QA found no
blockers after focused invariant/Bank tests and supplemental scenario-level
idempotency, missing-reference, sequence-slot and synthetic cohort probes.
Supplemental probes are not persisted methods; persisting them is a nonblocking
follow-up. Real F13/F14/F15 ASGI Bank tests use separate temporary SQLite files,
equivalent baselines/workloads, identical final flags and balances: schema-first
passes; engine-first independently violates ledger conservation, reconciliation
and posting completeness despite completed HTTP assertions. Target-reported
consistency Booleans are not used as test oracles.

F15 returns bounded passed/violated/unevaluable results; unavailable evidence
never passes. Integer cents retain precision. Reconciliation requires verified
matching baseline evidence; an environment baseline cannot establish cohort
reconciliation. Synthetic cohort labels preserve controlled evidence context,
not live SDK evaluation. Metadata relies on trusted capture; it does not
authenticate evidence or prove reset/chronology. No F15 route/UI, F10 or F11 is
accepted. F29–F32 runner wiring remains unverified.

Planning API independent QA found no blockers; all56 endpoint tests and focused
Ruff passed. Additional non-persisted probes verified multi-chunk read limits,
receive timeout/disconnect, malformed JSON, redaction, nested OpenAPI references,
browser-safe IDs and deterministic cross-endpoint outputs. Five POST endpoints
expose F05–F09 without writes. API_SPECIFICATION.md records exact contracts.
Nonblocking limits: five-second deadline covers body reception only; no dedicated
admission limit; nested domain constraint IDs retain signed64 schema bounds
(unselected IDs reject). No live listener or public-load resilience verified.

Next: review the controlled-adapter F10 architecture before implementation.
Preserve atomic CAS, per-write F29 checks, durable F30/F32 records, F31 recovery
and independent effective-state readback. Bank mock /flags is not CAS. Live
Flagsmith writes and trusted target rebinding after restart remain blocked.
No application/frontend edits, credentials, dependencies, network operations,
commits or pushes performed. All40 features remain targets. Older pending-QA
and next-step statements below are historical and superseded by this checkpoint.

## F15 Bank invariant composition validated — 2026-11-27

Reviewed human-transcribed bank_invariant_evaluator.py without application edits.
Nine tests cover selected checks, baseline error isolation, posting violations,
retry effects, strict request/receipt binding, unsupported operations, context
mismatches, synthetic cohort labels and unchanged inputs. Complete backend520
passed; sandbox22 passed; combined Ruff --no-cache and diff checks passed.
Independent QA passed nine focused tests/Ruff with no blockers. Cohort labels
preserve controlled evidence context, not real cohort-isolated SDK execution.
Final scenario reference/evidence composition remains pending; F15 unchecked,
count15/40. No network, credentials, Flagsmith operations, application edits by
agent, commits or pushes.

## F15 evidence binding validated — 2026-11-27

Reviewed human-transcribed invariant_evidence.py without application edits.
Added nine tests for matching/available-null documents, failed assertion versus
verified-baseline policy, missing/malformed evidence, target/operation/sequence
mismatch, typed Boolean/integer request metadata, changed documents/omitted
results, unavailable responses, revalidation and safe repr/baseline slot0.
Complete backend511 passed; sandbox22 passed; combined Ruff --no-cache/diff
passed. Independent QA passed nine focused tests/Ruff without blockers.
Recomputation detects contradictory selected response evidence, not every
unasserted-field change or fabricated provenance. Sequence metadata is a trusted
executor assertion. Request/receipt and final rule-context composition remain
pending; F15 unchecked,count15/40. No network, credentials, application edits by
agent, Flagsmith operations, commits or pushes.

## F15 Bank idempotency checks validated — 2026-11-27

Reviewed human-transcribed bank_idempotency_checks.py without application edits.
Added eleven tests using real private temporary BankStore data: guarded pending/
posted retries, unguarded duplicates/reservations and posted effects, forged
replay markers, missing/conflicting evidence, settlement before measurement,
revalidation/context, deterministic unchanged inputs and earlier duplicates
not claimed repaired. Complete backend502 passed; sandbox22 passed; combined
Ruff --no-cache/diff passed. Independent QA passed eleven focused tests/Ruff
without blockers. Receipt identities must be supported by observed transfer
facts; replay flags alone cannot pass. Scope is observed effects of this retry,
not hidden side effects or historical repair. Final F13/F14 operation, request,
target/context and chronology binding remains pending; F15 unchecked,count15/40.
Only synthetic mock flags/tempSQLite used; no sockets, credentials, application
edits by agent, Flagsmith operations, commits or pushes.

## F15 Bank receipt facts validated — 2026-11-27

Reviewed human-transcribed bank_receipt_facts.py without application edits.
Added eight tests for actual receipt field names/JSON, missing fields, nulls,
strict number/Boolean/text types, amount/ID/text limits, pending/posted/replay
facts, safe copying/repr/immutability and fixed errors. Complete backend491
passed; sandbox22 passed; combined Ruff --no-cache/diff passed. Independent QA
passed eight focused tests/Ruff without blockers. Replay markers remain data,
not proof of idempotency; compare receipts with stored before/after facts next.
No F15 acceptance yet,count15/40; no network, credentials, application edits by
agent, Flagsmith operations, commits or pushes.

## F15 Bank posting completeness validated — 2026-11-27

Reviewed human-transcribed bank_posting_checks.py without application edits.
Added nine tests for complete/empty obligations, missing debit/credit/all rows,
balanced duplicate pairs, wrong accounts/amounts/zero deltas, invalid parties,
pending postings, orphan counts, order/immutability/revalidation and both real
temporary Bank histories. Complete backend483 passed; sandbox22 passed; combined
Ruff --no-cache/diff passed. Independent QA passed nine focused tests/Ruff
without blockers; supplemental312-case posting/status oracle passed (not
persisted methods). Multiset reconstruction detects the engine-first missing
debit and does not hide balanced duplicate pairs. Scope is observed transfers:
a transfer absent from both facts/ledger cannot be inferred without workload/
receipt evidence. Idempotency and composed F15 evidence binding remain pending.
F15 unchecked,count15/40; no network, credentials, source edits by agent,
Flagsmith operations, commits or pushes.

## F15 Bank balance checks validated — 2026-11-27

Reviewed human-transcribed bank_balance_checks.py without application edits.
Added nine tests covering reset and both real matched histories, tampered target
verdicts, missing/invalid/mismatched baselines, retained baseline ledger history,
unknown accounts, cache/negative-balance violations, arithmetic limits, bypass
revalidation and nonempty baseline additions/order independence. Complete
backend474 passed; sandbox22 passed; combined Ruff --no-cache/diff passed.
Independent QA passed nine focused tests/Ruff with no blocker. Both histories
conserve account totals; engine-first violates independent ledger conservation
and account reconciliation. This is relative to supplied baseline evidence,
not proof of its prior historical correctness. Posting completeness, idempotency
and composed evidence binding remain pending; F15 unchecked,count15/40. Only
temporary synthetic SQLite/demo handlers used, no sockets/Flagsmith operations,
credentials, source edits by agent, commits or pushes.

## F15 reusable checks validated — 2026-11-27

Reviewed human-transcribed invariant_checks.py without application edits.
Added eight tests for exact equality and invalid operands, precision/empty sums,
overflow/resource failures, per-item nonnegative counts, no partial passes,
aggregate precedence/determinism, result factories/revalidation and unchanged
inputs. Complete backend465 passed; sandbox22 passed; combined Ruff --no-cache
and git diff --check passed. Independent QA passed eight focused tests/Ruff
without blockers; supplemental121-case sum/nonnegative grid passed (not
persisted methods). Empty-domain mathematical behavior is explicit; business
adapters still require account/baseline evidence. Bank reconciliation, posting
and idempotency algorithms remain pending; F15 unchecked, count15/40. No source
edits by agent, network, credentials, commits or pushes.

## F15 Bank projection validated — 2026-11-27

Reviewed human-transcribed bank_observation_projection.py without source edits.
Added nine tests for selected fields/ignored target claims, missing/null/type
distinctions at all levels, empty and oversized collections, malformed and
duplicate records, text bounds/fixed errors, immutable copied records, iterator
rejection and actual matched Bank demo observations from temporary SQLite.
Tampering consistent/checks/calculated ledger balances leaves projected facts
unchanged. Complete backend457 passed; sandbox22 passed; combined Ruff --no-cache
and git diff --check passed. Independent QA passed nine focused tests/Ruff with
no blocker. Baseline/account identity validation and actual business algorithms
remain pending; projection alone does not establish correctness. No network,
credentials, source edits by agent, Flagsmith mutations, commits or pushes.
F15 remains unchecked, count15/40.

## F15 Bank fact amount correction validated — 2026-11-27

Inspected the human's saved strict int Field(ge=1, le=100000) correction.
Complete backend448 passed; sandbox22 passed; combined Ruff --no-cache and
git diff --check passed. Independent QA passed all eight focused tests/Ruff;
the Pydantic competing-bound blocker is closed. This supersedes the failing
fact-model checkpoint below. No raw projection or business evaluator yet;
F15 remains incomplete/unchecked. No application edits by agent, network,
credentials, commits or pushes.

## F15 Bank fact amount correction required — 2026-11-27

Reviewed human-transcribed bank_invariant_facts.py without application edits.
Added eight model tests covering canonical ordering/JSON, account evidence,
duplicate IDs, strict types/retained negative balances, schema/amount limits,
collection ceilings, retained unknown references, excluded calculated fields,
aliasing/immutability and revalidation. Complete backend run:448 methods,
one failing method; focused subcases reproduce acceptance of amount0 and100001.
Independent QA reproduced the same blocker; other seven focused tests and
Ruff pass. Pydantic applies the wider ExpectedInteger annotation constraints
after the intended tighter Field bounds in the supplied declaration.
Required human correction: `amount: int = Field(ge=1, le=100000)`; strict inherited
validation still rejects Booleans/coercions. Source not edited by agent.
Sandbox22 tests, combined Ruff --no-cache and git diff --check passed. F15 remains
incomplete/unchecked; no raw projection or business evaluation yet, network,
credentials, commits or pushes.

## F15 invariant primitives validated — 2026-11-27

Reviewed human-transcribed invariant_primitives.py without application edits.
Added ten tests for exact signed64-bit operands and precision beyond2^53,
Boolean/coercion rejection, bounded collection snapshots and iterator rejection,
missing/null fields, empty sums, cancellation-order independence, overflow and
differences, programmer budgets and fixed errors. Complete backend440 passed;
sandbox22 passed; combined Ruff --no-cache and git diff --check passed.
Independent QA passed ten focused tests/Ruff without blockers; supplemental
392-case signed-boundary oracle passed (not persisted methods). Collections are
shallow snapshots: observation projection must validate/copy individual facts.
Account/baseline requirements must be enforced by the Bank adapter rather than
inferred from an empty sum. No business observation evaluation yet; F15 remains
unchecked, count15/40. No source edits by agent, network, credentials, commits
or pushes.

## F15 invariant-result models validated — 2026-11-27

Reviewed human-transcribed invariant_results.py without application edits.
Added eight tests for code/outcome and count consistency, strict count types,
limits, the27-combination aggregate precedence oracle, bounded unique checks,
identity-context JSON round trips, unknown fields, immutability and nested
revalidation. Complete backend430 passed; sandbox22 passed; combined Ruff
--no-cache and git diff --check passed. Independent QA passed eight focused
tests/Ruff without blockers; supplemental135-case outcome/count grid passed
(not persisted methods). Unevaluable outranks violated for completeness while
individual violations remain visible. Both outcomes must fail future quality
gates. Empty-domain semantics belong to evaluators, not these report models.
No invariant algorithms or observation evaluation implemented yet. F15 remains
unchecked, count15/40; no network, credentials, commits, pushes or application
source edits by agent.

## F14 accepted — bounded HTTP assertion-engine library, 2026-11-27

Independent custom QA recommends acceptance without a remaining blocker.
F14 is checked within internal library scope; F01-F09, F13-F14 and F29-F32 are
accepted, **15/40**. All40 features remain targets; F15 and F10 stay unaccepted.

The human transcribed seven application modules: http_assertion_models.py,
http_operation_results.py, http_assertion_evaluator.py, http_response_json.py,
http_request_preparation.py, http_streaming_transport.py and
http_assertion_engine.py. Agent reviewed saved code and generated72 test methods
across seven test files, without application source edits. Earlier QA-found
result-shape/cross-result consistency defects were corrected by the human and
covered by persisted regressions. Test-only corrections addressed formatting,
duplicate keywords, path-helper naming and exception-context assumptions.

HttpAssertionEngine composes current registry binding and operation/target
revalidation, fixed numeric loopback destinations, canonical bounded POST
encoding, environment-only Bank workload policy, async streaming, strict
optional JSON decoding, typed response assertions and structured outcomes.
Redirects, compressed bodies, proxy/environment configuration and automatic
retries are disabled. Raw chunks are checked before appending; errors close
streams. HTTPX network-phase timeouts are supplemented by an overall async
deadline. Duration uses monotonic elapsed time across the complete operation,
not propagation-latency evidence. Transport timeouts/errors return unknown
outcomes, including when headers were received. External cancellation propagates
to the future orchestrator rather than pretending that no target effect occurred.

Actual primary validation, independently repeated by QA:

- backend/: `.venv/bin/python -B -m unittest discover -s tests -q`:422 passed.
- sandbox-app/: `../backend/.venv/bin/python -B -m unittest discover -s tests -q`:
  22 passed.
- root: `backend/.venv/bin/python -B -m ruff check --no-cache backend/app backend/tests sandbox-app`:
  passed; `git diff --check`:passed.

Persisted composition tests include real in-process Bank GET /observe through
HTTPX ASGITransport with temporary SQLite and an F13 fixture operation. QA also
performed an in-process POST transfer followed by GET observation; the transfer
remained pending under unchanged all-false mock flags. That supplemental check
is not a persisted method. All transport testing blocks sockets/DNS; no real
listening server, network service or Flagsmith instance was contacted. Existing
non-failing TestClient and deliberate malformed-model warnings remain. A cold
focused ASGI test can emit asyncio's slow-task diagnostic during local imports;
no warning suppression or dependency change was introduced.

Preserved F13 bounds:8192 encoded request bytes,65536 retained response bytes,
1-10 second declared timeout,32 assertions per response,16 literal path segments
and bounded exact string/integer/Boolean/null expectations. Decoder additionally
limits nesting to32 containers and integers to128 digits, rejecting duplicate
keys, invalid UTF-8 and non-finite numbers anywhere in the parsed document.
Response-size limits bound retained body data, not all lower-level allocations;
async deadlines require cooperative transports and cleanup. Injected transports
are closed per request; default network transports are newly constructed per
execution. Mock/ASGI transports used in tests support these test lifecycles.

Scope: status-only checks do not require JSON. JSON assertions or trusted
require_json=True demand strict decoding. HttpAssertionExecution.document is
private bounded evidence for future F15; only .result is suitable for public
report adapters. Actual response strings are summarized without their content;
declared expected values remain internal result data. No raw headers, exception
messages or response bodies are included in public result models.

Limits: no F14 API/UI, real socket/server smoke test, identity/cohort execution,
persistent target incarnation, live SDK/Flagsmith mutation, full scenario runner
or F15 business evaluator. Numeric loopback pinning does not authenticate the
process occupying the approved port. F29-F32 remain mandatory for future runner
mutation paths; F31 genuine atomic conditional writes are unchanged. A completed
HTTP operation is not business correctness or experimental safety. Next is
guided F15 using decoded observations, then controlled-adapter F10.

No dependencies installed, credentials accessed, Flagsmith configurations
modified, application source edited by agent, commits or pushes. The user's
.gitignore change remains untouched. Historical pending/failing checkpoints
below are superseded by this acceptance evidence.

## F14 streaming transport validated — 2026-11-27

Reviewed human-transcribed http_streaming_transport.py without source edits.
Added13 mock-only async tests for fixed headers/canonical single POST, exact
response limit/earlyabort closure, redirects, compression, timeout/transport
errors without retries, known status after read timeout, overall1-second async
deadline cancellation, preparation rejection, prebuffered-response rejection,
HTTP500 as response evidence and disabled environment proxies/default retries.
Complete backend407 passed; sandbox22 passed; Ruff --no-cache/diff passed.
Independent QA passed13 focused tests/Ruff with no blocker; supplemental
mid-stream overall timeout retained status and closed stream (not persisted).
Byte cap bounds retained body, not every lower-level allocation. Async deadlines
require cooperative transport/cleanup. All requests used injected mocks with
sockets/DNS blocked; no live server contacted. Final F14 composition remains
pending; F14 unchecked, count14/40. No source edits by agent, credentials,
Flagsmith mutations, commits or pushes.

## F14 request preparation validated — 2026-11-27

Reviewed human-transcribed http_request_preparation.py without source edits.
Added nine tests covering DNS/socket-free numeric loopback resolution, exact
registry binding, canonical POST/empty GET bodies, safe repr, control/workload
routes, identity rejection, path/origin bypass revalidation, ambiguous contracts
and fixed errors. Complete backend394 passed; sandbox22 passed; combined Ruff
--no-cache and git diff --check passed. Independent QA passed nine focused
tests/Ruff without blockers; supplemental checks covered both approved origins
and exact8192-byte body (not persisted methods). Numeric pinning prevents DNS
substitution but does not authenticate the process on port8003. Prepared data
are not execution tokens; re-prepare at dispatch. Streaming/proxy/redirect/time
enforcement remain pending. Inspected installed HTTPX async client/transport
signatures and raw streaming implementation locally, without network requests.
F14 remains incomplete/unchecked,14/40; no credentials, application edits by
agent, commits or pushes.

## F14 strict JSON decoder validated — 2026-11-27

Reviewed human-transcribed http_response_json.py without application edits.
Added nine tests for builtin decoded types, malformed JSON/UTF-8, duplicate
keys including escaped/nested keys, non-finite/unvisited numbers, depth32,
quoted brackets/escapes, 128-digit integers, exact65536-byte/lower budgets,
invalid inputs and fixed error displays. Corrected an overly strict generated
test assumption: a direct size rejection with no exception context does not
need context suppression. Complete backend suite:385 passed; sandbox:22 passed;
combined Ruff --no-cache and git diff --check passed. Independent QA passed
nine focused tests/Ruff with no blocker and a supplemental2801-case scanner
corpus plus unvisited-data checks (not persisted test methods). Bounded streaming
and content-encoding enforcement remain future transport responsibilities.
F14 remains unchecked, count14/40; no network, credentials, application source
edits by agent, commits or pushes.

## F14 pure assertion evaluator validated — 2026-11-27

Reviewed human-transcribed http_assertion_evaluator.py without application edits.
Added eight tests for status and HTTP-200 assertion failures, nested object/array
paths and literal numeric keys, missing/null/root-null, a 64-case strict scalar
matrix, safe summaries, numeric limits, unavailable/invalid inputs, ordering,
empty setup and bypass revalidation. Complete backend suite: 376 passed;
sandbox: 22 passed; combined Ruff --no-cache and git diff --check passed.
Independent QA passed eight focused tests/Ruff with no blocker; supplemental
121-case scalar oracle including integer boundaries/Unicode passed (not
persisted methods). Input must be bounded builtin decoded JSON; the evaluator
does not validate unvisited document parts. Decoder/transport remain pending.
F14 remains unchecked, accepted count14/40. No network, credentials, commits,
pushes or application source edits by agent.

## F14 operation-result correction validated — 2026-11-27

Inspected human-saved cross-result HTTP status agreement check. Complete
backend suite: 368 passed; sandbox: 22 passed; combined Ruff --no-cache and
git diff --check passed. Corrected one generated-test line length, not source.
Independent QA passed nine focused tests/Ruff and recommends unit acceptance
with no remaining blocker. This supersedes the failing operation-result
checkpoint below. F14 stays incomplete/unchecked; no evaluator, transport,
network requests, credentials, commits or pushes. All application source edits
remain human-transcribed.

## F14 operation-result consistency correction required — 2026-11-27

Reviewed human-transcribed http_operation_results.py without application edits.
Added eight outcome-model tests; complete backend suite passed 367 methods,
sandbox 22, combined Ruff --no-cache and diff checks. Independent QA ran eight
focused tests/Ruff and found contradictory response evidence was accepted:
enclosing status_code=200 with a status assertion reporting actual 201.
Added a ninth regression covering completed/assertion_failed contradictions;
both subcases fail before human correction. This supersedes the earlier
all-pass result as current validation. Require each status assertion's actual
scalar to match the enclosing response status. Fixed one generated-test setup
error (duplicate keyword), not application code. F14 remains unchecked; no
transport, evaluator, network, credentials, commits or pushes.

## F14 assertion-result consistency corrected — 2026-11-27

Reviewed the human's saved status-range/code and matched scalar-type/value
checks without application edits. Complete backend suite: 359 passed; sandbox:
22 passed; combined Ruff --no-cache and git diff --check passed. Independent QA
passed nine focused tests and Ruff and recommends unit acceptance with no
remaining blocker. This supersedes the failing result-model checkpoint below.
The model checks represented-result consistency, not actual HTTP responses.
The original closing comment about not comparing values should be read with
that distinction; actual response evaluation remains unimplemented. F14 stays
unchecked, overall acceptance 14/40. No network, credentials, commits or pushes.

## F14 result-model correction required — 2026-11-27

Inspected human-transcribed http_assertion_models.py without source edits and
added seven tests; initial complete backend suite passed 357 methods. Independent
QA ran the focused seven tests/Ruff and identified a blocking consistency gap:
a status result can report matched with null/non-status actual data. Known
contradictory JSON types/scalars can also claim matched. Primary added two
regression methods and reproduced 16 failing subcases across nine focused
methods. This supersedes the earlier passing checkpoint as current validation.
Required human correction: enforce actual integer HTTP status bounds/code
agreement and reject matched results contradicting known scalar types/values.
Sandbox 22 tests passed; combined Ruff --no-cache and git diff --check passed.
No evaluator or transport implemented; F14 remains unchecked, acceptance 14/40.
No application source edits by agent, network requests, credentials, commits
or pushes. Expected values remain internal scenario data; actual strings are
represented without their content.

## F13 accepted — scenario declaration/validation library, 2026-11-27

Independent custom QA recommends acceptance with no remaining blocker. F13 is
now checked within library scope: F01-F09, F13 and F29-F32 are accepted, **14/40**.
All 40 remain implementation targets; F10/F14/F15 are still unaccepted.

Human transcribed all eleven scenario application files under backend/app/.
Agent reviewed saved files without application edits and added 96 test methods
across eleven test files. Strict versioned models compose target/reset and
baseline declarations, Boolean changes, ordered HTTP declarations, synthetic
identity/trait contexts, typed assertions and bank/idempotency invariants.
Semantic validation revalidates complete input, checks exact process-local
registry binding, cohort and invariant references, request equality/order,
mutation-free retry measurement windows, declared verification and a fixed
Bank workload policy. Reuses F05/F06 states/edges and CandidateSequence.
Manual scenarios may revisit states; F09 automatic generation stays monotonic.

Reusable scenario_bank_fixtures.py builds schema-first/engine-first plans from
an explicit registered target and six supplied flag IDs. Tests verify identical
baseline/workload/invariants/final all-true states and reversed first two
transitions, with distinct sequence IDs. No live IDs are inferred. Construction
and validation never register a target, reset data or execute an operation.

Actual primary checks, independently repeated by QA:

- backend/: `.venv/bin/python -B -m unittest discover -s tests -q`: 350 passed.
- sandbox-app/: `../backend/.venv/bin/python -B -m unittest discover -s tests -q`:
  22 passed.
- root: `backend/.venv/bin/python -B -m ruff check --no-cache backend/app backend/tests sandbox-app`:
  passed; `git diff --check`: passed.

QA additionally checked fixture mapping order with nonsequential IDs. Earlier
unit supplemental checks are documented below, separate from persisted tests.
The Boolean/integer retry-equality bug discovered by QA is corrected by the
human and covered in both directions for True/1 and False/0. The unused import
was also corrected by the human. Existing TestClient/deferred malformed-model
warnings remain non-failing; new fixture tests avoid malformed-type warnings.

Local limits: ten selected flags/ten configuration changes, 32 HTTP operations,
42 total steps, 32 assertions per response/128 including baseline, 16 invariants,
eight identities/16 traits each, 16 path segments, 32 flat body fields, 8192
encoded request bytes, declared response cap 65536 bytes and timeout 1-10 seconds,
and 256 KiB serialized scenario content. Transport enforcement and raw input
size limits remain future input/executor responsibilities. Scalar equality
supports bounded string/signed-64-bit integer/Boolean/null, not floats or
compound comparisons. Workload routes initially support Bank only.

Scope limitations: no scenario API route or UI, HTTP executor, business invariant
evaluator, runner, SDK call, live integration or execution authorization. A valid
scenario/result is not a safety grant. Registry persistence/incarnation and
cohort-safe application state remain separate work. Null trait runtime semantics
are unresolved. Matching baseline declarations do not prove identical runtime
data; future runs must reset/verify application state and observe each effective
transition before advancing. F31 atomic conditional writes remain mandatory.

Next: guided F14 bounded HTTP/assertion execution, followed by F15 evaluation and
controlled-adapter F10 under the approved ordering. No dependencies installed,
credentials accessed, network requests or Flagsmith mutations performed. No
commits/pushes. The user's .gitignore modification remains untouched.

## F13 semantic service validated — 2026-11-27

Reviewed human-transcribed scenario_validation.py without application edits.
Added twelve tests for revalidation, exact/unknown registry targets, ambiguous
contracts, canonical mixed-direction graph paths, undeclared flags/broken prior
values, cohorts, Bank workload/control boundaries, required verification,
invariant composition and the ten-flag graph ceiling. Complete backend suite:
342 passed; sandbox: 22 passed; combined Ruff --no-cache and git diff --check
passed. Existing warnings remain non-failing. Independent QA passed twelve
focused tests/Ruff with no blocker; supplemental oracle checked 31 repeated/
mixed-direction paths (not persisted methods). Manual declared paths can revisit
states; F09 automatic generation remains monotonic. Validation results are not
execution tokens, target availability evidence or authorization. Reusable Bank
fixtures and final F13 QA/acceptance remain pending. No application source edits
by agent, network operations, credentials, commits or pushes.

## F13 typed retry comparison corrected — 2026-11-27

Inspected the human's saved comparison of (field name, scalar type, value)
tuples. All four Boolean/integer mismatch regressions now pass. Complete
backend suite: 330 passed; sandbox: 22 passed; combined Ruff --no-cache and
git diff --check passed. Independent QA independently passed nine focused
tests and Ruff, recommending helper acceptance with no remaining blocker.
This supersedes the failing invariant-reference checkpoint below. Full scenario
validation/fixtures and F13 acceptance remain pending. No application source
edits by agent, network operations, commits or pushes.

## F13 invariant-reference correction required — 2026-11-27

Reviewed human-transcribed scenario_invariant_validation.py without source edits.
Added eight reference/order/window tests; complete backend suite initially
passed 329 tests. Independent QA passed these eight tests/Ruff but found a
blocking typed-equality defect in the agent-supplied body comparison: Python
model equality treats True/1 and False/0 as equal, accepting different JSON
requests as identical retries. Primary agent persisted a ninth regression
covering both pairs in both directions and reproduced all four failing subcases.
Latest focused result: nine methods run, four subcase failures. This supersedes
the earlier all-pass result as current validation status. Sandbox 22 passed;
combined Ruff --no-cache and git diff --check passed. Human source correction
must include scalar types when comparing request bodies. No source correction
performed by agent. F13 remains incomplete and unchecked. No network, commits
or pushes.

## F13 whole-document structure — 2026-11-27

Reviewed human-transcribed scenario_models.py without application edits. Added
eight tests for composed JSON round trips/defaults, invariant identity/definition
duplicates and limits, aggregate 128-assertion boundary including baseline,
256-KiB serialized document rejection, unknown version/execution fields,
required parts, aliasing, immutability, outer revalidation and iterator guards.
Complete backend suite: 321 passed; sandbox: 22 passed; combined Ruff --no-cache
and git diff --check passed. Corrected two generated-test line lengths only.
Existing warnings remain non-failing. Independent QA passed eight focused tests
and Ruff without a blocker. Supplemental reversed-check duplicate and deeply
nested bypass checks passed (not persisted methods). Raw input bounds and
semantic validity remain separate from structural parsing.
Semantic/registry validation and reusable Bank fixtures remain incomplete.
F13 remains unchecked; no network operations, application edits by agent,
commits or pushes.

## F13 ordered-step unit validated — 2026-11-27

Reviewed human-transcribed scenario_steps.py without application edits. Added
eight tests for order/JSON/union preservation, cross-kind duplicate IDs, exact
10-transition/32-HTTP/42-total bounds, malformed nested declarations, repeated
HTTP definitions with distinct IDs, collection guards, immutability and bypass
revalidation. Complete backend suite: 313 passed; sandbox: 22 passed; combined
Ruff --no-cache and git diff --check passed. Existing warnings remain non-failing.
Independent QA passed eight focused tests/Ruff with no blocker; supplemental
408-case budget grid matched the expected predicate (not persisted methods).
Complete scenario validation must revalidate input and enforce continuity,
cohort/target references and invariant relationships. F13 remains incomplete
and unchecked. No application source edits by agent, network, commits or pushes.

## F13 baseline import correction validated — 2026-11-27

Inspected the human's removal of the unused Field import. Eight focused
baseline tests, combined backend/sandbox Ruff --no-cache and git diff --check
pass. Prior complete regression results remain 305 backend and 22 sandbox
tests passed; no functional changes followed those runs. This supersedes the
pending lint correction below. Independent QA already found no functional
blocker. Baseline declaration unit accepted incrementally; F13 remains
incomplete and unchecked. No application source edits by the agent.

## F13 baseline unit — import correction pending, 2026-11-27

Reviewed human-transcribed scenario_baseline.py without application edits.
Added eight test methods for target UUID/JSON contracts, allowlisted destination
and path restrictions, nested legacy-contract bypass revalidation, baseline
round trips, required evidence/configuration, mandatory reset and immutability.
Complete backend suite: 305 passed; sandbox: 22 passed; git diff --check passed.
Combined Ruff reports one F401: unused pydantic.Field in scenario_baseline.py,
present in the agent's supplied implementation. Human correction is to remove
Field from that import; no application source correction performed by agent.
Independent QA passed eight focused tests with no functional blocker; acceptance
awaits the known lint correction. Registry binding is not yet implemented.
F13 remains unchecked and incomplete; no
execution, network requests, credentials, commits or pushes.

## F13 invariant declaration unit — 2026-11-27

Reviewed human-transcribed scenario_invariants.py without application edits.
Added eight methods testing bank-check canonicalization and JSON round trips,
known/nonempty/unique checks, strict required total bounds, all six repeated
idempotency-reference pairs, union tags, unsafe fields, evaluation contexts,
aliasing, immutability and bypass revalidation. Complete backend suite: 297
passed; sandbox: 22 passed; combined Ruff --no-cache and git diff --check passed.
Corrected one generated-test line length. Existing warnings remain non-failing.
Independent QA independently passed eight focused tests/Ruff with no blocker;
supplemental checks covered all 63 nonempty bank-check subsets, reverse ordering
and JSON round trips (not persisted methods). Composition must enforce invariant
limits, unique IDs/definitions, reference existence, cohorts and retry ordering.
F15 must independently evaluate business facts. Neither F13 nor F15 is accepted
by these declarations. No network operations, commits or pushes performed.

## F13 HTTP declaration unit — 2026-11-27

Reviewed human-transcribed scenario_http.py without application source edits.
Added nine test methods covering canonical bodies/JSON round trips, relative
paths and methods, GET body/duplicate-field rejection, exact 8192-byte encoded
boundary and Unicode escaping, strict resource limits, required verification
assertions, unknown transport/execution fields, aliasing and nested bypass.
Complete backend suite: 289 passed; sandbox: 22 passed; combined Ruff --no-cache
and git diff --check passed. Corrected one generated-test line length only.
Existing warnings remain non-failing. Independent QA passed nine focused tests
and Ruff, recommending unit acceptance without a blocker. Supplemental checks
rejected seven unsafe/control-character paths and a bypass-constructed invalid
timeout (not persisted test methods). Relative path syntax is not route
authorization; final composition/execution must enforce target/cohort bindings,
reset/configuration boundaries and aggregate budgets. F14 must enforce the
declared encoding, streamed response limits and redirect rejection.
No HTTP executor, runner, API/UI or live integration implemented; F13 remains
unchecked. No network requests, credentials, commits or pushes.

## F13 identity declaration unit — 2026-11-27

Reviewed human-transcribed scenario_identities.py without modifying application
source. Added eight regression methods for trait canonicalization/round trips,
duplicate cohorts/identifiers/traits, bounds, strict types, tagged evaluation
contexts, input aliasing, immutability, nested revalidation and iterator guards.
Complete backend suite: 280 passed; sandbox: 22 passed; combined Ruff --no-cache
and git diff --check passed. Existing warnings remain non-failing.
Independent QA passed eight focused tests and Ruff with no blocker; additional
six-permutation canonicalization and bypass-context checks passed (supplemental,
not persisted methods). Null trait execution semantics remain unresolved;
initial sandbox execution stays environment-default only until cohort state
isolation exists. Final composition must validate declared cohort references.
F13 remains unchecked; no execution, API/UI/live integration, application source
edits by the agent, network requests, commits or pushes.

## F13 assertion declaration unit — 2026-11-27

Reviewed human-transcribed scenario_assertions.py without application edits.
Added eight methods in tests/test_scenario_assertions.py covering tagged union
selection, JSON round trips, exact scalar types, bounded literal paths, missing
and unknown fields, status/ID limits, duplicates, collection guards, input
aliasing, immutability and nested bypass revalidation. Complete backend suite:
272 passed; sandbox: 22 passed; combined Ruff --no-cache and git diff --check
passed. Corrected one line-length issue in generated tests. Existing warnings
remain non-failing. Independent QA recommends accepting this declaration unit
with no blocker, independently passing eight focused tests and Ruff. Its
supplemental oracle covered 49 typed duplicate combinations and rejected a
bypass-constructed Boolean path segment; these are not persisted test methods.
Future evaluation must distinguish missing/null, exact scalar types and object
key "0" versus array index 0. Scenario composition must enforce verification
assertions and aggregate budgets. F13 remains
unchecked: these are declarations only, without HTTP evaluation, execution,
API, UI or live integration. No network requests, commits or pushes performed.

## F13 configuration unit validated — 2026-11-27

Reviewed the human-transcribed scenario_configuration.py without editing it.
Added ten regression methods in tests/test_scenario_configuration.py covering
F05 canonical compatibility, JSON round trips, bounds, exact scalar types,
duplicate IDs, iterator rejection, input aliasing, frozen nested data, unknown
fields, nested validation bypass and bidirectional/no-op change declarations.
Complete backend suite: 264 passed; sandbox suite: 22 passed; combined Ruff
with --no-cache and git diff --check passed. Corrected one line-length issue
in agent-generated tests only. Existing non-failing warnings remain.
Independent QA accepted this configuration unit with no blocker, independently
running ten focused tests and Ruff. Supplemental QA matched 31 configurations
across zero to four flags against F05 after JSON parsing and checked two JSON
type rejections. These supplemental checks are not persisted test methods.
Future scenario entry points must revalidate complete input before conversion;
direct conversion of bypass-constructed models is not a validation boundary.
Full F13 remains incomplete and unchecked. No API/UI/execution/live integration
added, no network operations,
application source edits by the agent, commits or pushes.

## Guided F13 started — 2026-11-27

The human approved continuing scenario/assertion/invariant work and controlled
execution while retaining F31's atomic CAS requirement. Approved directions and
the restored Guided Implementation workflow are in DECISIONS.md. No live
mutation or administrative operation is authorized.

Inspected F13 acceptance, target registration, Boolean state/graph/sequence
contracts, safety libraries and Bank Sandbox endpoints. First transcription
unit is the strict Boolean scenario configuration boundary; remaining scenario
composition, validation, reusable matched-history fixtures and tests follow
after reviewing the human's saved file. No F13 application source has been
written by the agent and no F13 acceptance is claimed. F13 remains unchecked;
accepted catalog count remains 13/40. API/UI/live integration are not supplied
by this first library unit. No network operations, commits or pushes performed.

Pre-transcription baseline checks: complete backend unittest suite 254 passed;
complete sandbox unittest suite 22 passed; combined Ruff with --no-cache and
git diff --check passed. Existing non-failing warnings remain. These validate
the existing implementation, not the proposed F13 source. F13 tests and
independent completion QA await actual saved application files.

## Bank Sandbox preservation checkpoint — 2026-11-27

Reviewed the sandbox implementation, tests and all working-tree documentation
changes before the human-authorized commit/push checkpoint. Reran 254 backend
tests and 22 sandbox tests successfully with the existing virtual environment.
Combined Ruff (`--no-cache`) and `git diff --check` passed. The standalone
`python -B -m bank_sandbox.demo` command passed using self-cleaning temporary
databases: matching baselines/final flags and divergent persistent ledgers.
Existing non-failing TestClient and deliberate malformed-model warnings remain.
No dependencies installed, credentials accessed or Flagsmith operations made.
The user's separate `*.restoration.lock` Git ignore addition is preserved and
excluded from this sandbox commit. Catalog acceptance remains 13/40.

## Vultur Bank Sandbox — 2026-11-26

Implemented the minimum separate FastAPI/SQLite target under `sandbox-app/`
with explicit human authorization for Supervised Agent Implementation from a
remote mobile session. Human manual transcription was waived for this task.
F01–F09 and F29–F32 remain the only accepted catalog features: **13/40**.
The sandbox is supporting infrastructure, not F10/F11/F15 acceptance.

Implemented: two fixed fictional accounts, integer-cent transfers, atomic
balance/ledger updates, pending reservations and explicit settlement, transaction
idempotency, deterministic full reset, six persisted mock flags, cached-balance
observation and independent business consistency checks. The SDK-shaped
`is_feature_enabled` Protocol is tested with a synthetic evaluated flag set;
the real SDK is not used. Official Python SDK method shape checked against
https://docs.flagsmith.com/integrating-with-flagsmith/sdks/server-side?language=python.
No live SDK compatibility, freshness, identity or segment behavior claimed.

Main demonstration executed through real in-process HTTP handlers and temporary
SQLite files: identical `bank-v1` baselines, identical final all-true six flags
and the same 1,000-cent Alice-to-Bob request. Schema-before-engine activation
produces two ledger entries summing to zero; engine-before-schema produces one
credit entry summing to +1,000 cents. Both account totals stay 150,000 cents;
the defective run fails ledger conservation, account reconciliation and exact
transaction-posting checks. Each outcome is verified unchanged after closing
and reopening the application/database. BANK-HISTORY-001 intentionally persists
a stale ledger writer during the defective order and omits its debit posting.
Flag rollback leaves the defect in data; explicit synthetic reset repairs the
baseline. Educational comments and `sandbox-app/README.md` explain why SQL
atomicity and a matching final flag vector do not establish business correctness.

Actual local validation:

- From `backend/`: `.venv/bin/python -B -m unittest discover -s tests -q`
  — **254 passed**, unchanged backend regression suite.
- From `sandbox-app/`: `../backend/.venv/bin/python -B -m unittest discover -s tests -q`
  — **22 passed**. Covers deterministic reset, durable divergent histories,
  idempotency/conflicts, disabled-guard duplicates, reservations/settlement,
  concurrent writers, synthetic fraud/limits, cached balances, capacity, SQL
  rollback before and after debit insertion, payload redaction, private/unrelated
  database protection, Host/Origin/JSON guards, duplicate headers and streamed
  oversized bodies. Tests prohibit socket connections and use temporary files.
- Repository root: `backend/.venv/bin/python -B -m ruff check --no-cache backend/app backend/tests sandbox-app`
  — **passed**. `git diff --check` — **passed**.
- Executed `bank_sandbox.demo.demonstrate` separately; reported same_baseline=true,
  same_final_flags=true and divergent_persistent_ledger=true, with the ledger
  counts/sums above. Also executed `python -B -m bank_sandbox.demo` with its JSON
  output parsed and assertions checked; the published CLI demonstration passed.
- Independent custom `qa` subagent actually invoked and completed read-only
  review. Independently reran **22 sandbox tests**, combined Ruff and diff
  checks; recommends accepting the minimum mock sandbox with no blocker.
  Its four suggested regressions were persisted and independently rechecked.

First sandbox test run passed 18 tests but exposed unclosed test database
connections; these were corrected with explicit closing. Final runs have no
such warning. Existing non-failing TestClient deprecation warning remains;
the backend's deliberate malformed-model serializer warning also remains.
No dependency upgrade was made to suppress warnings.

Observed environment, not a locked clean-install claim: Python 3.13.9,
SQLite 3.51.0, FastAPI 0.165.0, Starlette 1.10.0, Pydantic 2.14.4,
HTTPX 0.28.1, Uvicorn 0.54.0 and Ruff 0.17.6. No dependencies installed.
Run instructions reuse `backend/.venv` and bind to `127.0.0.1:8003` with one
worker. No long-running process or listening server was started by this task.
Validation covers ASGI HTTP in-process, not a real socket/server smoke test.

Safety: dedicated private synthetic SQLite file with application marker,
8 KiB actual request body limit, two accounts and at most 1,000 transactions
between resets. No environment/key loading, network integration, real bank
service or Flagsmith mutation. Database path/parent directory and local writers
must be trusted; local Host/Origin guards are not authentication. Pending
submissions reserve funds and enforce fraud/amount policies on acceptance;
settlement uses current schema/engine flags. See the README for explicit limits.

Preserved the user's existing `.gitignore` addition `*.restoration.lock`
byte-for-byte. Existing security restrictions, hooks, QA definitions, backend
source/tests and all 40 feature acceptance rows remain unchanged. No credentials
accessed, external administrative action, paid infrastructure, GitHub Actions,
automatic commit or push. Agent changes are the new sandbox and shared docs.

Handoff: the Bank reset/observation routes now exist in source and have real
in-process tests; this supersedes older statements below calling them
unimplemented. F03 registration and actual loopback listener integration remain
separate from this evidence. Next connect controlled runner/scenario adapters
to this target under approved scope. Real Flagsmith execution still requires
verified write/atomic-conditional contracts, trusted target identity after
restart, mandatory F29/F30/F32 write safeguards and F31 invocation. Do not
infer live readiness or new feature acceptance from this mock demonstration.

## Previous accepted-library summary and historical evidence

F01–F09 and F29–F32 accepted within the documented local scopes (13/40). F10–F28 and F33–F40 remain unaccepted. Prior learning sandbox: Docker self-hosted Flagsmith, Python SDK boolean and integer remote config reads, Management API GET projects HTTP 200. Agent harness instructions, custom skill, Docs MCP and QA delegation validated for both agents; Codex audit and blocking hook validated. Hook configuration and shared log observed, exact source/blocking not independently verified. Backend regression tests and human-reported live F01/F02/F04 evidence are recorded below.

## Repository migration — 2026-11-25

Approved identity and constraints synchronized across instructions, shared context, branding/design documents, roadmap, both Flagsmith skills and both QA definitions. Hook message now names Vultur Shift; legacy sentinel remains unchanged. All 40 feature rows (IDs, priorities, acceptance criteria) and unchecked statuses are unchanged. No application features completed.

Local validation using Python standard library and Git:

- Python validation script: TOML parsing of Codex config/QA, JSON parsing of shared hook settings, AST parsing of both Python hooks passed.
- Baseline comparisons: skills byte-identical; all 40 feature rows and FEATURE_STATUS.md unchanged; Codex config, both shared hook configurations and audit implementation unchanged.
- Direct security.py subprocess checks: ordinary input returned 0; legacy sentinel returned 2 with the Vultur Shift label. No supplied command executed.
- Static discovery: CLAUDE.md imports AGENTS.md; AGENTS.md references existing PROJECT_CONTEXT.md, STATUS.md and FEATURES.md; both QA definitions reference shared context.
- `git diff --check` passed; tracked Git diff and baseline diffs for existing untracked documentation reviewed. Fifteen files modified by this migration. Original security/restriction sections preserved verbatim.

A documentation-writing shell call containing the literal legacy sentinel was blocked by the live PreToolUse hook with the new label. The documentation was then written without the sentinel text. Hook policy and wiring were not changed.

Limits: no application tests, fresh main-agent sessions, MCP connectivity or Flagsmith checks performed. audit.py was not directly invoked or independently tested; automatic hook execution may occur during shell calls. Prior harness evidence above remains historical. Claude live blocking remains unverified. Runtime resource usage is not measured.

Existing work preserved: AGENTS.md was already modified; README.md, docs/ and .env.example were already untracked. No dependencies installed, credentials accessed, environments modified, application features implemented or commit created.

## Blockers and handoff

The stack and modular monolith are approved. F03 registration declarations are implemented and validated: an allowlisted target origin, a POST reset path and a GET observation path. These are metadata contracts only; the Bank Sandbox execution/request-response protocols and actual reset/observation endpoints remain unimplemented or unverified. Safety/recovery execution contracts, remaining feature routes, exact dependency versions and broader resource budgets remain proposed or undefined. Dependency version locking and final license selection remain tasks before the public release; MIT is proposed, not selected. Official hackathon rules/deadline still need verification.

Current next implementation candidate: F10 through Guided Implementation using controlled injected adapters. Before live execution, resolve trusted target identity after restart and verify actual Flagsmith read/write and atomic conditional-write contracts. No live mutation is authorized. F09 is accepted as a pure candidate-sequence generator. F10 remains unimplemented; exact safety/recovery contracts must be agreed before execution. External contracts require official sources; live credentials, environments and infrastructure changes require separate authorization. All 40 features remain targets.

## Independent custom QA review

The custom Codex QA subagent reviewed the migration read-only using the updated QA definition. No blocking or high-severity findings. One low-severity wording issue was corrected: audit.py was not directly invoked or independently tested, rather than claiming no automatic audit invocation occurred.

QA independently confirmed syntax parsing, identical skills, unchanged F01–F40 rows/statuses, preserved security restrictions and harness wiring, expanded QA responsibilities, consistent product decisions and static context discovery. Fresh custom QA role instructions were observed in this review; fresh main Codex and Claude sessions remain untested. No application acceptance claimed.

## Historical checkpoint — initial configuration scaffold (2026-11-25)

Codex generated approved repetitive scaffolding: backend/pyproject.toml, app/__init__.py, app/main.py and app/config.py. GET /health returns {"status": "ok"} as process liveness only; no Flagsmith request or configuration loading occurs. Both configuration validation and environment mapping remain human TODO exercises with explicit NotImplementedError guards. No F01–F04 acceptance claimed; all 40 targets remain unchecked.

Current Python: 3.13.9. Existing distributions: Pydantic 2.12.4, HTTPX 0.28.1, Pytest 8.4.2, Ruff 0.12.0. FastAPI and Uvicorn are absent from this interpreter. Nothing installed. Dependency declarations are not a tested lockfile; exact compatible versions remain to be selected after approved installation/testing.

Actual checks:

- Standard-library AST parsing of backend Python files and tomllib parsing of pyproject.toml: passed.
- `python3 -m ruff check backend`: passed.
- Direct checks using Settings() and load_settings({}): both raised the intended NotImplementedError; no real environment or credential values read.
- `git diff --check`: passed.
- Health endpoint runtime/HTTP test blocked by missing FastAPI; no server started or Pytest results claimed.

Human-reported prior observations, not rerun in this task: self-hosted Flagsmith at http://localhost:8000, API base /api/v1/; GET /api/v1/projects/ with Authorization: Api-Key returned HTTP 200 and a JSON array containing Sandbox, project ID 1, organisation ID 1. Python SDK boolean and integer remote configuration reads succeeded. Environment retrieval, feature-state retrieval and writes remain unverified. These IDs are historical context, not a mutation allowlist or credential isolation guarantee.

Handoff: implement validate_local_configuration first, then load_settings with synthetic mappings. Review URL restrictions, finite bounded timeout, missing versus empty key, defaults and secret exclusion before any outbound adapter is implemented. No dependencies, secrets, Flagsmith environments, frontend or Bank Sandbox changed. No commit created.

## F01 — Guided Implementation and repeatable tests

The human manually implemented app/config.py, app/integrations/flagsmith.py and the GET /api/connection route in app/main.py using Codex guidance. Codex inspected the saved files, identified and helped correct decorator, URL attribute, missing credential-check and import errors, and ran synthetic configuration/adapter/route checks. No application source was edited by Codex in this test-scaffolding step.

Codex added backend/tests/test_config.py, test_flagsmith.py and test_routes.py. Tests cover defaults, environment allowlisting, loopback URL validation, timeout bounds, key validation/exclusion, GET path/authentication, missing-key early exit, status handling, redirect rejection, malformed responses, timeout/transport errors, safe route results and redacted configuration errors. Mocked adapter/route tests block real HTTP transport; route dependencies use synthetic mappings instead of the real environment.

Verified commands from backend/:

- `.venv/bin/python -m unittest discover -s tests -v`: 20 test methods passed, including table-driven subcases (17 initially, then three QA-driven additions).
- `.venv/bin/python -m ruff check app tests`: passed after correcting two long lines in generated tests.

Pytest is absent from the current .venv. Tests use standard-library unittest, which Pytest can also collect later; no dependency installation performed. The installed FastAPI/Starlette TestClient emits an HTTPX deprecation warning but the route tests pass. No dependency change made to suppress it.

GET /health is now verified in-process. GET /api/connection returns HTTP 200 with connected/code for completed diagnostics, including unavailable/missing-credential results; invalid configuration returns HTTP 503 with fixed detail invalid_configuration. No keys or raw upstream bodies are returned. These are in-process/mocked observations, not live Flagsmith acceptance. F01 remains unchecked; all other feature IDs/criteria are unchanged. No credential access, live request, flag mutation or commit performed.

### Independent F01 QA and final regression result

The custom QA subagent independently reviewed app source/tests and ran the initial 17-test suite, Ruff and diff checks. No blocking correctness or credential-disclosure defect found for the minimal local connector. Low-severity findings: stale documentation (updated, with initial scaffold evidence explicitly marked historical) and missing invalid-header regression coverage (added). Further regression tests now verify trailing-slash URL construction, disabled proxy/redirect options, and the route composed with the actual adapter using MockTransport. Final suite: 20 tests passed; Ruff passed.

Limits retained: HTTPX timeouts are phase/inactivity limits, not an overall wall-clock deadline; responses are buffered without a body-size cap. No claim of a hard total-time or memory bound. The array-of-objects response check reflects the observed sample only. Fresh live Flagsmith verification is still required before F01 acceptance; no credential or environment access by the agent is authorized by these mocked tests.

Next human action: run the local read-only adapter check against the isolated learning instance using a privately entered management key. Report only connected/code, never the key or raw upstream response. Do not advance to F02 until F01 live evidence and final QA acceptance are recorded.

## F01 live verification — human-reported evidence

The human ran the provided read-only adapter script against the configured local Flagsmith instance and reported connected=True with code=connected. This is human-reported live evidence, not an agent-observed network response. The agent did not access the management key or make a live request. The current adapter reports connected only after HTTP 200 and a JSON array of objects; no environment discovery, feature-state retrieval or write capability is implied.

After this report, `.venv/bin/python -m unittest discover -s tests -q` from backend/ passed all 20 tests. Final independent QA acceptance review completed. F01's live adapter behavior and in-process route composition are covered separately; the HTTP route was not tested live against Flagsmith.

### Final F01 acceptance

The custom QA subagent independently reran all 20 tests and Ruff successfully, reviewed the added regressions, and found no remaining blocker for F01 on the configured local learning instance. F01 is accepted based on the human-reported successful live adapter result plus automated/mocked configuration, adapter and route evidence. FEATURE_STATUS.md updated only for F01. Earlier pending statements above are historical checkpoints superseded by this acceptance.

F02–F40 remain unchecked. Environment/feature-state retrieval, pagination/version compatibility and write operations remain unverified. Next: inspect official documentation or a version-matched local schema before providing the first F02 implementation section. Keep the Guided Implementation workflow: human types application code, agent reviews and tests; no silent application source edits.

## F01 re-verification and F02 contract inspection

At the human's request, rechecked F01's acceptance criterion (connect to configured self-hosted instance and report actual connectivity without revealing keys). Current evidence remains: human-reported live connected=True/code=connected; agent-run 20 regression tests; independent QA approval for this configured local learning instance. Re-ran `.venv/bin/python -m unittest discover -s tests -q`: 20 tests passed; `.venv/bin/python -m ruff check app tests`: passed. The existing non-failing TestClient deprecation warning remains. F01 checkbox retained; F02 remains unchecked.

Read-only unauthenticated inspection of the installed instance's /api/v1/docs/ identified /api/v1/swagger.json. Retrieved and inspected that schema without management credentials or resource enumeration. OpenAPI 3.1.0; info.version is v1 (API version, not application release). Schema SHA256: d53ec32a86840b35b49c009007df85068f3e3a1b6c25198d6413db105fa5c8ae. Exact application image/release remains unverified; Docker metadata query was blocked by sandbox access and was not retried because installed-schema verification suffices for this step.

Verified installed schema contracts for F02:
- GET /api/v1/projects/: array of ProjectList objects; fields include integer id/organisation and string name.
- GET /api/v1/environments/?project={project_id}&page={page}: paginated object containing count/results and next/previous links; environment fields include id/name/project and api_key. The future public projection must omit api_key and all unspecified fields.
- GET /api/v1/projects/{project_pk}/features/?environment={environment_id}&page={page}: paginated feature definitions with environment_feature_state. The environment filter is an integer ID. FeatureStateSerializerSmall declares id, enabled, feature_state_value, environment, identity and feature_segment. Value types declared here: string/integer/boolean/null.

Schema verification is not an authenticated runtime test of those discovery operations. Do not infer undocumented response forms or enabled capabilities. Use the verified feature-context route to avoid an environment key in a path. Future pagination must have a hard page budget and reconstruct local page requests rather than blindly following upstream next URLs. Public responses must use explicit field allowlists; no credentials, environment keys, raw responses or unreviewed remote values.

F02 first human coding step: extract the existing connector's GET/JSON/error logic into one reusable private helper in app/integrations/flagsmith.py, preserving check_connection behavior. Agent provides source for transcription only; application file remains unchanged until the human types it. No F02 application code or feature acceptance claimed yet.

## F02 checkpoint — shared connector and project discovery

Inspected the human's saved shared _get_json refactor and ProjectSummary/list_projects implementation. F01's 20 regressions and Ruff passed. Seven additional mocked helper scenarios verified path restrictions and query construction. Added backend/tests/test_discovery.py with four test methods for project field projection/redaction, empty results, invalid responses and authentication errors. Full suite now passes 24 test methods; Ruff passes. No live request, credential access or application source edit by the agent.

Next human coding section: environment discovery using one upstream page per call, explicit integer project/page arguments, and a safe public page result that exposes only environment id/name/project plus count/page/has_next. Never expose api_key or upstream pagination URLs. This one-page design bounds each call to one request and avoids blindly following next links. Installed schema verified; authenticated environment retrieval remains pending. F02 stays unchecked.

## F02 checkpoint — environment discovery validated with mocks

Inspected the human's saved EnvironmentSummary, private page response, public EnvironmentPage and list_environments implementation. Added four environment regression methods covering explicit page/project query parameters, one request per call, exclusion of api_key and upstream URLs, empty final pages, rejected arguments, malformed envelopes and cross-project responses. Full unittest suite: 28 methods passed; Ruff passed. No application source modified by the agent, credentials accessed or live discovery requests made. F02 remains unchecked.

Next section: feature discovery response models. Public results will expose feature IDs/names, enabled state and remote-value type; raw remote configuration values stay internal and excluded from serialization because they may contain secrets. Unknown/unavailable environment state must remain distinguishable from disabled. Fetching and projecting the installed feature-context route follows after these models are reviewed.

## F02 checkpoint — feature discovery validated with mocks

Inspected the human's saved feature_models.py and feature_discovery.py. Added five regression methods covering the installed feature-context query, safe projections, exact string/integer/boolean/null type labels, unavailable versus disabled state, key/value/link exclusion, single-page requests, invalid arguments, malformed responses and mismatched project/environment/override context. Full suite: 33 test methods passed. Ruff passed after shortening one generated test line. No application source modified by the agent, credentials read or live discovery requests made.

Next human coding section: expose project/environment/feature discovery through typed GET routes and convert FlagsmithReadError to fixed safe HTTP errors. F02 remains unchecked until route tests, independent QA and human-run live read-only discovery evidence are complete.

## F02 checkpoint — discovery routes and regression suite

Inspected the human's saved GET /api/projects, /api/environments and /api/features routes and shared FlagsmithReadError handler. Added five route regression methods covering missing credentials, invalid query rejection, safe error status mapping, redacted invalid configuration and all three routes composed with their actual adapters via MockTransport. Current suite: 38 unittest methods passed; Ruff passed after shortening two generated test lines. Existing non-failing TestClient warning remains. No application source edited by the agent.

Discovery responses return explicit project/environment summaries and feature state availability, enabled flag and remote-value type; raw configuration values, environment keys and upstream pagination URLs are excluded. Each environment/feature call reads a single page with explicit page number. Discovery failures use fixed detail codes (missing credentials/rate limit 503, timeout 504, other upstream failures 502); invalid query parameters return 422. F01 diagnostic semantics remain unchanged.

Independent custom F02 QA requested. F02 remains unchecked pending review and human-run live read-only verification against the local installation. No credentials accessed, real process environment read by tests or live discovery request performed by the agent.

### Independent F02 QA — ready for live verification

Custom QA independently ran the 38-test suite, Ruff and diff checks and reviewed actual source plus the installed schema. No blocking or high-severity defect found. One useful test addition was recommended: persisted unsupported-path regression. Added it; final suite now passes 39 methods, and Ruff passes. No application code changes by the agent.

Acceptance limitation: an empty or entirely unavailable feature page alone does not prove environment/project membership or actual state discovery. The human live check must select an environment from the selected project's safe environment listing and observe at least one available feature state where existing sandbox data permits. Do not create or modify data to manufacture acceptance. If no state is available, record that as incomplete evidence. F02 remains unchecked.

## F02 live acceptance — human-reported evidence

The human ran the corrected interactive `python -c` verification using the actual FastAPI routes in TestClient and live local Flagsmith. The earlier heredoc command failed at input() because stdin contained the script; its successful project read was partial evidence only. The corrected command completed all three discovery reads.

Observed safe output supplied by the human:
- Project: Sandbox, id 1, organisation 1.
- Environments: count 2, page 1, has_next False; Development id 1 and Production id 2, both project 1. These are listed metadata, not a write allowlist.
- Selected Development id 1 for feature discovery. No Production feature-state request was made by the provided script.
- Features: count 2, page 1, has_next False; dark_mode id 1, state_available True, enabled True, value_type null; max_login_attempts id 2, state_available True, enabled True, value_type integer.
- Final message: F02 live discovery passed. Raw values, environment keys and management credentials were absent from the public result supplied.

This live result is human-reported and was not independently reproduced by the agent. Current local regression recheck: 39 unittest methods passed; Ruff passed. Independent QA previously found no blocking defect; its acceptance condition of selecting a returned environment and observing available feature states is now satisfied. F02 is accepted for this local setup with its deliberate redaction policy, one-page-per-call design and installed-schema contracts. F01 remains accepted; F03–F40 remain unchecked. Prior pending statements above are historical checkpoints superseded by this section.

Remaining limits: raw configuration values intentionally withheld; writes, identity/segment evaluations and multivariate outcomes remain unverified. Exact installed application release is unverified (installed schema fingerprint is recorded). HTTPX phase/inactivity timeouts are not a total deadline; no response size cap. TestClient deprecation warning remains non-failing. No agent credential access, live authenticated request, configuration mutation, application source edit or commit in this acceptance step.

Handoff: next is F03 Target Registration. Continue one manageable source section at a time for human transcription, then inspect actual implementation and tests. Keep registration separate from executing HTTP operations; reset/observation protocols remain proposals until defined.

Final custom QA recommendation after the live report: accept F02 for the configured local instance. QA explicitly distinguishes its earlier independent 38-test/Ruff verification from the primary agent's latest 39-test/Ruff run and the human-reported live result. Listing Production metadata does not authorize modifying that environment.

## 2026-11-26 — F02 revalidation and F03 start

Revalidated F02 acceptance evidence: human-reported live route-to-Flagsmith discovery for Sandbox project 1 / Development environment 1, available dark_mode and max_login_attempts states, safe public projections, prior independent QA acceptance. Reran `.venv/bin/python -m unittest discover -s tests -q`: 39 methods passed; `.venv/bin/python -m ruff check app tests`: passed. TestClient deprecation warning remains non-failing. No new authenticated live requests or credential access by the agent. F02 stays accepted; F03 remains unchecked.

F03 acceptance criterion inspected: register an allowed local HTTP target and reset/observation contracts; reject unapproved destinations. First proposed source section for human transcription: app/targets.py with typed, immutable registration declarations. Initial target-origin policy is an explicit local Bank Sandbox allowlist (http://127.0.0.1:8003 and http://localhost:8003), independent of the Flagsmith instance setting. Paths must be plain relative endpoint paths; reset is declared POST and observation GET. Example /reset and /observe paths are proposed target contracts, not verified existing Bank Sandbox endpoints.

Registration must store declarations only: no HTTP requests, reset execution, availability claim, Flagsmith key handling or feature-flag authorization. Target registration and Flagsmith write allowlisting remain separate. Future target execution must revalidate destinations at use time; F29 write authorization is unimplemented. Existing HTTP adapter is not invoked during registration. No target source created by the agent; human typing/review comes next.

## F03 checkpoint — target contracts validated

Inspected the human's saved app/targets.py. Added six unittest methods covering approved local origins and normalization, rejected alternative destinations/ports/credentials, path escapes and control characters, fixed method declarations, rejection of authorization/credential fields, names and nested immutability. Full suite: 45 methods passed; Ruff passed. No HTTP requests or application source edits by the agent. F03 remains unchecked because no registration store or routes exist yet.

Next human coding section: app/target_registry.py, a bounded process-local registry with UUID identifiers, idempotent identical registrations, conflict detection for changed declarations at the same origin, and a lock around shared state. Store one declaration per allowlisted origin, so the fixed origin allowlist also bounds registry size. This deliberately stores metadata only and does not persist across restarts; no target availability, reset execution or Flagsmith authorization is implied. Future application routes will use the existing FastAPI instance without depending on Flagsmith credentials.

## F03 checkpoint — registry validated

Inspected the human's saved app/target_registry.py. Added six regression methods covering register/get/idempotent duplicates without HTTP, conflicting declarations preserving original state, unknown IDs, independent list snapshots and registry instances, revalidation of bypass-created models (including nested paths), and concurrent duplicates using two short-lived threads. Full suite: 51 test methods passed; Ruff passed. Only the existing non-failing TestClient deprecation warning remains. No target/Flagsmith requests, credentials or application source edits by the agent.

Next human coding section: add target register/list/get routes to the existing FastAPI app using a process-local registry dependency, independent of get_settings and Flagsmith adapters. POST will require application/json and reject unapproved browser Origin headers; this is a local metadata registration guard, not authentication or permission to execute operations. Registration has no outbound effects. F03 remains unchecked pending route validation and independent QA.

## F03 checkpoint — route tests reveal validation-response redaction gap

Inspected the human's saved registration routes. Added seven route regression methods covering register/duplicate/list/get, conflicts, UUID validation, Origin/content-type guards, destination/authorization rejection, independence from Flagsmith settings and no outbound HTTP. Full suite ran 58 tests: 57 passed, one failed. Ruff passed.

Failing security regression: FastAPI's default RequestValidationError response echoes rejected input values, including a synthetic management_key field. Pydantic hide_input_in_errors does not sanitize this HTTP error representation. No real credential was used or exposed; the test uses synthetic-private-key. This is a gap in the guided source supplied by Codex, not a transcription error.

Required next human edit in app/main.py: handle RequestValidationError with fixed HTTP 422 detail invalid_request, without serializing error inputs, context or body. Application source remains unchanged by the agent. F03 stays unchecked; rerun all tests and obtain independent QA after the correction. No live target requests or Flagsmith mutations were performed.

## F03 checkpoint — validation redaction corrected

Inspected the human's saved RequestValidationError handler: HTTP 422 now returns fixed detail invalid_request without submitted values or exception details. Full command from backend/: `.venv/bin/python -m unittest discover -s tests -v` ran 58 tests, all passed. `.venv/bin/python -m ruff check app tests` passed. This includes rejected-secret redaction, metadata registration/readback, conflicts, browser guards, path/origin restrictions, thread safety, validation-bypass rechecks and unchanged F01/F02 regressions. Independent custom QA completion review requested; F03 remains unchecked until its result.

No running Bank Sandbox is required for registration acceptance: declarations are stored and retrieved without target execution, availability claims or Flagsmith authorization. The human also reported the provided in-process route smoke check passed with outbound HTTP blocked. Registry is per process and loses registrations on restart; no persistence or cross-worker coordination claimed. Existing non-failing TestClient deprecation warning remains.

## Final F03 acceptance — 2026-11-26

Independent custom QA recommends accepting F03 as process-local target metadata registration; no blocking defect or test gap found. QA independently reran all 58 tests, Ruff and diff checks successfully, and additionally verified malformed JSON and invalid UUID requests return fixed redacted HTTP 422 without storing a declaration. The corrected RequestValidationError handler and final results are recorded above, superseding the earlier failing checkpoint.

Acceptance evidence: exact local origin allowlist and constrained reset/observation paths; immutable typed declarations; idempotent register/list/get; UUID lookup; conflicts preserving original state; snapshot revalidation and locked check-and-insert; Origin/JSON request guards; no credential loading, network requests or Flagsmith authorization; submitted secrets excluded from validation errors. The human also reported the in-process registration route check passed with outbound HTTP blocked. F03 checkbox now checked; F01/F02 unchanged.

Scope: metadata only. Registrations disappear on restart, are not shared across worker processes, and do not prove target availability. Example /reset and /observe paths remain declared contracts, not verified Bank Sandbox endpoints. Registration never authorizes target execution or feature-flag mutations. Future execution must revalidate destinations and obtain its own authorization. No live target call is needed for this acceptance; no Flagsmith changes performed.

QA suggested future persistent regressions for malformed JSON, exact invalid-UUID response shape and concurrent conflicting declarations; these are non-blocking additions, not claims of current test coverage. The existing TestClient deprecation warning remains non-failing. Next feature is F04 Compatibility Check; application source remains for human transcription.

## Pre-push cleanup and repeated security review — 2026-11-26

Approved cleanup changed only .gitignore, .env.example, docs/TESTING.md and this status file. Application source, dependency declarations/versions, feature acceptance, harness and security configuration were not changed. Existing implementation/documentation work remains unstaged.

Ignore rules now explicitly exclude egg-info directories, Ruff caches, SQLite/database files and WAL/SHM sidecars, and coverage data. All 17 artifact/private-file ignore probes passed; .env.example remains publishable. Existing generated egg-info files were retained locally and are now ignored, not deleted. No tracked runtime artifacts found.

.env.example documents the three supported backend environment variables using public localhost/timeout defaults and a commented synthetic management-token placeholder. Its two active settings were validated using load_settings with an explicit example mapping; no real environment or credentials read. It explicitly states that .env files are not automatically loaded. TESTING.md now correctly records seven test files and 58 methods; current status distinguishes implemented F03 registration declarations from unverified target execution protocols.

Validation from backend/: `.venv/bin/python -B -m unittest discover -s tests -v` -> 58 passed; `.venv/bin/python -B -m ruff check --no-cache app tests` -> passed. Existing TestClient deprecation warning remains non-failing. `git diff --check` passed. Independent custom QA reviewed cleanup and found no new blocker; F01–F03 acceptance unchanged.

Repeated heuristic security review covered 46 tracked/untracked publishable files, all three reachable commits and 37 unique historical blobs, plus commit-message markers. No non-placeholder secret candidates, sensitive runtime-file paths in reachable history, or unnecessary local-user paths/email text in scanned project files were found. Ignored private/runtime file contents were not opened. Tracked MCP configuration uses a public documentation endpoint without credentials. No hosted Actions workflows or dependency on Actions minutes found. These checks are evidence-based heuristics, not a guarantee against every possible secret format.

Current staging candidates: nine modified tracked files plus 16 untracked backend source/config/test files; no files staged. Git remote remains unconfigured. Existing commit metadata contains a non-GitHub-noreply email; the human must decide whether it is appropriate before making history public. Dependency version locking, clean-clone setup verification, final license selection (MIT proposed) and official submission requirement verification remain public-release tasks. No dependency installation, credential access, flag mutation, commit, push or history rewrite performed.

## F04 checkpoint — compatibility report models

Inspected the human's saved compatibility_models.py and added four model regression methods. Reports distinguish verified/unsupported/untested/failed, restrict public reasons to fixed codes, keep application version unknown/untested without a verified discovery contract, and use immutable report collections. Full local suite: 62 tests passed; Ruff passed. No network request, credential access or application source edit by the agent. F04 remains unchecked.

Next human source section: compatibility.py service, reusing F01 check_connection, F02 list services and F03 registry lookup. Read probes are sequential and bounded to first-page discovery; selected project/environment must be observed before dependent probes. Empty/unavailable feature-state evidence remains untested, not unsupported. Target declarations do not imply target availability. Writes, target observation/reset and version discovery are not probed. No guessed version endpoint or write-permission inference is authorized. Independent QA follows the implemented service/routes and tests.

## F04 checkpoint — compatibility service validated with mocks

Inspected the human's saved compatibility.py. Added ten service regression methods using the actual F01/F02 services with MockTransport and F03 registry fixtures. Verified successful/failed/partial read reports, first-page prerequisite gating, no available state evidence remaining untested, target registration independent of read success, unknown target lookup, safe error-code fallback, selector validation before HTTP and no target calls/writes. Full suite: 72 tests passed; Ruff passed after correcting three generated test line lengths. No application source edited, credentials read or live request made by the agent.

Read status summarizes only the four read checks; a missing target declaration can coexist with verified reads. Version stays null/untested, configuration writes and target observation/reset remain untested. No unsupported capability is inferred from a failed request or absent sample. Next human coding section: GET /api/compatibility with validated selection parameters and existing settings/registry dependencies. F04 remains unchecked pending route tests, independent QA and human-run live evidence.

## F04 checkpoint — compatibility route regression coverage

Inspected the human's saved GET /api/compatibility route. Added four API regression methods: no-credential diagnostic, redacted selection validation, redacted invalid configuration, and route composition with real compatibility/F01/F02 services and F03 registration across verified/partial/failed read cases. HTTP transport is mocked or blocked, settings are synthetic and registry dependencies are isolated. Full suite: 76 tests passed; Ruff passed. TestClient deprecation warning remains non-failing. No application code edits, credentials accessed, live requests or writes by the agent.

GET /api/compatibility requires positive project_id/environment_id and optionally accepts a target_id UUID. HTTP 200 means a diagnostic report was generated, including failed/partial read results. Invalid query input returns redacted 422; invalid server configuration returns fixed 503. The version object is null/untested/no_verified_version_contract; no version endpoint is guessed. Reads summarize connection and page-1 selected-context discovery only. Missing or registered target declarations do not imply target availability or authorization. Writes and target observation/reset remain untested. Failed reads/404/auth errors are not automatically labeled unsupported.

Independent custom QA requested. F04 remains unchecked pending review and human-run live check against Sandbox/Development. Only then update feature acceptance; no automatic commit or push.

### Independent F04 QA — ready for live check

Custom QA independently ran all 76 tests and Ruff successfully and found no blocking correctness or credential-disclosure defect. Additional mocked QA checks confirmed 404 is failed rather than unsupported, unobserved projects stop dependent probes, and raw synthetic upstream text stays excluded. F04 remains unchecked pending human-reported live read-only verification.

One formatting issue remains for the human to correct: git diff --check reports trailing whitespace at backend/app/main.py:200. Application source remains user-owned; the agent did not edit it. Removing that whitespace or formatting main.py, followed by diff verification, resolves the issue. Existing TestClient warning and phase-timeout/body-buffering limitations remain documented.

## Final F04 acceptance — human-reported live evidence

The human reported F04 live compatibility check passed from the provided interactive verification script against Sandbox project 1 / Development environment 1. Script assertions required read_status verified, a null/untested application version, a verified temporary target declaration, and configuration_write/target_observation/target_reset all untested. Target registration was local metadata only; no Bank Sandbox endpoint was called and no Flagsmith configuration was changed. The live result is human-reported, not an agent-reproduced authenticated request; no management key was shared or accessed by the agent.

Latest agent verification: `.venv/bin/python -B -m unittest discover -s tests -q` -> 76 tests passed; `.venv/bin/python -B -m ruff check --no-cache app tests` -> passed; git diff --check -> passed. Human formatting resolved the earlier main.py whitespace issue. Independent QA previously verified all 76 tests/Ruff and found no blocker, and now recommends scoped F04 acceptance after the live report. Feature status updated only for F04; earlier pending checkpoints above are superseded.

F04 acceptance means truthful structured diagnostic reporting, not universal compatibility: version discovery remains untested with no verified endpoint; writes and target execution remain untested and unauthorized; unsupported status is not inferred from failed/absent read evidence. Read evidence covers the selected context and first-page discovery only. Existing HTTPX timeout/buffering limits and non-failing TestClient warning remain. F01–F03 acceptance is unchanged; F05–F40 remain unchecked.

The human previously reported F01–F03 committed and pushed to the private repository. No F04 commit or push performed by the agent. Next is F05 State Generator: bounded deterministic pure algorithms with human-transcribed source, tests and independent QA at completion.

## F05 checkpoint — pure state generator regression results

Inspected the human's saved app/state_generator.py. Added 15 methods in tests/test_state_generator.py. Full suite: `.venv/bin/python -B -m unittest discover -s tests -q` -> 91 passed; `.venv/bin/python -B -m ruff check --no-cache app tests` -> passed. Two line-length issues in generated tests were corrected. Existing non-failing TestClient warning remains unrelated to the pure generator. No application source edits, dependencies, credentials, network requests, configuration mutations, commits or pushes by the agent.

Verified: deterministic sorted-ID Cartesian boolean states, 2^n counts and assignment/fingerprint uniqueness for n=0..10; empty tuple gives one empty state; duplicates/invalid inputs/budgets rejected; maximum signed-64-bit ID works; hard ceilings 10 flags/1024 cases; lower budgets honored before product/state creation; flag count checked before exponent calculation; lazy/repeatable iteration; frozen data; selected synthetic F02 IDs consumed without changing discovery models. Separate Python subprocesses with minimal synthetic environments and site packages disabled produced identical IDs, confirming independence from hash randomization and framework imports.

The human-transcribed numerical ceilings and empty-input contract are now documented in ALGORITHMS.md. State IDs describe configuration only, not context/history or execution results. F05 API integration, other value domains, F06 graph edges, F07 pairwise and F08 constraints are not implemented. Independent custom QA requested before F05 acceptance; checkbox remains unchecked until review. No live service check is needed for this pure algorithm criterion.

## Final F05 acceptance — pure generator

Independent custom QA recommends acceptance for states generated by validated BooleanStateSpace instances. QA independently ran all 91 tests and Ruff successfully and found no blocking algorithm or resource-budget defect. git diff --check passed. F05 acceptance criterion is satisfied: deterministic boolean configurations with a hard case budget and tested counts/uniqueness. Feature status updated only for F05; F06–F40 remain unchecked. No live service test is required or claimed.

Contract: tuple of unique positive signed-64-bit numeric IDs; stable numeric ordering; False before True; 2^n states; zero flags yields one empty state; hard ceilings 10 flags and 1024 cases, caller budget may only lower the case ceiling. These are local application limits. State generation is lazy, standard-library-only and has no network or mutation effects. Selected F02 IDs can be supplied without coupling the algorithm to discovery services. No API endpoint, remote-value domain, graph, pairwise or constraint engine added.

QA's nonblocking caveat is documented in ALGORITHMS.md: ConfigurationState's annotations do not validate arbitrary direct construction; current generator outputs are canonical immutable tuples. The class is an internal typed value object, not a validation/security boundary. Future graph code must consume validated generator outputs or validate external states. IDs identify assignments only; context, application history and passing-test evidence remain separate.

Application source was manually transcribed by the human and reviewed by the agent; the agent added tests/documentation only. No credentials accessed, dependencies installed, Flagsmith/target calls made, flags changed, commits created or pushes performed. Existing unrelated TestClient warning remains non-failing. F06 is the next feature only when requested; no F06/F07/F08 code implemented in this task.

## F06 checkpoint — graph representations reviewed

Inspected the human's saved app/graph_models.py. Full existing suite: 91 tests passed; Ruff passed. Additional in-process checks of the saved models verified two nodes/two directed edges, distinct reverse-edge IDs and immutable possible-only transition status. No builder or F06 acceptance claimed yet. The graph models are internal outputs, not validation boundaries for arbitrary external input; the builder must validate plans and provide read-only mappings.

Next human source section: app/state_graph.py, reusing F05 plans and identifiers, with direct integer-neighbor lookup, optional explicit retained-state subset, preflight node/edge budgets and immutable adjacency lists. Intended hard graph bounds derive from F05: 1024 nodes and 10240 directed edges. Excluded neighbor support is graph subsetting, not implementation of the F08 constraint engine. No application code edited by the agent, external requests, flag mutations, dependency installation, commit or push.

## F06 checkpoint — builder regression results

Inspected the human's saved graph_models.py and state_graph.py. Added 15 methods in tests/test_state_graph.py. Full suite: `.venv/bin/python -B -m unittest discover -s tests -q` -> 106 passed; `.venv/bin/python -B -m ruff check --no-cache app tests` -> passed after shortening one generated test line. Existing unrelated TestClient deprecation warning remains non-failing.

Verified required hypercube counts for 1/2/3/6 flags and maximum 10 flags; F05 ID reuse; Hamming distance one and changed-flag/previous/new metadata; reverse edges; endpoint integrity; no duplicates/self-loops; stable node/adjacency ordering; exclusions against an independent small pairwise test oracle; disconnected, empty and zero-flag spaces; hard/lower budgets and pre-allocation rejection; altered-plan revalidation; read-only generated graph maps/tuples and possible-only edge status; collision rejection. No application source modified by the agent or external service accessed.

F06 uses only standard-library components and F05. No graph API endpoint, execution, BFS, F07 or F08 engine implemented. Retained-ID subsetting supports missing neighbors without evaluating constraints. Independent custom QA requested; F06 checkbox remains unchecked until its acceptance recommendation. No live check is needed for this pure graph criterion.

## Final F06 acceptance — pure graph-building core

Independent custom QA recommends acceptance of build_state_graph outputs, with no blocking algorithm, integrity or resource-limit defect. QA independently reran all 106 tests and Ruff successfully. As supplemental QA evidence (not additional persisted test methods), all 256 retained subsets of a three-flag space matched an independent pairwise Hamming-distance oracle. git diff --check passed. F06 checkbox now checked; prior pending checkpoints are superseded.

The approved F06 criterion is satisfied: generated states are nodes, directed one-change transitions have metadata, and full-space counts follow 2^n nodes / n*2^n edges. F05 fingerprints are reused. Retained neighbor membership, actual edge budgets, ordering, endpoint integrity, immutability and possible-only status are verified. No API endpoint or live-service test is required or claimed for this pure core.

Scope limits retained: direct graph-model constructors are internal typed objects, not arbitrary-input validation boundaries; the builder reconstructs validated F05 input. Nonempty filtering still scans bounded F05 candidates; max_nodes bounds retained storage, not candidate visits. Numerical limits are local policies, not measured RAM guarantees. IDs describe configurations, not external context or application history. Graph subsetting is not F08; edges are not executed, observed passing, proven safe or BFS-discovered paths. No F07/F08 implementation added.

The human manually transcribed both application files. Agent changes were limited to regression tests and documentation. No credentials accessed, dependencies installed, external calls, flag mutations, commits or pushes performed. Existing unrelated TestClient warning remains non-failing. The human reports F05 committed/pushed; current F06 Git operations remain manual. Next feature is F07 only when requested.

## F07 checkpoint — independent pairwise coverage verifier

Inspected the human's saved app/pairwise_coverage.py. Added eight methods in tests/test_pairwise_coverage.py. Full suite: 114 tests passed; Ruff passed after shortening one generated test line. Verified full Boolean pair universe 4*choose(n,2) through 10 flags, actual partial coverage/missing interactions, feasible rather than unconstrained denominator, separate exhaustive/feasible reduction baselines, no-pair percentage None, invalid or unknown IDs, early infeasible-selection/oversized-ID rejection, altered-plan revalidation and collision rejection. No application code edits or external calls by the agent.

The independent verifier enumerates pairs with indexed loops and reconstructs actual selected/feasible states from F05 fingerprints. The forthcoming greedy selector will use itertools.combinations independently. For zero/one flags, the selector contract is to retain all feasible F05 configurations; pair coverage is not applicable (None). Empty feasibility explicitly reports zero candidates and no pair percentage. included_state_ids follows F06's retained-state interface without implementing F08 rules. F07 remains unchecked until the selector and QA pass.

## F07 checkpoint — greedy selector tested

Inspected the human's saved pairwise_generator.py. Added 12 selector regression methods. Full suite: 126 tests passed; Ruff passed after shortening four generated test lines. Tests cover full 2/3/6/10-flag feasible-pair coverage, reductions where achievable, exact deterministic tie behavior, no duplicates, F06 subset-ID compatibility, actual feasible denominators, zero/one/empty-feasibility contracts, budgets and invalid inputs. Adversarial cache tests prove independent verification rejects fabricated coverage and missing gains cannot loop or claim success.

Independent custom QA requested. F07 remains unchecked until its review. No application source edited by the agent; no credentials, dependencies, network requests, configuration execution, mutations, commits or pushes. Existing unrelated TestClient warning remains non-failing. F08 starts only after F07 acceptance, using data-only rules without eval.

## Final F07 acceptance — pure pairwise generator

Independent custom QA recommends acceptance with no blocking correctness/budget defect. QA independently ran all 126 tests and Ruff successfully and checked all 256 feasible subsets of three flags against a separate value-projection oracle; all matched. git diff --check passed. F07 checkbox updated; earlier pending checkpoints are superseded. No live service test required or claimed.

Measured deterministic examples with synthetic IDs 1..n: three flags select 4/8 states and cover 12/12 interactions; six select 7/64 and cover 60/60; ten select 9/1024 and cover 180/180. QA also confirmed two flags need 4/4 states for 4/4 interactions. These are actual local fixture results, not general optimality or performance claims.

Coverage and reductions are recomputed from actual selected configurations and feasible candidates. Zero/one flags retain feasible configurations with no applicable pair percentage; empty feasibility has no suite and no applicable percentage. Greedy optimality remains unproven. An insufficient-budget error means this greedy attempt did not complete within the budget, not proof that no other suite could fit. Pair coverage is not sequence, execution or safety coverage. Bounded full F05 candidates are still scanned for filtering.

Only human-transcribed application code and agent-generated tests/documentation were involved. No credentials, dependencies, external calls, flag mutations, commits or pushes. Existing unrelated TestClient warning remains non-failing. F08 remains unchecked and starts next with declarative data-only rules; no F08 engine implemented in F07.

## F08 checkpoint — declarative models validated

Inspected the human's saved constraint_models.py. Added seven regression methods for strict flag/Boolean types, list-to-tuple normalization and nested immutability, malformed/unknown operators/expressions, repeated flags, duplicate rule IDs and order-independent duplicate definitions, 32-rule/10-condition bounds and rejection of arbitrary input iterators. Full suite: 133 tests passed; Ruff passed after shortening two generated test lines. No application source edited by the agent, external calls, credentials or dependencies involved.

Rule semantics: a forbid rule is violated only when all declared flag/value conditions match. Dependency A=>B forbids A=True/B=False; mutual exclusion forbids A=True/B=True. Models validate structure only; the forthcoming engine validates references against the selected F05 plan before evaluation. No rules means unrestricted. Contradictory but well-formed rules are permitted and can yield zero feasible states. All evaluated states and satisfied/violated rule IDs will be retained for future authorized negative testing; constraint validity is not experimental safety. F08 stays unchecked pending engine, tests and independent QA.

## F08 checkpoint — engine regression validation

Inspected the human-transcribed constraint_engine.py. Added eleven engine test methods; full backend suite now has 144 methods across sixteen files. `.venv/bin/python -B -m unittest discover -s tests -q` passed all 144; `.venv/bin/python -B -m ruff check --no-cache app tests` passed. The existing non-failing TestClient deprecation warning remains; a deliberate malformed-model fixture also emits a non-failing Pydantic serializer warning before rejection.

Verified dependency/exclusion truth tables, simultaneous rule violations, unknown references, malformed direct states, empty/contradictory constraints, deterministic rule ordering, immutable retained evaluations, resource ceilings and F06/F07 feasible-ID integration. Invalid states remain available separately; they are excluded from feasible graph/pairwise inputs. Feasible and impossible pair sets partition the unrestricted pair universe. No safe-execution claim or new endpoint. Independent QA pending; acceptance remains unchecked at this checkpoint. No application source edits, credentials, installations, live requests, mutations, commits or pushes by the agent.

## F08 acceptance — 2026-11-26

Independent custom QA recommends accepting the pure Boolean constraint engine with no blocking correctness/security defect. QA independently reran all 144 tests, Ruff and diff checks successfully. Supplemental oracle checks covered all 256 feasible subsets of three flags and their feasible/impossible pair denominators; all matched. These oracle checks are additional review evidence, not persisted test methods. F08 is now checked; earlier pending checkpoints are superseded. F01–F08 are accepted within their documented scopes; all remaining 32 features remain targets.

ConstraintSet supports up to 32 declarative forbid rules, each with up to 10 distinct Boolean conditions, within F05's 10-flag/1024-case ceilings. Dependency and exclusion use Boolean equivalences; no executable expressions or eval. The engine validates selected flag references, returns sorted satisfied/violated rule IDs, preserves all rejected configurations, and supplies feasible IDs to F06/F07. Contradictory rules can legitimately yield no feasible states. Pair sets are immutable and unordered; sort them when serializing for deterministic presentation. Constraint-valid never means experimentally verified safe. No new HTTP API or transition execution is implemented.

Human-transcribed application modules were inspected without agent edits. Agent changes are tests and shared documentation only. No credentials accessed, dependencies installed, live requests, Flagsmith mutations, commits or pushes. Optional future regression: test an explicitly altered F05 plan through the engine constructor. Next feature is F09 only when requested; no F09 code added.

## F09 checkpoint — regression validation

Inspected human-transcribed sequence_models.py and sequence_generator.py. Added twelve tests in test_sequence_generator.py. From backend/: `.venv/bin/python -B -m unittest discover -s tests -q` ran 156 methods, all passed. `.venv/bin/python -B -m ruff check --no-cache app tests` passed after correcting one long line in agent-generated tests. `git diff --check` passed. Existing non-failing TestClient and intentional malformed-model serializer warnings remain.

Verified factorial counts 1/2/6/720, actual graph-edge continuity, endpoint correctness, deterministic IDs and ordering, mixed on/off changes, F08 constrained graph integration, blocked-order accounting, no-monotonic-path distinction, identical endpoints and strict budgets. Source remains human-transcribed. No network requests, credentials, dependency installs, mutations, commits or pushes. Independent QA pending; F09 stays unchecked at this checkpoint. Human reports F01–F08 committed/pushed. Approved next priority after F09 is F29–F32 safety/recovery before live execution, rather than F10.

## F09 acceptance — 2026-11-26

Independent custom QA recommends acceptance with no blocking correctness/security defect. QA independently ran all 156 tests, Ruff and diff checks successfully. A separate recursive graph-walk oracle matched all 256 retained subsets of three flags and 4,608 endpoint pairs, including order and blocked-count reporting. This is supplemental QA evidence, not additional persisted test methods. F09 is now checked; prior pending checkpoint is superseded.

Scope: canonical F06 graphs, including F08-filtered node subsets; change every differing Boolean flag once toward its target. Maximum sequence length 10 and candidate-order ceiling 1024, lower caller limits allowed. Six differing flags yield 720 orders; seven exceed the ceiling before permutation enumeration, even if constraints would block most orders. Present but blocked endpoints return no_monotonic_path, not proof of general unreachability; missing endpoints are rejected. Identical endpoints yield one zero-transition candidate. Fingerprints encode initial state and ordered operations, not environment context, reset baselines or execution outcomes. No endpoint, F10 execution or flag writes.

Agent changes were limited to tests/documentation; application code was manually transcribed and inspected. No installs, credentials, network calls, mutations, commits or pushes. Optional future regression: sequence IDs across process hash seeds. Next priority is F29–F32 safety/recovery before any live execution; all 40 features remain targets.

## F29 checkpoint — safety guard regression validation

Inspected human-transcribed safety_models.py, safety_policy.py and safety_guard.py. Added twenty methods in tests/test_safety_guard.py. Full backend suite: `.venv/bin/python -B -m unittest discover -s tests -q` -> 176 passed. `.venv/bin/python -B -m ruff check --no-cache app tests` -> passed after correcting three line lengths in generated tests. `git diff --check` passed. Existing unrelated non-failing warnings remain.

Tests use only synthetic scopes, grants and registered targets; real HTTP is blocked. Verified explicit target/scope authorization, empty/default-deny policies, production/reference/unknown/own-control denial, mismatched instance/URL/project/environment/target, revision and clock checks, expiration during read probes, capability completeness, fixed error codes, model-bypass revalidation and actual F04 service composition with synthetic read services. Registration/read access alone does not authorize. No real instance is allowlisted, no live request or mutation performed. Independent QA pending; F29 remains unchecked at this checkpoint.

## F29 QA finding — UTC correction required

Independent QA found a medium-severity timestamp defect: same-ZoneInfo subtraction/comparison during a DST repeated hour can accept a 70-minute grant as 10 minutes and can authorize before the actual issue instant. Primary agent independently reproduced it. Added two regression methods for America/Denver fallback; latest full run: 178 tests, 176 passed and two failed as expected. Ruff passed. This supersedes the earlier 176-pass checkpoint as current test status. F29 remains unchecked.

Required human source corrections: normalize issued_at/expires_at to UTC before lifetime arithmetic in safety_models.py, and normalize the clock and both grant timestamps before comparisons in safety_guard.py. Application source remains untouched by the agent under Guided Implementation. Independent QA otherwise found no blocking authorization/disclosure issue and checked a supplemental 64-case authorization truth table. No real environment authorization or mutation occurred.

## F29 UTC correction validated

Inspected the human's saved corrections: grant duration arithmetic and guard clock/issue/expiration comparisons now normalize to UTC. Full suite from backend/: `.venv/bin/python -B -m unittest discover -s tests -q` -> 178 passed, including both DST regressions. `.venv/bin/python -B -m ruff check --no-cache app tests` -> passed; `git diff --check` -> passed. This supersedes the prior two-failure checkpoint. Independent QA revalidation requested; F29 remains unchecked until its recommendation. No application source edits, credentials, installations, live requests, mutations, commits or pushes by the agent.

## F29 acceptance — 2026-11-26

Independent custom QA recommends accepting the scoped authorization library with no remaining blocker. QA independently ran 178 tests, Ruff and diff checks successfully; an additional UTC oracle matched 64 DST lifetime combinations and 80 clock comparisons. Persisted regressions cover both original daylight-saving defects. F29 is now checked; earlier pending and failing checkpoints are superseded. Ten of forty features are accepted within documented scopes.

The guard defaults to denial unless trusted server inventory classifies an exact instance/project/environment as disposable and an unexpired, current-revision grant binds it to a registered F03 target UUID. Own-control projects and production/reference/unknown environments deny. Fresh read-only F04 compatibility evidence is obtained internally after policy checks; read access cannot replace authorization. Limits: 128 classifications, 32 grants and a maximum 15-minute elapsed grant lifetime. Timestamps compare in UTC. No real policy or grant was activated.

Acceptance covers library behavior only: no HTTP grant endpoint, mutation adapter or real write enforcement exists. Trusted operators must classify resources correctly, assign/rotate local instance IDs when instances are replaced, maintain server-owned policy revisions and replace active guards when policy changes. Scope decisions are not reusable execution tokens. Future writes must invoke the guard at their boundary and independently require snapshots, journaling, locking and recovery. F30/F32/F31 remain implementation targets before live execution.

Human-transcribed source was inspected without agent edits. Agent additions are tests and shared documentation. No credentials accessed, dependencies installed, real HTTP requests, Flagsmith mutations, commits or pushes. Existing unrelated non-failing warnings remain recorded.

## F30 checkpoint — snapshot regression validation

Inspected five human-transcribed modules: snapshot_models.py, snapshot_serialization.py, snapshot_store.py, integrations/snapshot_discovery.py and snapshot_capture.py. Added twenty methods in tests/test_snapshots.py. Latest complete backend run: `.venv/bin/python -B -m unittest discover -s tests -q` -> 198 passed; `.venv/bin/python -B -m ruff check --no-cache app tests` -> passed. Agent-generated tests were formatted and their temporary SQLite connections explicitly closed; no application source edits.

Tests verify four exact value types, UTC/canonical ordering, invalid/incomplete models, checksum/canonical JSON rejection, private database creation, immutable API/UPDATE/DELETE guards, conflict/idempotency, atomic rollback, capacity, database reopen, scope/target mismatch, malformed/unsupported upstream state, bounded pagination and end-to-end service composition using mocked GETs. Credential and environment-key sentinels and unselected values do not appear in persisted test records. Existing unrelated non-failing warnings remain. Independent QA pending; F30 stays unchecked at this checkpoint.

Installed contract was read from the unauthenticated local swagger.json only; SHA-256 d53ec32a86840b35b49c009007df85068f3e3a1b6c25198d6413db105fa5c8ae. Existing GET /api/v1/projects/{project_pk}/features/ declares ListFeature.type STANDARD/MULTIVARIATE and environment_feature_state FeatureStateSerializerSmall with id/enabled/feature_state_value/environment/identity/feature_segment. No release version or write contract inferred. No credential access, authenticated live feature reads, environment changes, installation, commits or pushes.

## F30 acceptance — 2026-11-26

Independent custom QA recommends accepting the scoped snapshot library, with no blocking capture/serialization/persistence defect. QA independently ran all 198 tests, Ruff and diff checks successfully and checked eleven supplemental typed/Unicode/boundary round trips. F30 is now checked; previous pending checkpoint is superseded. Eleven of forty features are accepted within documented scopes.

Scope: one to ten explicitly selected STANDARD features, original environment-default enabled and typed string/integer/Boolean/null values, stable feature/state/instance/project/environment/target identifiers, UTC capture timestamps and fixed non_atomic_read/unverified-restoration labels. No identity/segment override or multivariate-allocation snapshots. Those mutation capabilities remain prohibited until complete snapshots/write contracts are implemented and validated. Internal original values are necessary recovery data; no public route or raw-body persistence.

Local limits: 4096-character strings, signed-64-bit integers, 256 KiB canonical payload, ten capture pages of at most 100 rows, at most 1000 scanned project features, and 1024 database records. F01 still buffers response bodies before capture checks; no general network-memory bound or atomic upstream read guarantee is claimed. Write/restore API contracts are unverified. SQLite uses immediate transactions, synchronous FULL, private-file checks, conflict detection and readback validation. Same-ID identical save is idempotent; conflicting save fails. No automatic deletion.

QA low-severity caveat: UPDATE/DELETE triggers are supplementary guards, not universal SQL immutability. Direct external INSERT OR REPLACE can replace rows with SQLite's default recursive-trigger behavior. The application save API remains append-only. Treat the database and all writers as trusted; before sharing it with other writers, consider a BEFORE INSERT duplicate-ID guard and regression. SHA-256 detects accidental corruption but is neither encryption nor authentication against a writer replacing content and checksum.

Snapshot creation is separate from F29 mutation authorization and does not issue permission. Future execution must enforce F29 plus complete durable snapshots and F32/F31 journal/restoration at its write boundary. No real environments authorized, no live authenticated feature reads or mutations, no application source edits by the agent, dependencies, commits or pushes. Agent changes are test scaffolding/documentation; human typed application files. F32 and F31 are the remaining safety/recovery priorities before live execution.

## F32 checkpoint — journal regression validation

Inspected all five human-transcribed recovery modules: models, events, state reducer, canonical serialization and SQLite store. Added 29 methods across test_recovery_state.py (9), test_recovery_store.py (16), test_recovery_models.py (4). Full backend suite: `.venv/bin/python -B -m unittest discover -s tests -q` -> 227 passed; `.venv/bin/python -B -m ruff check --no-cache app tests` -> passed; `git diff --check` -> passed. Agent formatted only generated tests and did not edit application source. Existing unrelated non-failing warnings remain.

Verified durable header/prepared-event/reservation creation, complete-history replay, canonical integrity/hash chains/committed head, snapshot/target/scope binding, state transitions, unresolved intent and failure/unknown handling, duplicate and stale submission behavior, concurrent writers, transaction rollback, clean cancellation, SQL replacement guards, database reopen and bounded restart pagination. Real external operations are absent. Conflicts reject proposed histories; recovery_conflict/manual_required events provide explicit escalation. Dirty reservations remain held; only pre-intent cancellation releases them. Independent QA pending; F32 remains unchecked at this checkpoint.

No credential access, dependencies, network requests, real snapshot capture, environment authorization, Flagsmith writes, restoration, commits or pushes. F29/F30/F32 enforcement at a future mutation boundary remains unimplemented. This journal library records caller-supplied confirmation evidence but does not independently perform external readback. F31 must supply verified restoration and conflict/recovery integration; no restoration-success event exists yet.

## F32 acceptance — 2026-11-26

Independent custom QA recommends accepting the scoped recovery-journal library, with no blocking defect. QA independently ran all 227 tests, Ruff and diff checks successfully. Supplemental checks confirmed competing experiment creation has one winner and direct event INSERT OR REPLACE is rejected. These additional checks are review evidence, not persisted test methods. F32 is checked; the pending checkpoint above is superseded. Twelve of forty features are accepted within documented scopes.

Implemented journal behavior: snapshot-bound experiment identities, canonical typed-value fingerprints, explicit finite-state/event-shape rules, ordered append-only events with per-record checksums/hash chains/committed head, atomic SQLite creation/appending, server-owned UTC timestamps, exact retry idempotency, stale-position rejection and environment reservations. Failed, attempted or intended operations remain unresolved; confirmed operations still require restoration. Only pre-intent cancellation releases reservations. Conflicts reject invalid proposals; explicit conflict/manual-required events durably escalate them. Restart discovery validates bounded pages and can return empty filtered pages with continuation cursors.

Local bounds: 1024 experiment records, 256 events and 64 operations per experiment, 16 KiB per serialized header/event, and at most 50 scanned journals per discovery page. Intent creation reserves event space for outcome/escalation. No automatic expiry, deletion or release of dirty experiments. Journal SQL guards additionally reject conflicting INSERT OR REPLACE; F30 snapshot SQL replacement caveat remains unchanged. Checksums/chains detect accidental corruption, not a trusted writer replacing an entire consistent history.

Acceptance covers durable reconstruction, conflict checks against recorded expected values and manual escalation, not external restoration or a claim that an operation really succeeded. Confirmation digests are trusted executor assertions; the journal performs no independent upstream readback. No restoration-success event exists. F31 must establish external conflict checks, F29 authorization, restore/readback verification and eventual safe reservation release. F03 registry is process-local: after restart, persisted target UUIDs require a trusted persistence/rebinding design before execution. Reservations coordinate only clients sharing this database and do not lock Flagsmith against external users.

No real environment authorized, captured or modified. No external request, credential access, installation, F31 implementation, commit or push. Human typed application code; agent changes are tests and evidence-based documentation only. Existing non-failing warnings remain. Optional future tests: persist the QA concurrent-creation and event-replacement checks.

## F31 checkpoint — advisory-lock correction required

Inspected human-transcribed restoration contracts, state helper, planner, service and journal wiring. Added five restoration-state tests and four planner tests; the complete suite at that checkpoint passed 236 tests and Ruff. Added eighteen orchestration tests using in-memory adapters and temporary SQLite files, with all real HTTP blocked.

The first orchestration run was interrupted because advisory flock on the SQLite database itself blocks SQLite's own locking in this macOS environment. A focused regression reproduced sqlite3.OperationalError database is locked in 0.087 seconds using a short SQLite timeout. The latest focused test fails; no complete orchestration pass or F31 acceptance is claimed. Ruff passes after formatting generated tests.

Required human correction: lock a separate private persistent .restoration.lock sidecar file, not the SQLite database, and ignore that runtime artifact in Git. Keep the lock file after releasing its descriptor to avoid cross-process inode replacement races. Application source remains untouched by the agent. F31 stays unchecked; full suite and independent QA follow correction. No credentials, live Flagsmith calls/writes, installations, commits or pushes.

## F31 checkpoint — mocked orchestration validated

Inspected the human's sidecar lock correction and Git ignore rule. The service now locks a private persistent .restoration.lock file rather than SQLite itself; the focused SQL transaction regression passes. Full backend suite: `.venv/bin/python -B -m unittest discover -s tests -q` -> 254 passed; `.venv/bin/python -B -m ruff check --no-cache app tests` -> passed; `git diff --check` -> passed. This supersedes the interrupted/failing database-lock checkpoint above.

Agent added 27 restoration methods: five state/journal, four pure planner and eighteen service tests. Tests use real local F29 policy checks with synthetic compatibility evidence, temporary F30/F32 SQLite files and an in-memory conditional adapter; all real HTTP is blocked. Covered explicit desired values/typed remote types, original-state no-ops, authorization loss at the write boundary, untrusted restart target, snapshot corruption, partial restoration, unknown outcomes, interrupted writes, persisted retry caps, independent final verification, idempotent repeated recovery, advisory exclusion and SQL compatibility. Independent QA pending; F31 remains unchecked.

No real write adapter or verified upstream mutation/conditional-write contract is supplied. Results explicitly retain live_integration=unverified and application_reset=not_performed. Trusted F03 target persistence/rebinding after restart remains unresolved and blocks execution for unknown target IDs. No live credentials, Flagsmith mutations, dependencies, commits or pushes. Agent changes are tests/documentation only; human typed all application corrections.

## F31 acceptance — 2026-11-26

Independent custom QA recommends accepting the adapter-driven restoration library, with no remaining blocker. QA independently ran all 254 tests, Ruff and diff checks successfully. Supplemental production-denial, unsupported-observation, pre-write journal-failure and cross-process sidecar-lock tests passed. These are additional QA evidence, not persisted test methods. F31 is now checked within library scope; earlier pending/failing checkpoints are superseded. Thirteen of forty features are accepted within documented scopes.

Restoration contracts specify atomic compare-and-set and fresh reads without inventing a Flagsmith endpoint. The pure planner restores explicit original typed values only for journal-touched standard-default fields, rejects unexplained changes and skips original values. Service gates reads/writes on trusted F03 target identity and F29 authorization, validates F30/F32 integrity/context, persists restoration intent/attempts before adapter calls, reconciles interrupted/unknown outcomes before retries and independently reads all selected fields before recording restoration_verified. Only verified restoration or clean cancellation releases the durable environment reservation. Repeated recovery verifies again without toggling or rewriting a closed journal.

Durable retries are capped at two per field, within existing 64-operation/256-event journal limits; new restoration intents reserve escalation space. Each restore invocation allows at most 184 control-loop steps. A private persistent .restoration.lock sidecar serializes cooperating services across processes without interfering with SQLite. It is ignored by Git and deliberately not unlinked on release. The lock is Unix/macOS-specific and coordinates services sharing the configured database path, not external Flagsmith administrators.

This acceptance is not live restoration verification. No concrete Flagsmith write adapter, mutation payload, atomic conditional-write contract or uncached live-read behavior has been verified. Snapshot restoration_contract and result live_integration remain unverified; application_reset remains not_performed. Restore calls do not repair application data. Trusted target rebinding/persistence after restart is unresolved and unknown registry IDs fail closed. F10 must invoke restoration after completion/handled failures, share coordination safeguards and verify write-boundary integration before live execution. External concurrent changes/ABA and verification-to-later-change races require the real adapter's guarantees; mocked tests cannot prove them away.

Human typed and corrected all application code. Agent additions are tests and shared documentation only. No credentials accessed, dependencies installed, real Flagsmith configuration reads/writes performed, environments authorized/created/modified, commits or pushes. Existing unrelated warnings remain non-failing. Nonblocking QA note: the reservation-release comment in recovery_store.py still describes only cancellation; code also correctly handles verified restoration. Optional future tests: persist the supplemental QA cases.

## F15 checkpoint — integrated invariant validation

F15 application source implementation is complete and regression validation has passed. Development continued through ChatGPT Guided Implementation after the Codex usage allowance approached exhaustion.

Validation results:
- 531 backend tests passed.
- 109 additional backend tests since F14 acceptance.
- 22 Bank Sandbox tests passed.
- Backend Ruff checks passed.
- 10 scenario-level invariant engine tests passed.
- One matched-history Bank integration test passed.

New integration test files:
- backend/tests/test_invariant_engine.py
- backend/tests/test_invariant_bank_integration.py

The integrated test combines F13 scenario declarations, F14 HTTP evidence capture, F15 independent business invariant evaluation, actual Bank Sandbox ASGI handlers and isolated temporary SQLite databases.

Both histories begin with equivalent business data, reach identical final Boolean configurations and execute equivalent workloads.

The schema-first history passes the declared banking invariants. The engine-first history violates ledger conservation, account-to-ledger agreement and transaction posting completeness.

This validates the central history-dependent failure demonstration using mock feature evaluation.

No external network calls, live Flagsmith mutations, credentials, dependency installations or complete F10 runner implementation were required.

Existing non-failing Starlette and Pydantic warnings remain. Asyncio slow-task diagnostics were also observed without test failures.

Independent QA remains pending. F15 is not formally accepted yet, and the accepted feature count remains 15/40.

Next steps:
1. Independent F15 QA.
2. Formal feature acceptance and documentation updates.
3. Commit and push F15.
4. Expose existing planning algorithms through bounded backend API endpoints.
5. Implement controlled-adapter F10 Sequence Runner.

Claude Code continues frontend development independently.

## Planning API milestone — F05–F09

Implemented public FastAPI planning endpoints through Guided Implementation with ChatGPT while Claude Code continued frontend development.

Implemented endpoints:

- POST /api/planning/states
- POST /api/planning/graph
- POST /api/planning/pairwise
- POST /api/planning/constraints
- POST /api/planning/sequences

All endpoints reuse existing domain algorithms rather than duplicating computational logic.

Validation:
- 14 state and graph API tests.
- 12 pairwise API tests.
- 15 constraint API tests.
- 15 sequence API tests.
- 56 additional planning API tests in total.
- 587 backend regression tests passed.
- Ruff and Git diff checks passed.

Verified canonical identifiers, deterministic generation, strict Boolean and integer validation, request size limits, resource budgets, constrained graphs, feasible pairwise coverage, contradictory constraints, cross-endpoint consistency and 720 unique candidate activation orders for six differing flags.

Architecture:
- Dedicated planning_router.py registered through main.py.
- Browser-facing numeric flag identifiers restricted to JavaScript-safe positive integers.
- Bounded streamed JSON request parsing.
- Fixed, redacted validation errors.
- Shared canonical graph construction.
- Optional declarative constraints across graph, pairwise and sequence endpoints.

Planning results represent mathematical possibilities and feasibility, not experimentally verified execution or safety.

No live Flagsmith mutations, external services, credentials or dependency installations were required.

Independent QA of the new API layer and F15 remains pending.

Next priorities:
1. Complete frontend integration with all five planning endpoints.
2. Implement F10 controlled Sequence Runner.
3. Implement F11 Order Sensitivity Detector.
4. Implement F36 Experiment History.
5. Implement F12 Transition Coverage.
