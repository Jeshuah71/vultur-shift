# Vultur Shift — Software Transition Testing Laboratory

## Consolidated release QA — 2026-11-29

Current release checkpoint: **38/40 scoped accepted**, with F10/F16 live integration incomplete. Actual release suites:855 backend/32 sandbox/236 frontend/9 separate SDK contracts. Fresh source-snapshot installation, Node24 verification, controlled demo and read-only browser evidence inspection passed. Historical checkpoints below are retained.

See [RELEASE_READINESS.md](RELEASE_READINESS.md) for commands, evidence and limitations.
**Don't just test the state. Test the journey.**
Current workflow: Accelerated Implementation Mode (human authorization,
2026-11-28) permits direct application/test edits and related refactoring.
Human still owns commits/pushes; frontend integration is separate work.
Final backend checkpoint:848 backend/32 sandbox tests, Ruff/diff and independent
QA; scoped acceptance35/40 unchanged. F10 blocked and F16 partial.
See BACKEND_RELEASE_READINESS.md for full demo, exact blockers and prerequisites.
See DISTRIBUTED_CONSISTENCY.md and DEVELOPER_ECOSYSTEM.md for current contracts.
F10 controlled functionality works, but real Management API criterion and
trusted restart identity remain blocked. No live mutations authorized. See
EXPERIMENT_EXECUTION.md for actual APIs, demonstration and limits. Earlier
Guided workflow checkpoints below are historical; all40 features remain targets.

Open-source developer tool for Toggle Wars Track 03, centered on self-hosted Flagsmith. Detect configuration-dependent and history-dependent application failures through actual ordered changes and HTTP assertions. Target users: developers, QA, SRE and release engineers. Not a replacement for Flagsmith or a production release controller.

Human goal: learn algorithms, backend, frontend, distributed systems, testing and agent engineering hands-on. Require active developer participation, explain decisions, use small TODO exercises for core algorithms when requested and obtain approval before significant changes. Claude Code focuses on architecture/frontend; Codex on backend/algorithms/testing; QA agents review independently. Roles are flexible; avoid simultaneous edits.

Historical F15 checkpoint (superseded): scoped acceptance 16/40 after F15 independent
QA; 587 backend/22 sandbox tests, Ruff and diff checks pass. F05–F09 planning
endpoints are independently reviewed. F15 uses controlled internal evidence and
real in-process Bank handlers with mock flags; no live SDK cohorts or runner.
Next backend work is proposed controlled-adapter F10 with F29–F32 reuse and
genuine atomic CAS. Live writes and trusted restart target identity remain
unresolved. Human manually transcribes application source and handles commits/
pushes. Preserve concurrent frontend work; do not edit frontend from this task.

Constraints: Apple Silicon M1, 8 GB RAM, local Docker Compose, no paid infrastructure or Enterprise dependencies, no reliance on GitHub Actions minutes, English product/docs. All 40 features remain hackathon implementation targets; P0, P1 and P2 determine order, not removal. Use bounded implementations and record incomplete acceptance honestly. All essential development and validation workflows must run locally. Preserve existing harness. Hackathon schedule previously reported Nov 29 07:30 MST deadline; independently verify organizer requirements before submission. No claim of scientific novelty or production safety.
