# Guided showcase and Codex MCP connection

## Manual private configuration

Run from the repository root after inspecting the command:

```sh
codex mcp add vultur-shift --env "PYTHONPATH=$PWD/backend" -- "$PWD/backend/.venv/bin/python" -B -m app.mcp_server --database /PRIVATE/OWNED/LAB/experiments.sqlite3
```

Replace the database placeholder with the existing controlled history database;
do not create or overwrite it. The Python executable selects the installed backend,
PYTHONPATH locates app, -B avoids bytecode, and --database selects evidence only.
Codex launches the process and speaks JSON-RPC over stdin/stdout. No HTTP port,
Flagsmith keys or login are needed. Keep resolved personal paths in private Codex
configuration, never in a committed project config. The JSON example in
examples/mcp-client.json uses another client's configuration shape; Codex uses
[mcp_servers.vultur-shift] in private config.toml, normally managed by the CLI.

Open a fresh Codex session and inspect /mcp. Then ask the assistant to discover
and invoke list_experiments (limit20), select a returned failed experiment UUID,
and invoke get_experiment_results, get_failed_transitions and get_failure_details
with that UUID. Invoke get_validated_paths (limit20). Page with next_after if
necessary. Empty results are valid evidence of absence, not successful paths.
Do not paste credentials or full private configuration into chat.

Official configuration reference: https://developers.openai.com/codex/mcp/

## Verification boundary

Showcase verification successfully initialized the actual server, discovered all
five tools and invoked each against existing read-only evidence. Sixteen records
were returned. A selected minimization result linked to an original failure and
reported account_ledger_agreement, ledger_conservation and transaction_postings
violations with recovery verified. Its fingerprint category was failure;
same signatures do not establish identical root causes.

The earlier automated check used a local protocol test client. Subsequently,
Codex interoperability is **verified by user-observed testing with `codex --no-daemon`**. All five read-only tools were discovered and invoked: list_experiments, get_experiment_results, get_failed_transitions, get_failure_details and get_validated_paths. The client retrieved16 recorded experiments, the original failed banking experiment and three violated business checks, successful HTTP responses despite business failure, verified restoration and application reset, and one validated path (`complete_rerun_passed`) ordered **2 → 1 → 3 → 4 → 5 → 6**. Invalid tool arguments returned JSON-RPC **-32602**. This client verification used no direct SQLite queries or source inspection. Other external MCP clients remain unverified. Personal configuration is private and is not committed. All tools remain read-only; no execution, replay or recovery mutations are exposed.
No mutation tools were added. EvidenceReader uses mode=ro and query_only=ON;
list arguments remain bounded to1–50 and selected records use validated UUIDs.

## Product walkthrough

Overview's Guided demo links to existing configuration planning, matched-history
comparison, failure investigation, release planning, consistency, recovery and
developer tools. Select records from the UI; no UUID is hardcoded and navigation
never executes an experiment. Missing records must remain explicitly missing.

To generate separate temporary controlled evidence explicitly:

```sh
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.complete_demo
```

This produces isolated evidence and does not populate the browser backend's
existing laboratory automatically. Preserve existing browser demonstration data.
No existing application screenshot assets were available for README reuse;
no screenshots or image references were fabricated. Capture only application
content without browser chrome, credentials or personal paths before publication.

## Interactive learning sequence

Work through one question at a time; wait for the learner's attempt before giving
an answer or moving on. Source anchors for the session:

| Concept | Actual implementation |
|---|---|
| Boolean states | backend/app/state_generator.py: BooleanStateSpace.__iter__ |
| Directed graph | backend/app/state_graph.py: build_state_graph |
| Breadth-first search | backend/app/release_planning.py: plan_candidate |
| Pairwise coverage | backend/app/pairwise_generator.py: generate_pairwise_suite |
| Independent banking invariants | backend/app/bank_invariant_evaluator.py: evaluate_bank_consistency |
| Failure fingerprint | backend/app/failure_fingerprints.py: fingerprint_experiment |
| Bounded minimization | backend/app/fault_intelligence.py: FaultIntelligenceService.minimize |
| Atomic CAS | sandbox-app/bank_sandbox/store.py: BankStore.compare_and_set_flag |
| Recovery journal | backend/app/recovery_store.py: RecoveryJournalStore.append |
| MCP communication | backend/app/mcp_server.py: McpServer.handle |

Each lesson should show a tiny input, trace the actual implementation and discuss
its resource/safety boundary. In particular, controlled SQLite CAS is not evidence
that Flagsmith provides CAS. MCP read-only annotations are hints; database access
restrictions enforce the boundary. Acceptance remains38/40; F10/F16 live criteria
are incomplete.

## Showcase validation

Full frontend regression:237 tests across40 files passed (exit0). Focused route
suite:10 passed. TypeScript, ESLint, production build and git diff --check passed
(exit0); existing non-failing compiler directive warning remains. No backend
source changed; backend855, sandbox32 and SDK9 are the preceding release results,
not newly rerun here. No screenshots are newly claimed. Subsequent Codex verification is user-observed, as recorded above.
