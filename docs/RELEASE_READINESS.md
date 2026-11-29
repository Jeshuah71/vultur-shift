# Final integration and release readiness — 2026-11-29

## Recommendation and acceptance

**GO for a public source release and local controlled hackathon demonstration.**
**NO-GO for live Flagsmith mutation claims or public exposure of an enabled laboratory.**
Publishing, committing and pushing still require the human developer's action.
Organizer submission eligibility and required submission artifacts require a final human check.

Scoped acceptance is **38/40**. F33 graph visualization, F34 execution timeline
and F35 coverage analytics were accepted against their original criteria using
actual controlled evidence, frontend tests, browser inspection and independent QA.
All40 original targets remain. F10 and F16 remain incomplete:

- F10: controlled execution/restoration verified; installed Flagsmith2.295.2
  investigation has not established the atomic conditional-write contract required
  by F31. GET/PATCH/GET and local locks do not provide CAS. Live execution,
  restoration and automatic restart rebinding are not authorized or verified.
- F16: controlled Boolean/integer/string/null evaluation and offline official SDK
  contracts verified. Selected live environment, identity/trait, segment and
  multivariate evaluation/restoration remain unverified. Offline fixtures do not
  satisfy those live criteria.

## Final showcase addendum

The subsequent showcase added one frontend navigation regression, bringing the
frontend suite to237 passing tests and the combined verified-suite count to1,133
(855 backend +32 sandbox +237 frontend +9 SDK). Backend/sandbox/SDK counts remain
the preceding release runs; they were not rerun for documentation/UI-only changes.
The release table below retains its original checkpoint. Codex client verification
above is user-observed evidence, separate from automated protocol checks.
No application screenshot assets were available, so no image references were added.
README and showcase-guide local links were checked and resolve.

## Actual release checks

| Check | Result | Exit status |
|---|---|---|
| Backend unittest regression | 855 passed | 0 |
| Bank Sandbox regression | 32 passed | 0 |
| Frontend Vitest | 236 passed,40 files | 0 |
| Separate official SDK contracts | 9 passed | 0 |
| Total tests | **1,132 passed** | All suites0 |
| Local quality gate (backend/sandbox/Ruff/diff) | Passed | 0 |
| Frontend TypeScript, ESLint, production build | Passed | 0 |
| Fresh Python installation and pip check | Passed after packaging fix | 0 |
| Fresh locked npm installation | Passed | 0 |
| Fresh Node24 verification: tests/typecheck/lint/build | Passed | 0 |
| npm audit, production and full dependency tree | Zero reported vulnerabilities | 0 |
| Complete controlled demo, existing and fresh environments | workflow_passed=true | 0 |

Existing non-failing Starlette/Pydantic warnings and the React compiler runtime
bundler directive warning remain. Passing tests do not establish production safety.
Independent final QA found no remaining critical release blocker in reviewed scope;
it did not independently rerun the heavy suites. Counts above are actual root-agent runs.

## Integration fixes

- Explicit setuptools app-package discovery fixes fresh editable installation:
  automatic discovery previously rejected app plus sdk_contract_tests. The initial
  clean installation failed; the corrected installation succeeded.
- Frontend compatibility types now include the additive integration boundaries and
  response_too_large/unsupported_encoding reasons. The integration object remains
  optional for older backend responses; two new regression tests cover both forms.
  Existing eight capability entries and API paths remain compatible.
- Added pinned optional SDK verification requirements, separate from backend runtime.
- Replaced a personal absolute path in frontend documentation with a placeholder.
- Consolidated factual README, acceptance and reproduction documentation. No unrelated
  formatting rewrite was needed; final Git whitespace checks pass.

## Controlled workflow evidence

Fresh isolated Bank databases exercised planning (8states/24directed edges/6orders),
matched schema-first and engine-first histories, comparison, coverage, failure
fingerprinting, replay, bounded minimization and complete-path validation/export.
Equivalent baselines/workloads and final Boolean configurations produced different
ledger outcomes: schema-first passed; engine-first failed ledger conservation,
account-to-ledger reconciliation and required posting completeness. HTTP success
remained separate from business integrity. Recorded restoration was verified.
Replay reproduced the fingerprint with a new identity. Minimization reproduced a
bounded reduced candidate; no global minimality is claimed. Release path status
was validated by a fresh complete rerun, not merely stitched edge successes.

Coverage across the original matched pair:384 possible transitions,8 attempted
and confirmed (2.083%),1 passed checkpoint,1 failed checkpoint,1 conflicting edge,
0 uncertain and376 untested. These are history-context observations, not global safety.

An actual TTL-cache run converged: first expected observations at0.897ms uncached
and81.447ms cached (80ms TTL),6 stale cached reads, verified configuration recovery.
These are individual monotonic local measurements with polling limitations, not
live Flagsmith SDK propagation or calibrated performance claims.

Local release gates returned0(passed),1(failed),4(unverified/live integration).
No gate authorized deployment. All five required MCP tools succeeded over actual
stdio: list_experiments, get_experiment_results, get_failed_transitions,
get_validated_paths and get_failure_details.

