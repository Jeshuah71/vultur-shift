# Fault Intelligence and Validated Release Planning

Verified 2026-11-28: 751 backend tests, 32 sandbox tests, Ruff and diff checks.
F17–F24 accepted in controlled/library/API scope; total27/40. F16 partial,
F10 live criterion unresolved. All40 original features remain targets.

## Reproduce locally

From repository root, with existing dependencies:

```sh
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.fault_demo
cd backend
.venv/bin/python -B -m unittest discover -s tests -q
cd ../sandbox-app
../backend/.venv/bin/python -B -m unittest discover -s tests -q
cd ..
backend/.venv/bin/python -B -m ruff check --no-cache backend/app backend/tests sandbox-app
git diff --check
```

The standalone demo uses temporary SQLite databases and in-process ASGI, without
a network listener. Optional `--directory` is for a trusted private local path;
it persists synthetic declarations, snapshots and experiment evidence.

Actual demonstration: both histories reach equal final Boolean configurations
and execute equivalent transfers; schema-first passes while engine-first fails
independent ledger invariants. Replay reproduces the failure under a new UUID.
Default bounded reduction retained5 of8 steps in12 executions. A fresh complete
schema-first path validates; JSON export is passive. Risk still exposes
conflicting history observations and missing intermediate business checkpoints.
Integer candidates2000 and4000 independently matched and restored original1000.

## Components

| Module (`backend/app/`) | Responsibility |
|---|---|
| experiment_manifests.py | Private declarations, provenance and bounded immutable artifacts |
| failure_fingerprints.py | Stable normalized failure grouping, not root-cause equivalence |
| fault_intelligence.py | Trusted source verification, fresh replay and bounded reduction |
| experiment_diff.py | Deterministic Boolean/typed configuration and safe evidence differences |
| release_planning.py | Compatible evidence graph, BFS, fresh validation and risk indicators |
| release_service.py | Persistent release plans and authorized controlled execution composition |
| release_export.py | Passive JSON/Markdown with environment, evidence and recovery context |
| remote_config_testing.py | Partial F16: owned typed scalar target, actual CAS and F29–F32 |
| intelligence_router.py | Strict bounded HTTP contracts |
| fault_demo.py | Complete local fault-to-release demonstration |

Existing experiment_lab.py, experiment_models.py, experiment_history.py and
main.py integrate manifest capture, provenance, legacy-safe storage and routes.

## Architecture and algorithms

Fingerprints normalize stable assertion/invariant/error distinctions and exclude
run UUIDs, timestamps and irrelevant metadata. Equal fingerprints suggest a
recurring failure pattern, not proof of identical root cause.

Replay verifies source history, private declaration, scope, fixture, baseline,
workload and current registered target before executing with a new identity.
The child history and manifest are independently checked against returned results.
Uncertain or unevaluable evidence never establishes reproduction. Restart history
retrieval works; execution after restart requires trusted rebinding and currently
refuses unknown target identities. Old history without manifests is readable but
not replayable. Original legacy storage bytes remain unchanged.

Reduction uses bounded delta-debugging/removal trials with reset per attempt.
Referenced invariant operations are dependencies and cannot simply be deleted.
Every candidate passes F13 validation and reproduces the same failure predicate
before becoming the best result. Empty candidates are invalid, not executions.
Report statuses distinguish reproduced, unresolved and non-reproduced results;
no global minimum is claimed.

BFS operates on an unweighted directed graph of observed passing edges within
strictly comparable target/scope/cohort/baseline/workload contexts. A synthesized
candidate is not a complete tested path. Fresh full-path execution from reset,
verified business outcomes and restoration are required for `validated` status.
Negative/uncertain records remain in plan-level evidence for risk assessment.
A source workload interleaved among configuration steps is currently refused for
fresh synthesis (`workload_interleaving_requires_preservation`), rather than
silently moved after transitions. No globally safe edge or calibrated probability
is inferred from a single history.

Typed scalar testing uses exact integer/string types, stable feature/state IDs,
separate independent HTTP observation and atomic SQLite conditional writes.
Boolean is not accepted as integer. Values in public reports/diffs are bounded
type/hash summaries. Candidate values are provided only to the owned target.
This is not a real Flagsmith evaluation or identity/segment/multivariate test.

## Bounds and trust boundaries

- Existing experiment API remains disabled until a trusted local lab is configured;
  reuse setup in EXPERIMENT_EXECUTION.md. Local-write protections remain enforced.
- Streamed API request parsing:4KiB and5 seconds; strict closed schemas.
- API evidence selection:1–50 experiments. Library graph sources max64; risk
  permits one additional fresh validation record (65 total).
- Reduction: default12/max16 executions, default30/max60 seconds cooperative
  admission and64 candidate checks. Recovery can extend elapsed cleanup time.
- Typed scalar candidates:1–8 unique values; signed64-bit integers or strings
  up to128 characters; only fixed credit_limit/policy_label definitions.
- Shared owned-instance allocation max64. Typed runs have cooperative30-second
  admission; safe restoration is not skipped to meet a clock deadline.
- Manifest/artifact tables:1024 records per table,256KiB per record; append-only,
  checksummed, immutable application storage. Hashes do not defeat a malicious
  database administrator. Exports max256KiB; no execution or credentials.
- No public arbitrary scenario/URL/code upload. Private trusted declarations
  retain necessary synthetic workload data; public history excludes raw response
  documents and sensitive headers. These are local engineering APIs, not an
  Internet-facing authenticated multi-user execution service.
- Preserve genuine atomic CAS, write-ahead journaling, independent observation,
  authorization, ownership and explicit recovery. Live Flagsmith writes remain
  unauthorized/unverified; no safety contract was relaxed.

## Tests and independent QA

New files under backend/tests/: test_fault_evidence.py (22),
test_intelligence_storage.py (5), test_intelligence_router.py (5),
test_intelligence_workflow.py (11), test_remote_config_testing.py (7),
test_release_planning.py (20):70 new tests total.

Independent QA reviewed the milestone once. Fixed findings: unsupported workload
interleaving could be reordered during fresh validation; empty reduction
candidates could fail result validation; risk incorrectly rejected64 source
records plus a validation child. Regression tests cover all three. A narrow
followup verified legacy canonical storage compatibility and corruption rejection.
No blocking findings remain for accepted scopes. Additional scalar-service
cancellation/admission/conflict tests remain useful; underlying F31 contracts
already cover recovery failure classes. Passing tests do not prove all possible
concurrent/crash behaviors. Frontend101 remains an older reported result.

## Remaining work

F16 full integration needs verified SDK evaluation and supported identity,
segment and multivariate experiments; live mutation prerequisites remain blocked.
F10 needs actual verified Management API guarantees and trusted persistent target
identity/rebinding. Faithful interleaved path synthesis is unsupported. Frontend
integration, broader target adapters, deployment/security review and unaccepted
F25–F28/F33–F35/F37–F40 remain implementation targets. Next independent backend
milestone should address F25–F28 against these evidence APIs while preserving
blocked live criteria; frontend integration can proceed separately.
