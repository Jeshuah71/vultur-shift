# Feature catalog
All 40 are target scope, not completed functionality. P0 first, then P1/P2; priorities determine implementation order, not feature removal. All require implementation and evidence.

## Connection Studio

| ID | Feature | Priority | Acceptance criterion |
|---|---|---|---|
| F01 | Instance Connector | P0 | Connect to a configured self-hosted Flagsmith URL; report actual connectivity without revealing keys. |
| F02 | Environment Explorer | P0 | List projects, environments and feature states from verified Management API endpoints; redact keys. |
| F03 | Target Registration | P0 | Register an allowed local HTTP target and reset/observation contracts; reject unapproved destinations. |
| F04 | Compatibility Check | P1 | Report version and tested read/write capabilities; unsupported or untested capabilities are explicit. |

## State Space Explorer

| ID | Feature | Priority | Acceptance criterion |
|---|---|---|---|
| F05 | State Generator | P0 | Generate deterministic boolean configurations with a hard case budget; test count and uniqueness. |
| F06 | State Graph | P0 | Represent states and directed one-change edges; verify 2^n nodes and n*2^n edges for unconstrained boolean spaces. |
| F07 | Pairwise Generator | P1 | Generate a deterministic reduced suite and independently verify all feasible pair-value interactions. |
| F08 | Constraint Engine | P2 | Accept declarative constraints without eval; reject invalid states and report feasible coverage denominator. |

## Transition Intelligence

| ID | Feature | Priority | Acceptance criterion |
|---|---|---|---|
| F09 | Transition Generator | P0 | Generate ordered single-parameter changes with bounded sequence length. |
| F10 | Sequence Runner | P0 | Apply changes through the real Management API, observe effective state, execute assertions and record outcomes. |
| F11 | Order Sensitivity Detector | P1 | Compare runs from identical initial application and flag state to the same final configuration; report divergent outcomes, including identity cohorts. |
| F12 | Transition Coverage | P1 | Report observed directed edges separately from generated or attempted edges; disclose denominator. |

## Experiment Runner

| ID | Feature | Priority | Acceptance criterion |
|---|---|---|---|
| F13 | Scenario Builder | P0 | Validate a reusable scenario with start state, ordered changes, target operations, identities and assertions. |
| F14 | HTTP Assertion Engine | P0 | Run bounded HTTP requests and check status, JSON paths and expected values; distinguish transport and assertion errors. |
| F15 | Invariant Testing | P0 | Evaluate declared business invariants, including ledger conservation and idempotency, even on HTTP 200; use cohort-specific assertions. |
| F16 | Remote Config Testing | P2 | Run bounded candidate numeric/string values and identity/segment/multivariate experiments where supported; record effective values. |

## Fault Intelligence

| ID | Feature | Priority | Acceptance criterion |
|---|---|---|---|
| F17 | Failure Fingerprinting | P1 | Group failures by stable assertion ID and error class; do not imply identical root cause. |
| F18 | Failure Replay | P0 | Replay a recorded sequence from a verified reset baseline and compare failure signatures. |
| F19 | Failure Minimizer | P1 | Remove operations and rerun from reset baseline with bounded attempts; report observed reduction, not guaranteed global minimum. |
| F20 | Configuration Diff | P1 | Compare initial/final states, ordered operations, assertions and observed responses across runs. |

## Safe Path Discovery

| ID | Feature | Priority | Acceptance criterion |
|---|---|---|---|
| F21 | Validated Path Finder | P1 | Find candidate paths on observed passing edges and rerun complete paths from reset baseline before labeling validated. |
| F22 | Shortest Tested Path | P1 | Use BFS for shortest candidate in the observed unweighted graph; report no path if unreachable. |
| F23 | Path Risk Indicators | P2 | Expose observed failure, latency, unknown edges and coverage limitations; no probability or production safety guarantee. |
| F24 | Release Plan Export | P2 | Export ordered tested steps and evidence with explicit environment and limitations; no production execution. |

## Distributed Consistency

| ID | Feature | Priority | Acceptance criterion |
|---|---|---|---|
| F25 | Propagation Latency | P1 | Measure monotonic time from acknowledged update to first observed expected application state with timeout. |
| F26 | Instance Drift Detector | P2 | Compare effective configuration observed by at least two demo instances under matching identity. |
| F27 | Consistency Window | P2 | Record observed divergence intervals and polling resolution; mark censored timeout samples. |
| F28 | Cache Experiment | P2 | Compare controlled cached/polled and uncached demo targets; report actual observations. |

## Safety and Recovery

| ID | Feature | Priority | Acceptance criterion |
|---|---|---|---|
| F29 | Environment Safety Guard | P0 | Fail closed unless explicit instance, project and environment identifiers match a disposable allowlist; never target production or own control project. |
| F30 | Configuration Snapshot | P0 | Persist original touched configuration before writes, including supported value types and overrides if touched. |
| F31 | Automatic Restoration | P0 | Restore on completion or handled failure, independently read back and verify; report application reset separately. |
| F32 | Recovery Journal | P1 | Persist pending restoration and step progress before mutation; recover interrupted run with conflict checks and manual escalation if necessary. |

## Visualization and Analytics

| ID | Feature | Priority | Acceptance criterion |
|---|---|---|---|
| F33 | Interactive Graph | P0 | Render actual states and directed edges with selected details and passed/failed/unknown distinctions. |
| F34 | Execution Timeline | P0 | Display ordered actual operations, timestamps, assertions and recovery state. |
| F35 | Coverage Dashboard | P1 | Derive metrics from recorded runs, including cohort results; no synthetic success metrics. |
| F36 | Experiment History | P1 | Persist and retrieve experiments in SQLite across restarts. |

## Developer Ecosystem

| ID | Feature | Priority | Acceptance criterion |
|---|---|---|---|
| F37 | CLI | P1 | Run a scenario and return machine-readable results and meaningful exit status locally. |
| F38 | YAML Scenarios | P1 | Load safe YAML and validate against same scenario schema as HTTP API. |
| F39 | CI/CD Integration | P2 | Provide a documented local quality gate and portable CI command; no dependence on hosted Actions minutes. |
| F40 | Vultur MCP Server | P2 | Expose read-only experiment listings, details, failures and validated paths; no credentials or mutation tools. |
