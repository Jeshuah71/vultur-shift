# Vultur Bank Sandbox

2026-11-28 controlled execution checkpoint:32 sandbox tests pass. BankStore now
offers internal atomic compare_and_set_flag() sharing writer initialization with
the existing /flags operation, and reset_if_pristine() which refuses used data
or non-false flags within one SQLite write transaction. Neither adds a public
mutation endpoint or live Flagsmith integration. The controlled backend runner
uses real ASGI workload/observation handlers and separate private databases;
configuration restoration does not repair the intentional ledger defect. See
[the execution guide](../docs/EXPERIMENT_EXECUTION.md). Older standalone-only
scope statements below describe the original sandbox checkpoint.

A separate, deliberately defective FastAPI/SQLite target for studying software
transitions. All accounts, cents and transactions are fictional. There is no
bank integration, SDK client, credential loading, external request or payment.

This minimum implementation was created with Codex AI assistance under the
human's Supervised Agent Implementation authorization on 2026-11-26. It does
not implement or accept F10/F11/F15 or any additional feature-catalog item.

## Run locally

Use the existing backend virtual environment; no installation is needed in the
current workspace. From the repository root:

```bash
cd sandbox-app
../backend/.venv/bin/python -B -m uvicorn bank_sandbox.main:app --host 127.0.0.1 --port 8003 --workers 1
```

Startup creates an ignored, private `sandbox-app/vultur_bank.sqlite3` only if it
does not already exist. Restart preserves the database; startup does not reset
an existing bank. Do not point the app factory at a backend snapshot/journal
database. Unrelated database application IDs/tables are rejected. The configured
path and its parent directory must be trusted and local, with no concurrent
filesystem replacement. SQLite and its journals contain only synthetic data.

Bind only to loopback. Host is restricted to `127.0.0.1:8003` or
`localhost:8003`. There is no authentication or remote/mobile-facing exposure;
continue operating through the existing remote Codex session. Do not add a
public tunnel. Host/Origin guards do not protect against other local processes.

## Repeatable demonstration without starting a server

From `sandbox-app/`:

```bash
../backend/.venv/bin/python -B -m bank_sandbox.demo
```

This runs real HTTP handlers in-process using TestClient and real temporary
SQLite files, prints the actual evidence as JSON and exits nonzero if the
demonstration does not reproduce. It opens no listening port. Temporary demo
databases are removed on exit; their outcomes are checked after closing and
reopening each application first.

Both runs reset to fixture `bank-v1`: Alice 100,000 cents, Bob 50,000 cents,
empty transaction/ledger tables, all six flags false and writer schema 1.
Only the order of the first two flag changes differs:

| Run | Ordered activation | Final six flags | Transfer | Ledger result |
|---|---|---|---|---|
| Consistent | `ledger_schema_v2`, then `transaction_engine_v2` | All true | Alice to Bob, 1,000 cents | Debit −1,000 and credit +1,000 |
| Defective | `transaction_engine_v2`, then `ledger_schema_v2` | All true | Same request/key | Credit +1,000 only |

After those first two changes, both runs enable `fraud_detection`,
`instant_transfers`, `idempotency_guard`, then `balance_cache`. Neither run
performs transactions between flag changes. Same initial data, final effective
flags and workload; different persisted ledger. Both account balance totals
remain 150,000 cents. The defective ledger sum is +1,000 cents and Alice's
ledger-derived balance disagrees with her stored balance. Checking only account
totals or HTTP 200 would miss the defect.

## Intentional defect: BANK-HISTORY-001

`BankStore.change_flag` persists the ledger writer's schema when the transaction
engine changes from disabled to enabled. Enabling the ledger schema later
**intentionally fails to migrate that writer setting**. In `_post`, a stale
legacy writer operating against schema v2 intentionally drops the debit entry,
while posting the credit and updating both balances. This simulates a faulty
schema-compatibility branch; it is not a claimed Flagsmith or SQLite defect.
The ledger keeps a common signed-delta representation plus a schema label;
this demo does not implement a real physical SQL schema migration.

Educational points:

- SQLite atomicity means all the statements commit or none do. It does not make
  incorrect business logic correct: the missing debit was never submitted.
- A final flag vector is not complete application state. `writer_schema` and
  historical ledger rows also influence behavior and assertions.
- Turning flags off or reinitializing the writer cannot recreate missing past
  ledger entries. Only explicit sandbox reset clears this synthetic history.
- `/observe` reconstructs expected debit/credit entries from transfer facts and
  independently checks each account, instead of trusting the posting routine.

A future repaired implementation would migrate/rebind the writer on schema
changes or reject an incompatible configuration before posting, with replay
tests. The defect remains intentional for transition-testing demonstrations.

## Local HTTP contract

