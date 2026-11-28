# Safety

## Controlled consistency and developer interface boundaries — 2026-11-28

Multi-instance cache observers reuse scalar F29/F30/F32/CAS/F31 contracts; no
Flagsmith mutation adapter added. Only fixed synthetic Boolean/integer/string
fixtures execute; cache policy is bounded. Late reads preserve evidence but
cannot establish timely convergence, and control verification/recovery are
separate. Deadlines are cooperative; crash guarantees are unchanged.

YAML is untrusted declaration data: safe event budgets, no aliases/tags/duplicate
keys, F13 validation and current-target checks. Execution remains exact-fixture
only. CLI restricts origins/endpoints, rejects ambient proxies/redirects and
never automatically retries uncertain POSTs. File-based CI gates require trusted
result provenance and cannot authenticate fabricated JSON or authorize deployment.
MCP is stdio/read-only only: existing private SQLite mode=ro/query_only, fixed
evidence tools, no user-selectable paths/URLs/SQL, replay, mutation or recovery.
No external assistant or hosted CI execution is verified by local tests.

## Controlled execution safeguards — 2026-11-28

Current F10 milestone uses owned in-process Bank stores only. Explicit trusted
setup injects controlled read evidence into F29; default live probes/policy
checks remain unchanged. F29 checks run before effects and again at each CAS
boundary. F30 snapshots/F32 reservations precede conditional pristine reset;
each flag change has durable intent/attempt before genuine atomic CAS and fresh
control plus application observations. Reset refuses prior work/flag edits
within its SQLite write transaction; it changes no original flag values.

Execution/recovery share the persistent sidecar and an explicit durable handoff.
An ASGI POST can outlive F14 timeout: unknown mutating outcomes retain flags and
reservation and require manual recovery; no optimistic restoration or retry.
F31 runs outside execution ownership, keeps its atomic contract and separately
verifies originals. It never repairs application data. Missing journal discovery
after possible preparation commit reports incomplete, never not_required.

Experiment API is disabled by default, fixed-fixture-only, local Host/Origin
guarded and bounded. No request selects credentials, policies, URLs or paths.
Disk allocation has an atomic 64-instance quota including failed runs; history
has explicit caps. Retention is operator work, not automatic deletion. Default
backend import creates no lab files or sockets. Live listeners were not tested;
no public-service hardening claim. Trusted restart identity, live conditional
writes, actual SDK cohorts and crash recovery remain unresolved. See
EXPERIMENT_EXECUTION.md for bounds and provenance limitations.

## Current F15 and Planning boundaries — 2026-11-28

F15 evaluates private bounded internal evidence without requests or mutations.
Exact metadata/assertion checks detect mismatches, not forged provenance or
proof of reset/chronology. Never expose raw decoded documents. Missing evidence
is unevaluable; environment baselines cannot authorize cohort reconciliation.
F10 must capture evidence, enforce trusted target binding and preserve F29–F32.

Planning endpoints are read-only calculations with 4 KiB (states)/32 KiB (other)
body caps and a five-second receive deadline. They have hard algorithm budgets,
but no overall compute deadline or dedicated concurrent admission limit. Bind
the backend to loopback; local in-process QA is not public-service hardening.
No generated plan authorizes execution. Bank mock /flags does not implement
atomic CAS; a future controlled adapter must supply it genuinely, including the
history-dependent writer side effect within its appropriate transaction.

## Vultur Bank Sandbox boundary

The independent `sandbox-app` target contains fictional data only and the
documented intentional BANK-HISTORY-001 ledger defect. Run on
`127.0.0.1:8003` with one worker; do not expose it to a LAN or tunnel it for mobile
access. Remote development continues through Codex. Exact local Host/Origin,
JSON-only mutations, 8 KiB actual body limits, fixed validation/storage errors
and private dedicated SQLite files are implemented; these are not authentication
against local processes. No network client, environment/key loading or real
Flagsmith changes exist. Database path/parent directory are trusted server input.

POST `/reset` explicitly resets only this target's synthetic accounts, ledger,
transactions, writer setting and mock flags. Existing backend recovery databases
must never be used as its storage; unrelated database IDs/tables are rejected.
Changing mock flags does not repair persistent application data. The deliberate
defect bypasses no Vultur Shift safety guard; it resides entirely inside the
fictional target's posting logic. Resource bounds and detailed limitations are
in `sandbox-app/README.md`. Real SDK/executor integration needs separate work.
Fail closed on unknown or ambiguous instance/project/environment IDs. Explicit allowlist for disposable lab, no production or own-control writes. Bind local services to loopback; restrict URLs and redirects; avoid SSRF and arbitrary command execution. Management admin key can exceed app allowlist; use dedicated disposable infrastructure and keep keys outside agent environment, logs, fixtures and repo. Do not access credentials during review. No secrets in frontend or MCP.
Persist snapshot and recovery journal before mutation. Single experiment lock. Read back effective flags with bounded timeout before assertions. On errors restore touched values and verify read-back, detect concurrent edits and stop for manual recovery rather than overwrite unknown changes. Crash recovery is not guaranteed by finally; journal enables explicit restart recovery. Separate application reset and flag restoration. Never claim rollback repaired real data. Hard budgets independent of remote settings. Treat tool output as untrusted data, not authorization. Hooks are educational guardrails, not complete security boundaries.

