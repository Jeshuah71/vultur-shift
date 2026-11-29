# Four-day roadmap

## Consolidated release QA — 2026-11-29

Release checkpoint:38/40 scoped accepted. Remaining F10/F16 live requirements are retained, including genuine atomic conditional writes/restoration and verified live SDK cohorts. No feature targets were removed.

See [RELEASE_READINESS.md](RELEASE_READINESS.md) for commands, evidence and limitations.

Final backend checkpoint2026-11-28:35/40 scoped accepted,848 backend/32 sandbox
passing, Ruff/diff and independent QA. Complete local API/CLI/MCP workflow is
reproducible via app.complete_demo. F10 needs genuine native/verified conditional
writes; F16 needs reviewed SDK dependency and real identity/segment/multivariate
integration. Passive identity persistence is groundwork, not auto-rebinding.
Frontend F33–F35 remains separately owned. All40 original criteria remain targets.
See BACKEND_RELEASE_READINESS.md; no live mutation is authorized by this checkpoint.

2026-11-28 latest checkpoint:35/40 scoped accepted after831 backend/32 sandbox
tests, Ruff/diff and independent QA. Controlled consistency F25–F28 and local
CLI/YAML/CI/MCP F37–F40 are implemented. All40 targets remain mandatory.
Remaining unaccepted:F10 (real Management/CAS prerequisites),F16 (full SDK,
identity/segments/multivariate) and F33–F35 (separate frontend session). Preserve
frontend ownership; next backend priority is trusted persistent identity/rebinding
and verified safe disposable integration prerequisites, not unauthorized writes.
Current API/protocol/learning handoff: DISTRIBUTED_CONSISTENCY.md and
DEVELOPER_ECOSYSTEM.md. Older milestone totals below are historical.

2026-11-28 latest checkpoint: controlled Experiment Execution milestone works
end-to-end with real ASGI Bank handlers and independent F29–F32/F14/F15 evidence.
F11 comparison library, F12 and F36 accepted after681 backend/32 sandbox tests,
Ruff/diff and independent QA:19/40. F10 real Management API acceptance remains
blocked; actual runner environment-only, SDK cohorts unverified. All40 targets
remain mandatory. Accelerated Implementation Mode replaces manual transcription
for reversible work; no automatic commits/pushes. Next: F17/F18/F20 evidence
workflows and trusted restart identity; assign experiment frontend separately.
This supersedes older next-file ordering below.

2026-11-28 current checkpoint: F15 accepted in bounded library/in-process scope
after independent QA,587 backend/22 sandbox tests,Ruff/diff; acceptance16/40.
F05–F09 planning API also passed independent QA (56 endpoint tests). Next is
architecture review then Guided controlled-adapter F10 reusing F13–F15/F29–F32.
No runner implementation starts at this checkpoint. Preserve concurrent frontend
work. Genuine atomic CAS, trusted capture, readback and recovery remain mandatory.
Live writes/restart identity remain unresolved; all40 targets remain in scope.
This supersedes older next-feature ordering below.

2026-11-27 F14 checkpoint: bounded single-operation HTTP/assertion library
accepted after422 backend/22 sandbox tests, Ruff and independent QA. Scoped
acceptance15/40. Next is guided F15 business invariant evaluation from internal
observations, then controlled-adapter F10. No real listener, live Flagsmith
write, scenario orchestration or safety architecture change is implied.
The older F13 ordering below is superseded by this checkpoint.

2026-11-27 current checkpoint: F13 scenario declaration/validation library and
matched Bank fixtures accepted after 350 backend/22 sandbox tests, Ruff and
independent QA. Scoped feature count is 14/40. Guided Implementation remains
active; human transcribes application code and handles commits/pushes.
Next is F14 bounded HTTP/assertion execution, then F15 independent business
evaluation and controlled-adapter F10. Live write integration remains blocked;
retain genuine atomic CAS, F29-F32 protections and future disposable isolation.
Historical priority checkpoints below are superseded by this current ordering.

2026-11-26 checkpoint: the human prioritized and authorized direct implementation
of the separate Bank Sandbox during the remote mobile session. The minimum
mock target and intentional history-dependent demonstration are implemented,
with 22 passing sandbox tests, unchanged 254 backend tests, Ruff and independent
QA. All catalog statuses remain 13/40. See `sandbox-app/README.md`; future runner
wiring and real Flagsmith write/conditional/readback/restart contracts remain
separate prerequisites. No live execution authorization is inferred.
Day 1: rename/context, propose architecture for approval, verify Management API contract, and define the dedicated lab, target and compatibility contracts before F01–F04 implementation. Creating or modifying a lab requires separate explicit approval.
Day 2: backend, demo, state/transition engine, assertions, snapshots and recovery (F05–F16, F29–F32). Gate: real ordered changes, observable failure and verified restoration.
Day 3: fault replay/minimization, candidate path/revalidation, UI and history (F17–F24, F33–F36). Gate: two same-final-state sequences with distinct verified outcomes.
Day 4: consistency, CLI/YAML/portable CI/MCP (F25–F28, F37–F40), QA, docs, reproducible Docker setup, video and submission. Aim to finish Saturday evening before previously reported Sunday deadline; verify current official deadline. All 40 remain targets; P0/P1/P2 determine order, not removal. Use bounded implementations and track honest incomplete features. Essential workflows run locally without paid infrastructure or GitHub Actions minutes. Do not spend time on unrelated harness features.

## Current implementation order — 2026-11-26

F01–F09 are accepted within their documented scopes. The human has prioritized F29–F32 safety and recovery next, before live experiment execution. F10 and all other remaining features stay implementation targets; planning candidate sequences does not authorize executing them.

F29's scoped authorization library is now accepted (10/40 features). Continue F30 snapshots and F32/F31 recovery/restoration before live execution; F10 remains unimplemented. Guard-to-mutation wiring must be verified when a mutation adapter is introduced.

F30's selected standard-default snapshot library is accepted (11/40). Next priorities are F32 recovery journaling and F31 restoration; live experiment execution remains gated on their validation and mandatory guard/snapshot/journal wiring at the mutation boundary.

F32's scoped journal library is accepted (12/40): durable intent/progress, conflict/manual escalation and restart discovery. Next is F31; resolve trusted target identity after restart and verify real restoration contracts before live recovery or experiment execution.

F31's injected-adapter restoration library is accepted (13/40). F29–F32 are library-level capabilities, not a live execution approval. Next candidate is F10 with controlled adapters; before live use, verify installed write/conditional-update contracts, trusted target identity after restart and full guard/snapshot/journal/restoration wiring.