Codex interoperability is **verified by user-observed testing with `codex --no-daemon`**. All five read-only tools were discovered and invoked: list_experiments, get_experiment_results, get_failed_transitions, get_failure_details and get_validated_paths. The client retrieved16 recorded experiments, the original failed banking experiment and three violated business checks, successful HTTP responses despite business failure, verified restoration and application reset, and one validated path (`complete_rerun_passed`) ordered **2 → 1 → 3 → 4 → 5 → 6**. Invalid tool arguments returned JSON-RPC **-32602**. This client verification used no direct SQLite queries or source inspection. Other external MCP clients remain unverified. Personal configuration is private and is not committed. All tools remain read-only; no execution, replay or recovery mutations are exposed.

examples/mcp-client.json is a placeholder generic configuration; Codex uses private TOML configuration.

## Browser evidence

Brave read-only inspection confirmed distinct Transition Intelligence, Experiment
Lab and Safety and Recovery routes. Existing16-record demonstration evidence at
/private/tmp/vultur-browser-approved-demo was preserved; no new experiment ran there.
The failed original3ae094da-6bcd-4346-83ff-880dc7e8f0c8 showed invariant failure and
verified recovery. The passing original97bcaa16-a1b8-41c5-8248-e2880d601aa5 was used
with it for the read-only coverage calculation above.

Graph inspection showed6 directed transitions/7states, selected final-edge details,
unknown prefix checkpoints and the failed final checkpoint. Timeline showed28
actual ordered events with timestamps, restoration and run completion. Help disclosure,
keyboard selection and focus movement were observed; tests/source cover accessible
help, focus-visible and hover behavior. Ordinary product titles omit feature IDs;
documentation/internal mappings retain them. Desktop was checked this release;
no new mobile browser verification is claimed.

## Fresh installation and publication security

A temporary source snapshot included intended uncommitted release files and excluded
ignored credentials, databases, logs and environments. This was not a remote Git
clone. Fresh Python3.13.9 ARM64 editable install, installed CLI/MCP help, health
contract, pip check and full demo passed. Fresh npm ci and Node24.22.3 ARM64 checks
passed. The official Node archive checksum was verified; system Node was unchanged.
Other operating systems and Python3.11 were not freshly tested.

The publication scan inspected current candidate files and26commits/631historical
blobs. No high-confidence credentials/private keys or database/log/environment
artifacts were identified. Two broad-pattern matches were reviewed as a settings
name mapping and synthetic redaction fixture. A historical personal absolute path
remains in Git history; it is not a credential and history was not rewritten.
Pattern scans cannot guarantee detection of every secret format. No discovered
secret values were printed. LICENSE and user documentation were preserved.
No dependencies/global settings were changed outside approved temporary environments.

Keep the enabled controlled laboratory on loopback. Host/Origin guards do not
provide user authentication; do not place it behind a public proxy or tunnel.
Management/environment credentials remain server-side. No live mutations, direct
PostgreSQL bypasses, hosted Actions, paid infrastructure, commits or pushes occurred.

## Reproduction commands

Use Node24 LTS and an ARM64 Python3.13 installation. From the repository root:

```sh
python3.13 -m venv backend/.venv
backend/.venv/bin/python -m pip install -c backend/requirements-verified.txt -e 'backend[dev]'
(cd frontend && npm ci)
sh scripts/local_quality_gate.sh
(cd frontend && npm run typecheck && npm run lint && npm test && npm run build)
python3.13 -m venv backend/sdk_contract_tests/.venv
backend/sdk_contract_tests/.venv/bin/python -m pip install -r backend/sdk_contract_tests/requirements.txt
PYTHONPATH=backend backend/sdk_contract_tests/.venv/bin/python -B -m unittest discover -s backend/sdk_contract_tests -q
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.complete_demo
```

The demo creates an isolated temporary laboratory and prints structured evidence.
Do not substitute the existing browser evidence directory. For interactive UI startup,
follow README.md and frontend/README.md with a new explicitly owned lab directory;
do not start another server on an occupied port. MCP client paths must point to that
owned laboratory's real history database; the server remains read-only.

## Final human release checklist

- Review README, LICENSE, third-party/AI attribution and organizer submission rules.
- Review the exact candidate paths in RELEASE_STAGE_FILES.txt and inspect the staged
  diff for secrets and unintended files before committing. The manifest is advisory;
  nothing has been staged automatically.
- Keep private evidence and .env files excluded. Repeat quality checks if code changes.
- Commit/push and change visibility manually only when ready.
- Record demo video/screenshots and describe38/40 scoped acceptance with F10/F16 limits.

Suggested manual staging after review:

```sh
git add --pathspec-from-file=docs/RELEASE_STAGE_FILES.txt
git diff --cached --check
git diff --cached --stat
```

This milestone demonstrates explicit package boundaries, backwards-compatible additive
contracts and evidence-based release gates: successful connectivity is not mutation
authorization, and one passing history is not proof that every path is safe.