All mutations require `Content-Type: application/json` (including `/reset` and
`/settle`, for which send `{}`). Browser Origin, if present, must exactly match
one of the two approved local origins. Cross-site browser writes are denied.
Actual request bodies are bounded to 8,192 bytes, including chunked bodies;
duplicate Host/Origin/Content-Type headers fail closed. Validation and database
errors return fixed codes rather than request inputs, SQL or filesystem paths.

| Method | Path | Contract |
|---|---|---|
| GET | `/health` | Process liveness and mock/sandbox labels |
| GET | `/observe` | Effective mock flags, writer setting, accounts, transfers, ledger and invariants |
| POST | `/reset` | Atomically reset synthetic data **and mock flags** to `bank-v1` |
| POST | `/flags` | One local transition: `{"name":"ledger_schema_v2","enabled":true}` |
| POST | `/transactions` | Submit the request below; returns ID, status and replay marker |
| POST | `/settle` | Atomically post all pending transfers in ID order, using current flags |

```json
{
  "source": "alice",
  "destination": "bob",
  "amount_cents": 1000,
  "idempotency_key": "lesson-1"
}
```

Accounts must differ. Amounts are strict positive integer cents, up to 100,000;
floats, strings and Boolean amounts are rejected. Keys are 1–64 ASCII letters,
digits, underscores or hyphens. Unknown fields and accounts are rejected.

The F03 target declaration can now describe POST `/reset` and GET `/observe`
on the approved port. Automatic registration, a running-target probe, F10
execution and any real Flagsmith operation remain separate future work.

## Meaning of the six mock flags

| Flag | Behavior |
|---|---|
| `transaction_engine_v2` | Increase submission limit from 50,000 to 100,000 cents; initialize persisted writer on rising activation |
| `ledger_schema_v2` | Label new ledger entries as schema 2; participate in the documented writer defect |
| `fraud_detection` | Reject new submissions above the synthetic 20,000-cent threshold |
| `instant_transfers` | Post on submission when true; otherwise queue until `/settle` |
| `idempotency_guard` | Replay first accepted matching request key without reposting; reject different payload reuse |
| `balance_cache` | Return the cached visible balance; cache is updated atomically on every posting regardless of flag |

With idempotency disabled, repeated keys intentionally create separate
transactions. Re-enabling it uses the earliest accepted matching key and cannot
undo prior duplicates. A replay returns the current pending/posted status, not
a byte-for-byte copy of the first response. Rejected submissions do not reserve
keys. Checks for balance/ledger consistency do not assert request-key uniqueness
when this guard is disabled.

Pending transfers reserve source funds; reservations also constrain instant
submissions. They have no ledger or balance effects before settlement. Fraud
and amount policies are checked at submission, not retroactively at settlement;
settlement uses current engine/schema flags for posting. A successful pending
submission does not guarantee compatibility with a later flag configuration.

`BEGIN IMMEDIATE` serializes each complete write operation across cooperating
processes sharing the file, including idempotency lookup. Reads use a consistent
SQLite snapshot. There are at most 1,000 accepted transactions / 2,000 ledger
entries between resets, a one-second SQLite lock timeout and two fixed accounts.
Observation is bounded by those limits, not paginated. SQLite stores cents as
integers, avoiding floating-point rounding. No clock-dependent fixture data,
random IDs, ORM, background worker, fees or external infrastructure is involved.

## SDK extension boundary and limits

`flags.py` defines `FlagEvaluator.is_feature_enabled(feature_name) -> bool` and
validates complete six-flag Boolean snapshots. This method shape follows the
evaluated flag-set object in the
[official Python SDK documentation](https://docs.flagsmith.com/integrating-with-flagsmith/sdks/server-side?language=python)
(checked 2026-11-26). A synthetic SDK-shaped object is tested structurally.
The running app constructs only `MockFlagEvaluator` from its transaction's
SQLite flag snapshot. No live SDK adapter, package installation, identity,
segment, remote config, multivariate behavior or SDK freshness guarantee is
implemented or validated. Before a future adapter, define how externally
observed changes trigger durable writer initialization and how evaluation
failure blocks operations. `/flags` must remain mock-only.

These endpoints never restore or mutate real Flagsmith flags. Sandbox reset
is independent of F31 configuration restoration and must never delete its
snapshot/recovery records. The API intentionally reports invariant failure
after a defective successful transaction; it does not claim production safety.

## Tests

From `sandbox-app/`, using the existing local environment:

```bash
../backend/.venv/bin/python -B -m unittest discover -s tests -v
../backend/.venv/bin/python -B -m ruff check --no-cache bank_sandbox tests
```

Tests block socket connections, create temporary databases, exercise real
transactions/HTTP handlers, and include durable divergent history, replay,
reservations, serialization, SQL-failure rollback and redacted local guards.
The existing TestClient/HTTPX deprecation warning is not suppressed. Runtime
dependency declarations are not a verified clean-install lockfile. No new
dependencies were installed; current execution evidence is in `docs/STATUS.md`.
