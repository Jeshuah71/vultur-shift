# Decision log

## Approved — 2026-11-25: identity and migration

Human approval confirms:

- Vultur Shift — Software Transition Testing Laboratory.
- Tagline: Don't just test the state. Test the journey.
- All 40 features remain hackathon implementation targets; P0/P1/P2 determine order, not removal.
- Maximize meaningful open-source, self-hosted Flagsmith integration: boolean flags, remote configuration, identities, traits, segments, multivariate flags and evaluation strategies wherever technically appropriate and verified.
- No Enterprise dependencies, paid infrastructure or GitHub Actions minute dependency. All essential development and validation workflows run locally.
- Primary #123E4A, secondary #24788A, white background, Sora typography. Wordmark exception: Vultur 700, Shift 400; ordinary headings 600.
- English interface/docs; active human participation and understanding of architecture, algorithms, implementation and testing.
- Preserve security restrictions and harness wiring, including the legacy hook sentinel for compatibility; update displayed branding.

Context: predecessor branding and mission conflicted with the expanded scope. The approved approach synchronizes context rather than replacing the harness. Product approval does not approve application architecture or remote mutations. Codex performed this migration with AI assistance; actual evidence is in STATUS.md.

## Proposed — requires human approval

FastAPI/React/SQLite/HTTPX stack, synthetic Bank Sandbox, modular monorepo, separate disposable test project/instance, sequential execution, graph approach and API routes. Algorithm notes describe candidate approaches, not implementation approval. Exact API/target schemas, tested versions and numerical resource budgets remain undefined. Never invent external contracts.

Record later decisions with date, context, alternatives and implications. Verify license and official hackathon delivery requirements before publishing. No license selected yet.
