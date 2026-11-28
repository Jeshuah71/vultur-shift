# Controlled Experiment Execution

## Latest continuation

The fault-to-release workflow extends this controlled execution guide; see
[FAULT_INTELLIGENCE.md](FAULT_INTELLIGENCE.md). Latest verification is751 backend
and32 sandbox tests; scoped acceptance27/40. Private immutable declarations now
support replay, reduction and path validation; public history remains redacted.
F10 live integration and F16 full remote/cohort experiments remain unaccepted.

The controlled milestone executes real Bank ASGI handlers and separate private
SQLite databases without a listening target or Flagsmith connection. It proves
the history-dependent demonstration, not live Management API compatibility.
Scoped accepted features: F11 comparison library, F12 observed coverage, F36
history. F10's real Management API criterion remains blocked. Total:19/40;
all40 catalog features remain targets.

## Architecture and source inventory

New application modules:

- `backend/app/runner_transition.py`: F29 checks, F32 write-ahead events, CAS,
  separate control/application observations and confirmation.
- `backend/app/sequence_runner.py`: F13 ordered steps, F14 private evidence, F15
  checks, bounded execution/cancellation and F31 handoff.
- `backend/app/controlled_bank_reset.py`: only a pristine all-false reset.
- `backend/app/controlled_safety.py`: explicitly controlled read evidence; no
  network client, credential loading or live verification claims.
- `backend/app/experiment_lab.py`: server-owned fresh fixtures, grants, paths,
  ASGI/store binding, single-run admission and atomic disk allocation quota.
- `backend/app/experiment_models.py`: bounded safe result/chronology DTOs.
- `backend/app/experiment_history.py`: immutable SQLite results/comparisons.
- `backend/app/experiment_comparison.py`: conservative matched-history checks.
- `backend/app/transition_coverage.py`: actual directed-edge evidence sets.
- `backend/app/experiment_router.py`: bounded local experiment/evidence routes.
- `backend/app/experiment_demo.py`: standalone controlled demonstration.
- `backend/app/experiment_server.py`: explicit loopback-only API opt-in.

Modified application modules: `backend/app/main.py` registers the router;
`backend/app/safety_guard.py` adds trusted controlled probe injection while
preserving default live behavior and all policy checks;
`sandbox-app/bank_sandbox/store.py` adds atomic `reset_if_pristine()`.
Existing genuine CAS and writer initialization remain intact.

New tests: `test_sequence_runner.py` (19), `test_experiment_evidence.py` (23),
`test_experiment_router.py` (9). Three reset tests extend sandbox
`test_conditional_flags.py`. Full milestone:681 backend/32 sandbox tests passed,
Ruff/diff passed; independent QA found no remaining controlled-scope blockers.

## Run locally

From repository root, no installation needed with the existing backend venv:

```bash
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.experiment_demo
```

The default demonstration uses temporary databases. To persist local evidence:

```bash
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.experiment_demo --directory /private/tmp/vultur-controlled-lab
```

The directory must be server-owned/private (0700); new directories are created
privately. Keep the recovery DB separate from each Bank DB. Database paths are
trusted operator inputs, never HTTP fields. Reusing the directory retrieves
prior history; a new process gets new registry/scope identities and cannot
silently resume old experiments or compare mismatched incarnations.

The normal backend leaves execution disabled. Explicit local API opt-in:

```bash
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.experiment_server --directory /private/tmp/vultur-controlled-api
```

This binds127.0.0.1:8002 with one worker. These startup commands were not run as
live listeners by QA; APIs were tested in-process. No environment credentials
are needed or loaded by controlled execution. The Bank itself has no listener.

## API

| Method/path | Contract |
|---|---|
| GET /api/experiments/capabilities | Controlled/disabled state and fixed fixture names; live_writes=false |
| POST /api/experiments | `{ "scenario_id": "bank-schema-first" }` or bank-engine-first only |
| GET /api/experiments | UUID-keyset page; limit1..50, optional after UUID |
| GET /api/experiments/{experiment_id} | Safe immutable result, chronology, invariant and recovery summaries |
| POST /api/experiments/compare | `{ "left_id": "UUID", "right_id": "UUID" }`; validated comparison persisted |
| GET /api/experiments/comparisons/{comparison_id} | Revalidated persisted comparison |
| POST /api/experiments/coverage | `{ "experiment_ids": ["UUID", "UUID"] }`,1..50 unique IDs, same context/selection |