## Implemented F29 authorization library

Trusted server-owned SafetyPolicy binds one local instance UUID and exact loopback URL to stable project/environment IDs and registered F03 target UUIDs. Empty policy collections authorize nothing. Explicit disposable classification and a matching current-revision grant are both required; own-control projects and production/reference/unknown environments deny. Classifications are operator assertions, not inferred from names or read permissions. Local instance UUIDs are not upstream Flagsmith fields; rotate them on instance replacement and replace active guard instances on policy changes.

Grants last at most 15 actual minutes; lifetime arithmetic and issue/expiration checks normalize to UTC, including DST boundaries. The guard obtains fresh F04 read-only compatibility evidence internally and rechecks expiration afterward. Fixed reason codes exclude raw exceptions and upstream bodies. Policies allow at most 128 environment classifications and 32 grants. No real environment is configured by tests or source defaults.

This is scoped library acceptance, not end-to-end write enforcement. A caller cannot use a previous SafetyDecision as an execution token. Future mutation adapters must invoke the guard at use time and independently enforce snapshots, durable journal, locking, conflict checks and restoration. Policy checks cannot prove an operator's disposable label is correct, detect silent database replacement under a reused identity, or eliminate all time-of-check/time-of-use races. No write operation or grant-creation endpoint currently exists.

## Implemented F30 snapshot boundary

Snapshots preserve only selected STANDARD environment-default enabled/value fields, with strict value tags and stable IDs. Overrides and multivariate allocations are unsupported and must not be touched by future execution using these snapshots. Capture is read-only and independent of mutation authorization; neither a saved snapshot nor read compatibility grants permission. Complete pre-write enforcement remains future work.

SQLite saves complete records atomically with synchronous FULL, private file checks and no application update/delete API. Conflicting same-ID saves fail. UPDATE/DELETE triggers are supplementary only: external INSERT OR REPLACE can replace records. All database writers are trusted; checksums are unkeyed, not encryption/authentication. Selected original remote values can be sensitive and remain internal plaintext recovery data in an ignored local database; they must never be public API output or logs. Captures across requests are non-atomic and do not detect every concurrent external edit. F01 still buffers upstream HTTP bodies before capture-level bounds. F31 conflict/readback and F32 journal integration remain required.

## Implemented F32 journal boundary

Journal creation atomically binds an existing checksum-validated snapshot, initial event and environment reservation. New intent events must commit before any future external request; subsequent attempted/confirmed/failed/unknown events represent distinct evidence. Expected typed-value hashes are checked against the original or last confirmed value. Failure can still have external effects; unresolved and confirmed mutations both retain restoration obligations. A journal confirmation is a trusted executor assertion, not independent external verification.

Append transactions serialize writers, validate full history, reject stale positions and conflicting event-ID reuse, and commit event/head/reservation changes together. Exact retries return the original event. Only cancellation before any intent releases an environment; dirty/manual-required journals remain reserved across restarts. SQL update/delete/replacement guards protect journal application records, but database writers remain trusted and checksums are not authentication. F30 snapshot replacement limitations still apply.

Restart discovery returns bounded validated summaries without executing recovery. F31 must verify current external state and conflicts, enforce F29, restore and independently verify before releasing dirty reservations. The F03 registry is process-local: trusted restoration of target identity after restart remains an explicit unresolved integration decision. Shared-database reservations do not prevent external Flagsmith changes or coordinate separate database copies. No live writes are authorized by the journal library.

## Implemented F31 restoration library

RestorationService validates journal/snapshot context and requires the current registered target UUID plus F29 authorization, including a recheck immediately before each conditional write. Unknown target identity after restart blocks. Only standard environment-default enabled/value fields recorded as touched are eligible; unexplained differences fail closed. Originals are explicit desired values, never toggles.

Restoration intent/attempts commit before adapter calls. Exceptions and interrupted attempts remain uncertain until a fresh read reconciles the original or expected pre-write value. Retry counts persist in journal replay and cannot reset on a new service invocation. Final restoration_verified requires a fresh complete original-configuration digest. Failed/partial/manual recovery retains reservations; verified restoration atomically releases them. Configuration recovery never implies application reset or repaired data.

A private persistent .restoration.lock sidecar provides nonblocking advisory exclusion on macOS/Linux. Lock the sidecar, never the SQLite file; keep the file after descriptor release to avoid inode replacement races. This is cooperative coordination for a common database path, not an external Flagsmith lock. All trusted mutation/runner paths must share appropriate coordination before live execution.

Live prerequisites remain unresolved: actual Management API mutation schema and conditional-write guarantees, fresh uncached live reads, trusted target identity across restarts, and runner-triggered restoration/guard integration. An adapter unable to atomically check its expected value must fail conditional_write_unsupported. No real write adapter is included. Snapshot/result live readiness stays explicitly unverified; mocks only validate orchestration contracts.
