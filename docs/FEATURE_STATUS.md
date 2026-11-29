# Feature status
Acceptance is recorded only after verified criteria; evidence and limitations are in STATUS.md.

Current scoped acceptance: **35/40** (2026-11-28). F05–F09 also have bounded
planning HTTP adapters, independently reviewed with56 endpoint tests. This
extends API scope without accepting another feature. Planning is not execution.

- [x] F01 — accepted for the configured local learning instance; human-reported live check plus 20 automated tests and independent QA.
- [x] F02 — accepted for Sandbox/Development; human-reported live project/environment/feature-state discovery, 39 regression tests and independent QA; raw values and keys excluded.
- [x] F03 — process-local target metadata registration accepted; allowlist/contracts, 58 regression tests and independent QA; no execution or Flagsmith authorization.
- [x] F04 — scoped read-only compatibility reporting accepted; 76 tests, independent QA and human-reported live check; version unknown and writes/target execution untested.
- [x] F05 — validated pure boolean generator accepted; 10-flag/1024-case hard ceilings, deterministic IDs/counts/uniqueness, 91 tests and independent QA.
- [x] F06 — pure Boolean graph builder accepted; one-flag directed metadata, retained-state/budget guards, 106 tests and independent QA; transitions remain possible only.
- [x] F07 — deterministic greedy pairwise suite and independent feasible-pair verification accepted; 126 tests and QA; no global-optimum or sequence-coverage claim.
- [x] F08 — declarative Boolean constraints accepted; retained invalid-state diagnostics, feasible/impossible pair denominators, 144 tests and independent QA; no execution or safety claim.
- [x] F09 — bounded monotonic Boolean sequences accepted; stable ordered IDs, constrained graph paths, 156 tests and independent QA; candidate-only, no execution.
- [ ] F10 — controlled runner milestone implemented and independently reviewed (real ASGI Bank, genuine SQLite CAS, F29–F32 integration). Real Management API execution criterion remains blocked by unverified live conditional writes and trusted restart identity; no live acceptance claimed.
- [x] F11 — conservative matched-history comparison library accepted, including bound controlled identity-cohort metadata/definition fingerprints; real schema-first/engine-first divergence verified. Actual runner remains environment-only; live SDK cohort execution is unverified.
- [x] F12 — actual directed-edge evidence coverage accepted; attempted/confirmed/checkpoint-passed/checkpoint-failed/uncertain/untested separated against canonical denominator. Intermediate confirmed edges retain unknown business outcomes; no causal safety claim.
- [x] F13 — reusable Boolean scenario declaration/validation library accepted; strict target/baseline/steps/identities/assertions/invariants, canonical planning reuse and matched Bank fixtures; 350 backend tests, 22 sandbox tests and independent QA; API/UI/execution/live integration absent.
- [x] F14 — bounded async HTTP assertion-engine library accepted; current trusted Bank targets, streamed limits, strict JSON/type-safe assertions and structured safe/uncertain outcomes; 422 backend tests, 22 sandbox tests and independent QA; no API/UI, live sockets, Flagsmith mutation or full runner.
- [x] F15 — bounded deterministic invariant library accepted; independent balance/ledger/reconciliation/posting/idempotency checks, strict F13/F14 evidence binding and matched real ASGI Bank histories; 587 backend/22 sandbox tests and independent QA. Synthetic cohort context supported; live SDK cohorts, public API/UI and full runner remain absent or unverified.
- [ ] F16 — partial — controlled Boolean/integer/string/null candidates, typed snapshots, genuine CAS and independent ASGI observation/restoration verified. SDK-result projection supports explicit cohort metadata, not actual SDK identity/segment/multivariate evaluation. SDK dependency absent; floats/overrides/allocation restoration remain unsupported. Not accepted.
- [x] F17 — deterministic structured failure fingerprints and bounded context-separated grouping accepted; stable assertion/error distinctions, no identical-root-cause claim.
- [x] F18 — controlled replay from private persisted declarations accepted; fresh experiment identity, verified reset/evidence binding and provenance. Unknown restart target rebinding and legacy records without declarations are rejected.
- [x] F19 — bounded dependency-preserving reduction accepted; independently reproduced failure predicate and observed reduction, unresolved outcomes explicit. No global-minimality claim.
- [x] F20 — deterministic redacted configuration/experiment diff accepted; Boolean and typed scalar identity/value distinctions, ordered steps, assertions, safe HTTP and invariant outcomes.
- [x] F21 — evidence-context-bound candidate planning and fresh complete-path validation accepted in controlled Bank scope. Unsupported interleaved workloads are refused, never reordered; no global safety inference.
- [x] F22 — deterministic BFS shortest candidate over observed passing edges accepted; observed complete versus synthesized candidate versus freshly validated paths distinguished, including unchanged/unreachable.
- [x] F23 — observed failure/uncertainty/conflict/checkpoint/latency indicators accepted; negative evidence retained, no calibrated probability or production-safety claim.
- [x] F24 — bounded passive JSON/Markdown release exports accepted; explicit environment, ordered steps, evidence, assumptions, limitations, prerequisites and recovery. Export never executes changes.
- [x] F25 — controlled monotonic propagation measurement accepted; acknowledged CAS separated from independent per-instance observed values, bounded polls, late/timeout/cancellation evidence and verified recovery. Real Flagsmith SDK propagation unverified.
- [x] F26 — exact typed multi-instance drift accepted in matching environment-default context; distinct target/scope/instance bindings, Boolean/integer/string comparisons and persistent per-instance evidence. Live SDK identity cohorts unverified.
- [x] F27 — observed disagreement timelines/windows accepted; known agreement, incomplete gaps, late samples, polling resolution and censored endpoints explicit. No exact physical event-time claim.
- [x] F28 — actual independently primed TTL caches versus uncached controlled ASGI targets accepted; Boolean/integer/string workloads, stale reads, convergence and recovery verified. No live Flagsmith cache benchmark claim.
- [x] F29 — scoped fail-closed authorization library accepted; protected-resource denial, exact target/scope binding, UTC grant checks, 178 tests and independent QA; mutation-path enforcement remains future work.
- [x] F30 — selected standard-default snapshots accepted; typed originals, canonical integrity checks, atomic append-only SQLite API, 198 tests and independent QA; overrides/live restoration/pre-write wiring unsupported.
- [x] F31 — adapter-driven restoration library accepted; authorization, durable reconciliation/retries, independent readback, 254 tests and QA; live Flagsmith restoration remains unverified.
- [x] F32 — scoped recovery journal accepted; atomic intent/progress records, lifecycle/conflict checks, reservations, restart discovery, 227 tests and QA; live external recovery remains unverified.
- [ ] F33
- [ ] F34
- [ ] F35
- [x] F36 — bounded immutable SQLite experiment/comparison history, chronology, invariant and recovery summaries, restart retrieval, keyset queries and safe APIs accepted; 681 backend/32 sandbox tests and independent QA. No private HTTP documents or credentials persisted by history; recovery snapshots remain private existing F30 data.
- [x] F37 — local CLI accepted; fixed bounded loopback APIs plus explicit owned Bank execution, JSON output, meaningful exit codes, history/comparison/coverage/replay/planning/passive exports. Module commands verified; installed shell entry point and authenticated live discovery not exercised.
- [x] F38 — bounded safe YAML accepted against existing F13 models; duplicate/tag/alias/depth/node/type defenses, matched examples and registered-target validation. Validity is not authorization; execution limited to exact server-owned fixtures.
- [x] F39 — local-first portable quality/release gates accepted; strict policy, machine-readable outcomes, actual passing/failing/unverified demonstrations, no deployment. Optional self-hosted CI example only; hosted CI unverified; input provenance trusted, not authenticated.
- [x] F40 — read-only MCP stdio server accepted; official 2025-11-25 lifecycle/tools, five bounded evidence tools, keyset pagination and genuine read-only SQLite. Protocol/tool/subprocess tests passed; external coding-assistant connection not exercised.