POST requires application/json and at most4096 actual streamed bytes with5s
body-receive deadline. Unknown fields/types/fixtures reject422; invalid JSON
uses fixed invalid_request. No arbitrary scenario, destination, credentials,
executable expression or database path is accepted. Host must be localhost:8002
or127.0.0.1:8002; Origin must match the approved backend or local5173 frontend;
duplicate Host/Origin and cross-site requests reject403. These are local browser
guards, not authentication or public-service hardening.

Unconfigured lab:503/controlled_lab_not_configured. Concurrent run:409/
experiment_busy. Instance quota:503/lab_capacity_exceeded. Missing experiment/
comparison:404; invalid/nil selectors:422. History corruption/storage errors use
fixed503 codes. Business invariant failure is a completed diagnostic HTTP200
with execution=failed; inspect the structured result, not just HTTP status.

## Verified outcomes

Both histories use equivalent pristine baselines, identical settled transfer
workloads and identical final all-true Boolean configurations. Both preserve
account balances totaling150000 cents. Schema-first has both ledger postings and
passes. Engine-first has one credit posting and independently violates ledger
conservation, account reconciliation and posting completeness. Restoring all
flags to false does not repair that ledger. History stores classifications,
bounded counts and canonical fingerprints, not private response documents,
request keys, headers or expected assertion values.

F11 compares baseline/workload/interleaving/specification fingerprints, contexts,
identity-definition fingerprints, final verified configuration, transition
multisets/orders and evaluable business evidence. Identity/cohort metadata is
validated by the reusable comparison library; the actual runner supports only
environment evaluation. No live SDK/segment/trait execution is claimed.
Matched observed divergence is not a general causal or production-safety proof.

F12's denominator is the canonical selected graph (six flags:384 directed edges).
The two histories confirm8 unique edges (2.083333%), leaving376 untested. Prefix
edges have confirmed effective flags but unknown business outcomes. Only a
qualifying downstream business checkpoint labels passed/failed. The shared final
edge appears in both sets across the two histories, which is intentional.
Coverage counts ordered scenario transitions; reset and recovery operations are
separate safety activity and do not inflate experimental coverage. Stable HTTP
status/assertion differences also contribute matched divergence; latency alone
does not. HTTP-only differences are reported separately from business findings.

## Safety and resource limits

- F29 policy/grant/protected-resource/expiry checks run, including immediately
  before CAS. Controlled read evidence is explicitly injected and never claims
  real Flagsmith verification. No live write adapter is available.
- F30 originals and F32 reservation exist before reset/configuration effects.
  Pristine reset verifies all-false flags, writer and business fixture inside
  one SQLite transaction; it cannot erase a competing flag edit/prior workload.
- Each transition persists intent/attempt before genuine storage CAS including
  writer initialization, then requires fresh control and actual HTTP evaluation.
- Execution uses the same persistent sidecar as F31. Durable recovery handoff
  occurs before unlock; F31 is invoked afterward, preventing nested-lock deadlock.
- Uncertain POSTs may outlive F14 timeouts in worker threads. They retain flags/
  reservation and require manual recovery until quiescence is independently
  established. No automatic retry or unsafe restoration is attempted.
- Cooperative execution deadline60s; cancellation drain15s; synchronous SQLite
  and separately bounded F31 recovery may extend total elapsed time. F31 retains
  its existing retry/step limits. A crash can skip finally; no crash-recovery
  guarantee is inferred from handled-exception tests.
- Ten selected flags,10 transitions,32 workload operations and existing F13–F15
  byte/collection budgets remain. History:1024 experiments/1024 comparisons,
  256KiB records,50-item pages. Private Bank allocation:64 durable slots, reserved
  atomically before mkdir; failed runs also consume a slot. Evidence is never
  silently deleted to make room. Explicit operator retention work is future work.
- UUID pagination is ordered by UUID, not wall-clock creation time. Chronology
  contains ordered monotonic elapsed events. History records are immutable
  completion observations, not live recovery status dashboards.
- Checksums are integrity checks, not authentication against a database owner.
  Advisory ownership covers cooperating users of one DB path. Value CAS has ABA
  limits. Trusted target rebinding across restarts and live conditional-write
  contracts remain unresolved.

## Engineering concepts

Write-ahead logging preserves recovery obligations before side effects. Atomic
CAS prevents a read/write race while initializing the writer in the same
transaction. State machines reject illegal journal transitions. Dependency
injection isolates controlled adapters without weakening authorization.
Independent test oracles reconstruct business integrity instead of trusting a
target's success response. Conservative comparison checks prevent incomparable
experiments from being labeled order-sensitive. Set aggregation separates
actual directed-edge evidence from mathematical graph coverage.
