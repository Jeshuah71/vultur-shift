# Controlled Distributed Consistency

F25–F28 are accepted in controlled library/API scope after independent QA:
831 backend tests and32 sandbox tests passed, Ruff/diff passed (2026-11-28).
No real Flagsmith SDK propagation, segment/identity cohort or multivariate
experiment is established by this milestone. F10/F16 remain incomplete.

## Actual implementation

`consistency_models.py` defines strict bounded requests, exact typed effective
configurations, per-instance readings, propagation samples, timelines and
censored disagreement windows. `consistency_observer.py` independently samples
2–4 distinct ASGI application instances, each with its own actual TTL cache.
The uncached instance reads current SQLite configuration on every observation;
a cached instance retains its earlier value until its real monotonic expiry.
There are no invented propagation timestamps or scheduled fake convergence.

`consistency_service.py` composes observation hooks in the existing typed scalar
experiment lifecycle. Cache priming occurs after snapshot/journal preparation
and before CAS. F29 authorization, durable F32 intent/attempt, genuine SQLite CAS
and independent control/F14 checks are preserved. Mutation acknowledgement is
recorded separately from application convergence. F31 runs after durable recovery
handoff; snapshots and original values remain unchanged by the observer.
Cancellation persists partial evidence after recovery and propagates cancellation.
Flag restoration does not claim cache reset or repaired application data.

The three server-owned fixtures change:

| Feature | Feature/state IDs | Original → expected |
|---|---|---|
| credit_limit | 1001/2001 | integer1000 → integer2000 |
| policy_label | 1002/2002 | string strict → string relaxed |
| lab_switch | 1003/2003 | Boolean false → true |

All use matching environment-default context and exact target/scope identity.
No API input can select a URL, credentials, feature IDs, custom values, SDK
identity, executable expression or adapter. Values are fictional fixture data.
Canonical comparison includes feature identity, feature-state identity, type and
value; Boolean true is distinct from integer1. Instance UUID/context binding is
checked before interpreting observed values.

## Measurements and interpretation

First expected observation uses monotonic time relative to the acknowledged
control write. Each reading records its own completion time and actual typed
configuration. A shared frame is sequential sampling, not an atomic distributed
snapshot. Cache_hit and differences are retained per instance.

- converged: observed exact expected values within the measurement deadline.
- stale: observed exact baseline values.
- inconsistent: observed other valid values/identities.
- unavailable: no usable observation within the request bound.
- late: usable values arrived after the deadline; retain them, but never use them
  to establish within-budget convergence or first_expected_ms.

Frame agreement distinguishes divergent, converged, uniform_stale,
uniform_inconsistent and unknown. Equal stale values are not inter-instance
disagreement and do not establish expected convergence. Missing/late samples do
not prove agreement. Windows preserve first/last observed disagreement and first
later known agreement (including agreement on a wrong value); unknown gaps are
marked incomplete and open intervals censored. These are observed boundaries,
not exact physical event times. Poll interval and each actual sample timestamp
remain available to visualization clients.

A failed subsequent control/F14 verification downgrades overall outcome to
uncertain even if application measurements reached convergence. Separate
control_outcome/control_code and recovery remain visible. Failed baseline reads
produce bounded uncertain evidence without fabricated baseline values.

Async timeouts are cooperative: synchronous SQLite work can exceed a deadline
before the event loop dispatches cancellation. A second monotonic check after
read completion classifies such values late. Cleanup/restoration may extend wall
completion; no hard real-time interruption or crash-recovery proof is claimed.

## Reproduce

From repository root:

```sh
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.consistency_demo
```

This creates temporary private SQLite databases, no listeners or credentials.
One actual final demonstration (times vary with scheduling/load):

| Feature | Uncached first expected, ms | Cached first expected, ms | Cached stale reads |
|---|---:|---:|---:|
| credit_limit | 0.633 | 75.049 | 6 |
| policy_label | 0.713 | 85.921 | 7 |
| lab_switch | 0.694 | 86.663 | 7 |

All three converged, independent control checks matched, and F31 recovery was
verified. Defaults were cachedTTL80ms, uncachedTTL0ms, polling10ms. TTL starts at
priming before acknowledgement, so remaining TTL after acknowledgement is shorter.
These are individual local observations, not calibrated benchmarks or SDK metrics.
Four-instance distinct-TTL operation, both-uncached operation, unavailable reads,
timeouts, poll exhaustion and cancellation are covered by automated tests.

## APIs and limits

Use the existing opt-in `app.experiment_server`; normal backend import leaves
execution disabled. Local Host/Origin protections remain enforced.

| Endpoint | Contract |
|---|---|
| POST /api/consistency/experiments | ConsistencyRequest → persisted ConsistencyReport |
| GET /api/consistency/experiments/{report_id} | Immutable revalidated report |
| GET /api/consistency/experiments?limit=20&after=UUID | Keyset page of safe reports |

Example request:

```json
{
  "feature": "credit_limit",
  "timeout_ms": 500,
  "poll_ms": 10,
  "max_polls": 64,
  "instances": [
    {"name": "uncached", "ttl_ms": 0},
    {"name": "cached", "ttl_ms": 80}
  ]
}
```

Requests:4KiB streamed,5s receive deadline, strict unknown-field rejection.
2–4 unique instance names;TTL0–1000ms; timeout20–2000ms; poll5–100ms and no
larger than timeout;2–64 rounds. History pages1–50. Results reuse private
append-only checksummed artifacts:1024 total artifacts,256KiB per record, shared
64-instance allocation quota and single-run admission. A consistency experiment
reserves one owned control instance plus at most four in-memory application
caches; it does not allocate four persistent Bank databases. No automatic
retention deletion. Existing experiment record schema is unchanged.

422: invalid declarations/cursors,413: oversized input,403: local origin rejected,
404: missing report,409: busy lab,503: disabled/unavailable/integrity failure.
OpenAPI documents typed request/report contracts. Reopening history does not
authorize execution/rebinding against an old target identity.

## Verification and remaining limitations

20 consistency tests plus7 API tests contribute to the80 added backend tests.
Independent QA verified corrections for late convergence, hidden post-measure
control failure and baseline-read error handling. No remaining scoped blocker.
Additional restoration-conflict/cancellation-stage tests and fewer wall-clock
assumptions in real-cache tests remain useful. Actual cache tests and injected
clock tests are explicitly distinct. No frontend files were changed.
