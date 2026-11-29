# Vultur Shift

### Software Transition Testing Laboratory

**Don't just test the state. Test the journey.**

Built for the WeMakeDevs × Flagsmith Hackathon — Track 03.

**Verified controlled banking experiments, reproducible failure investigation, evidence-backed release planning and read-only Codex MCP integration.**

**1,133 reported passing automated tests** across backend, Bank Sandbox, frontend and official SDK contract suites. Live integration boundaries are documented below.

![Python](https://img.shields.io/badge/Python-Backend-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688)
![React](https://img.shields.io/badge/React-Frontend-61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-Frontend-3178C6)
![SQLite](https://img.shields.io/badge/SQLite-Persistence-003B57)
![Flagsmith](https://img.shields.io/badge/Flagsmith-Feature%20Management-6837FC)
![MCP](https://img.shields.io/badge/MCP-Developer%20Integration-123E4A)

## Guided showcase

Start with **Guided demo** on the Overview page. Follow recorded banking histories through comparison, failure investigation, release planning, consistency and recovery. See the [showcase and manual Codex MCP guide](docs/SHOWCASE_GUIDE.md). Navigation never starts experiments.

## Overview

Vultur Shift is a software transition testing laboratory designed for self-hosted Flagsmith.

It explores configuration state spaces, generates transition sequences, executes controlled experiments, detects history-dependent failures, investigates configuration inconsistencies, and discovers evidence-backed release paths.

Traditional feature flag testing often asks:

> Does the application work with this configuration?

Vultur Shift asks a different question:

> Does the application work regardless of how it reached this configuration?

Two applications can reach exactly the same final feature flag configuration while exhibiting different business outcomes.

Vultur Shift makes those differences observable, reproducible, and measurable.

## The Problem

Feature flags introduce flexibility into modern software systems, but they also create a combinatorial testing challenge.

With six Boolean feature flags, an application has:

- 64 possible configurations.
- 384 possible directed single-flag transitions.
- 720 possible monotonic activation orders from all-disabled to all-enabled.

Testing individual configurations does not necessarily reveal failures caused by the order of configuration changes.

These failures can remain hidden even when HTTP requests succeed and final configurations appear identical.

## Core Capabilities

| Module | Capabilities |
|---|---|
| Connection Studio | Flagsmith connectivity, environment discovery, target registration and compatibility inspection |
| State Space Explorer | State generation, directed graphs, pairwise coverage, constraints and transition sequences |
| Transition Intelligence | Order sensitivity detection and experimental transition coverage |
| Experiment Lab | Controlled execution, scenario declarations, HTTP assertions, business invariants and typed configuration experiments |
| Fault Intelligence | Failure fingerprinting, replay, bounded minimization and configuration differences |
| Safe Path Discovery | Evidence-backed paths, shortest-path discovery, risk indicators, complete-path validation and release exports |
| Distributed Consistency | Propagation latency, instance drift, consistency windows and cache experiments |
| Safety and Recovery | Environment authorization, configuration snapshots, automatic restoration and recovery journals |
| Visualization and Analytics | Interactive graphs, execution timelines and experimental coverage |
| Developer Ecosystem | CLI, YAML scenarios, local CI/CD release gates and a read-only MCP server |

The project maintains 40 original feature targets. Individual acceptance criteria and implementation boundaries are documented in the feature catalog.

## The Banking Experiment

Vultur Shift includes a controlled banking application containing an intentionally introduced history-dependent defect: `BANK-HISTORY-001`.

The laboratory executes two comparable scenarios from equivalent baselines using equivalent workloads.

Both scenarios enable the same six feature flags.

However, they activate the transaction engine and ledger schema in different orders.

### Scenario A: Schema First

```text
Enable ledger_schema_v2
         |
Enable transaction_engine_v2
         |
Enable remaining flags
         |
Execute banking transaction
         |
Business invariants pass
```

### Scenario B: Engine First

```text
Enable transaction_engine_v2
         |
Enable ledger_schema_v2
         |
Enable remaining flags
         |
Execute banking transaction
         |
Business invariants fail
```

### Observed Results

| Observation | Schema First | Engine First |
|---|---|---|
| Equivalent baseline | Yes | Yes |
| Equivalent workload | Yes | Yes |
| Final feature configuration | Identical | Identical |
| HTTP response | 200 OK | 200 OK |
| Final account balances | Identical | Identical |
| Ledger postings | 2 | 1 |
| Business invariants | Passed | Violated |
| Configuration restoration | Verified | Verified |

The engine-first sequence produces a ledger inconsistency despite successful HTTP operations.

The independent invariant engine detects violations of:

- Account-to-ledger agreement.
- Ledger conservation.
- Transaction posting completeness.

The defect demonstrates why testing only HTTP responses and final feature configurations is insufficient.

These are actual controlled application observations, not live Flagsmith mutation experiments or claims of general causation.

## Architecture

```mermaid
flowchart TD
    UI["React + TypeScript Frontend"]
    API["FastAPI Backend"]
    FS["Self-hosted Flagsmith"]
    PLAN["State and Transition Planning"]
    RUN["Controlled Experiment Runner"]
    BANK["Vultur Bank Sandbox"]
    INV["Independent Invariant Engine"]
    FAULT["Fault Intelligence"]
    PATH["Release Planning"]
    DIST["Distributed Consistency Lab"]
    SAFE["Safety and Recovery"]
    DB[("SQLite Evidence Storage")]
    CLI["CLI / YAML"]
    CI["Local Release Gates"]
    MCP["Read-only MCP Server"]

    UI --> API
    CLI --> API
    API -->|Read-only discovery| FS
    API --> PLAN
    API --> RUN
    API --> FAULT
    API --> PATH
    API --> DIST
    RUN -->|Controlled adapter| BANK
    RUN --> INV
    RUN --> SAFE
    INV --> DB
    SAFE --> DB
    RUN --> DB
    DIST --> DB
    FAULT --> DB
    PATH --> DB
    RUN --> RESULT["Structured Result JSON"]
    CI --> RESULT
    MCP -->|Read-only| DB
```

The architecture separates mathematical planning, controlled execution, evidence analysis, safety enforcement and developer integrations.

Authenticated Flagsmith discovery has prior live evidence. The release regression uses controlled/mocked contexts; it does not claim a new authenticated live verification. Controlled mutation uses dedicated local adapters rather than an unverified live Flagsmith write contract.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Graph visualization | React Flow |
| Backend | Python, FastAPI |
| Data validation | Pydantic |
| HTTP integration | HTTPX |
| Persistence | SQLite |
| Feature management | Self-hosted Flagsmith |
| Infrastructure | Docker |
| Backend testing | unittest |
| Frontend testing | Vitest |
| Code quality | Ruff, ESLint, TypeScript |
| Developer integration | CLI, YAML, MCP |

## Algorithms and Computer Science Concepts

Vultur Shift incorporates:

- Boolean state-space enumeration.
- Directed graph construction.
- Deterministic greedy set cover.
- Constraint-based state filtering.
- Transition permutation generation.
- Breadth-first search.
- Deterministic failure fingerprinting.
- Dependency-preserving bounded failure minimization.
- Atomic compare-and-swap in controlled adapters.
- Write-ahead recovery journaling.
- Independent business invariant evaluation.
- Distributed cache consistency.
- Monotonic-clock-based latency measurement.
- Fail-closed authorization and release policies.

See [Algorithms](docs/ALGORITHMS.md) for technical explanations.

## Quick Start

### Prerequisites

- Python 3.11+ (development verified on Python 3.13.9).
- Node.js 24 LTS (release checks passed on 24.22.3); npm.
- Git.
- Docker for self-hosted Flagsmith.
- Authorized Flagsmith Management API credentials for authenticated discovery.

The project was developed and tested on an Apple Silicon MacBook Air M1 with 8 GB of RAM.

The controlled demonstration does not require paid infrastructure or hosted CI/CD minutes.

### 1. Clone the repository

```bash
git clone https://github.com/Jeshuah71/vultur-shift.git
cd vultur-shift
```

Repository access is required until public publication.

### 2. Prepare the backend

Python 3.11 or newer is required. The verified development environment uses Python 3.13.9 on Apple Silicon.

From the repository root:

```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate

python -m pip install -c backend/requirements-verified.txt -e 'backend[dev]'
```

The verified requirements file records observed dependency versions. It is not a cross-platform, hash-locked dependency file.

Verify the installed command-line interface:

```bash
vultur --help
```

Editable installation, installed CLI and the complete demonstration were verified in a fresh isolated source snapshot on macOS ARM64/Python 3.13.9. A remote Git clone and publication were not performed.


### 3. Install frontend dependencies

```bash
cd frontend
npm ci
cd ..
```

### 4. Run the complete controlled demonstration

From the repository root:

```bash
PYTHONPATH=backend:sandbox-app \
backend/.venv/bin/python -B -m app.complete_demo
```

The demonstration exercises the controlled workflow using temporary databases without requiring a public server or live Flagsmith mutations.

It includes:

- Configuration planning.
- Matched banking experiments.
- Independent invariant evaluation.
- Transition coverage.
- Failure fingerprinting and replay.
- Bounded failure minimization.
- Release path validation.
- Cache consistency measurements.
- Developer ecosystem verification.

### 5. Start the controlled backend

From the repository root:

```bash
PYTHONPATH=backend:sandbox-app \
backend/.venv/bin/python -B -m app.experiment_server \
--directory /private/tmp/vultur-demo
```

Use a dedicated private directory for the laboratory and avoid reusing unrelated application data.

The controlled server runs locally on port `8002`.

Controlled execution must be explicitly enabled. Live Flagsmith writes remain disabled. Keep the enabled laboratory on loopback; do not expose it through a public proxy or tunnel. Host/Origin checks are not user authentication.

See [Experiment Execution](docs/EXPERIMENT_EXECUTION.md) for operational requirements.

### 6. Start the frontend

Open a separate terminal:

```bash
cd frontend
npm run dev
```

Open:

```text
http://localhost:5173
```

The frontend proxies backend requests to the local backend on port `8002`.

### 7. Verify backend connectivity

```bash
curl -s http://127.0.0.1:8002/health
```

Expected response:

```json
{"status":"ok"}
```

Inspect Flagsmith connectivity:

```bash
curl -s http://127.0.0.1:8002/api/connection
```

Inspect experiment capabilities:

```bash
curl -s http://127.0.0.1:8002/api/experiments/capabilities
```

## Flagsmith Integration

Vultur Shift supports authenticated discovery of:

- Projects.
- Environments.
- Feature states.
- Enabled and disabled configurations.
- Remote configuration value types.

Configure the server-side environment using the documented variables:

- `FLAGSMITH_BASE_URL`
- `FLAGSMITH_MANAGEMENT_KEY`

See `.env.example` and `backend/app/config.py`. The backend reads exported environment variables; it does not automatically load `.env` files.

Credentials must remain server-side and must never be committed to Git or exposed to the frontend.

Live Flagsmith writes are intentionally blocked until the required atomic conditional-write and recovery contracts are established.

## Experimental Coverage

The original matched banking experiments produced the following observed coverage:

| Metric | Observed Result |
|---|---:|
| Recorded experiments | 2 |
| Possible directed transitions | 384 |
| Confirmed directed transitions | 8 |
| Experimental transition coverage | 2.083% |
| Untested directed transitions | 376 |
| Passing checkpoint edges | 1 |
| Failing checkpoint edges | 1 |

Passing and failing checkpoint evidence can belong to the same directed edge when it occurs in different histories.

Mathematical pairwise coverage and experimental transition coverage are separate concepts.

Coverage does not establish universal production safety.

## Distributed Consistency

Vultur Shift measures configuration propagation across independently observed local application instances.

One recorded integer configuration experiment produced:

| Instance | Cache TTL | First Expected Observation | Stale Reads |
|---|---:|---:|---:|
| Uncached | 0 ms | 2.531 ms | 0 |
| Cached | 80 ms | 82.606 ms | 6 |

Both instances eventually observed the expected value, and configuration restoration was verified.

These are individual local controlled measurements, not live Flagsmith SDK benchmarks or generalized performance guarantees.

See [Distributed Consistency](docs/DISTRIBUTED_CONSISTENCY.md).

## Developer Ecosystem

### Command Line Interface

Run from the repository root:

```bash
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli --help

PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli capabilities

PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli history --limit 10
```

### YAML Scenarios

Declarative scenario examples are available in:

```text
examples/scenarios/
```

The bounded YAML parser rejects unsafe tags, aliases, duplicate keys and excessive structure.

Structural validation does not authorize execution.

### CI/CD Release Gates

The local quality gate can be executed using:

```bash
sh scripts/local_quality_gate.sh
```

The release gate distinguishes passing, failing, incomplete and unverified evidence.

Observed controlled demonstration outcomes include:

| Scenario | Gate Outcome | Exit Code |
|---|---|---:|
| Schema-first | Passed | 0 |
| Engine-first | Failed | 1 |
| Live-required policy with controlled evidence | Unverified | 4 |

Portable CI examples are provided in `examples/ci/`.

No hosted CI minutes are required for the local workflow.

### Model Context Protocol

Vultur Shift provides a read-only MCP server exposing five tools:

| Tool | Purpose |
|---|---|
| `list_experiments` | Discover recorded experiments |
| `get_experiment_results` | Inspect experiment evidence |
| `get_failed_transitions` | Retrieve recorded failing transitions |
| `get_validated_paths` | Inspect validated release paths |
| `get_failure_details` | Retrieve structured failure evidence |

The server accesses experiment storage in read-only mode and does not expose mutation, replay or configuration-changing tools.

Codex interoperability is **verified by user-observed testing with `codex --no-daemon`**. All five read-only tools were discovered and invoked: list_experiments, get_experiment_results, get_failed_transitions, get_failure_details and get_validated_paths. The client retrieved16 recorded experiments, the original failed banking experiment and three violated business checks, successful HTTP responses despite business failure, verified restoration and application reset, and one validated path (`complete_rerun_passed`) ordered **2 → 1 → 3 → 4 → 5 → 6**. Invalid tool arguments returned JSON-RPC **-32602**. This client verification used no direct SQLite queries or source inspection. Other external MCP clients remain unverified. Personal configuration is private and is not committed. All tools remain read-only; no execution, replay or recovery mutations are exposed.

See [Developer Ecosystem](docs/DEVELOPER_ECOSYSTEM.md).

## Safety by Design

Vultur Shift distinguishes between:

1. Mathematically possible configurations.
2. Candidate transition sequences.
3. Observed experimental histories.
4. Freshly validated complete paths.

The laboratory uses explicit authorization, bounded execution, configuration snapshots, durable recovery journals and independent restoration verification.

Important limitations:

- Confirmed configuration changes do not automatically establish business correctness.
- Passing transitions do not guarantee that an assembled path will pass.
- Configuration restoration does not repair corrupted application data.
- Local observations do not establish universal production safety.
- Uncertain mutation outcomes require explicit recovery.
- Registration metadata does not independently grant execution authority.

See [Safety](docs/SAFETY.md).

## Project Structure

```text
vultur-shift/
├── backend/
│   ├── app/
│   │   ├── pyproject.toml
│   └── requirements-verified.txt
├── frontend/
│   ├── src/
│   ├── public/
│   └── package.json
├── sandbox-app/
├── docs/
├── examples/
├── scripts/
├── .agents/
├── .claude/
├── .codex/
├── .env.example
├── AGENTS.md
├── CLAUDE.md
└── README.md
```

## Testing and Validation

Consolidated release verification (2026-11-29):

| Test Suite | Passing Tests |
|---|---:|
| Backend | 855 |
| Bank Sandbox | 32 |
| Frontend | 237 |
| Separate installed Flagsmith SDK contracts | 9 |
| **Total** | **1,133** |

Additional verification includes:

- Backend linting.
- Frontend TypeScript checks.
- ESLint.
- Frontend production builds.
- Independent agent-based QA.
- Desktop browser release verification; earlier frontend checkpoints also recorded tablet and mobile checks.
- Controlled end-to-end application demonstrations.

The reported total combines 855 backend, 32 Bank Sandbox and 9 SDK tests from release QA with the latest 237-test frontend regression. Frontend type checking, lint, build and Git whitespace checks also passed after the showcase changes. SDK contracts were verified in separate environments; the main backend does not silently acquire that dependency.

## Future Development and Current Limitations

The controlled banking workflow, failure replay and bounded minimization,
evidence-backed release planning, distributed consistency observations and
read-only Codex MCP integration are verified within their documented scopes.
These results do not establish production safety or live Flagsmith mutation readiness.

Remaining integration requirements include:

- Live Flagsmith sequence execution with genuine atomic conditional updates,
  trusted target identity, explicit isolated-environment authorization and verified
  restoration/recovery. GET followed by PATCH is not atomic compare-and-swap.
- Full live SDK configuration, identity/trait, segment and multivariate evaluation,
  including independent observation and reproducible cohort evidence. Controlled
  fixtures and offline SDK contracts do not substitute for live verification.
- Verification of other external MCP clients; only Codex with `--no-daemon` has
  observed external-client interoperability evidence.

A potential future open-source contribution to Flagsmith is an investigation and
proposal for atomic conditional feature flag updates. Any contribution would
require upstream discussion, a precise concurrency contract, conflict tests and
review of restoration implications. No supported live atomic-write contract or
upstream contribution is claimed today.

All **40 original feature targets** remain in scope, including incomplete live
requirements. The accurate scoped acceptance record is maintained in
[Feature Status](docs/FEATURE_STATUS.md) and [Project Status](docs/STATUS.md).
No requirements were removed or weakened to change acceptance figures.

Live mutations remain disabled. Use explicitly owned, isolated controlled targets;
keep the enabled laboratory on loopback. Registration, successful discovery and
release-plan exports do not grant mutation or deployment authorization.

## Documentation

| Document | Description |
|---|---|
| [Project Context](docs/PROJECT_CONTEXT.md) | Project vision and development context |
| [Product Requirements](docs/PRODUCT_REQUIREMENTS.md) | Functional and product requirements |
| [Feature Catalog](docs/FEATURES.md) | All 40 original feature targets |
| [Architecture](docs/ARCHITECTURE.md) | System architecture |
| [Algorithms](docs/ALGORITHMS.md) | Algorithm design and constraints |
| [API Specification](docs/API_SPECIFICATION.md) | Backend API contracts |
| [Experiment Execution](docs/EXPERIMENT_EXECUTION.md) | Controlled scenario execution |
| [Fault Intelligence](docs/FAULT_INTELLIGENCE.md) | Failure analysis and release planning |
| [Distributed Consistency](docs/DISTRIBUTED_CONSISTENCY.md) | Cache and propagation experiments |
| [Developer Ecosystem](docs/DEVELOPER_ECOSYSTEM.md) | CLI, YAML, CI and MCP |
| [Safety](docs/SAFETY.md) | Authorization and recovery safeguards |
| [Testing](docs/TESTING.md) | Test strategy and validation evidence |
| [Design System](docs/DESIGN_SYSTEM.md) | Interface design guidelines |
| [Backend Readiness](docs/BACKEND_RELEASE_READINESS.md) | Integration boundaries and release prerequisites |
| [Release QA](docs/RELEASE_READINESS.md) | Consolidated tests, browser evidence, security review and reproduction |
| [Frontend Guide](frontend/README.md) | Frontend architecture and browser verification |
| [Decisions](docs/DECISIONS.md) | Architectural decisions |
| [Roadmap](docs/ROADMAP.md) | Development roadmap |

## AI-Assisted Engineering

Vultur Shift was developed through a human-guided, AI-assisted engineering workflow.

The repository contains project instructions, reusable agent skills, QA configurations and architectural decision records.

The development approach emphasizes:

- Human oversight.
- Explicit implementation requirements.
- Independent testing and review.
- Reproducible evidence.
- Documented architectural decisions.
- Honest reporting of incomplete integrations.

## License

This project is licensed under the MIT License.
See [LICENSE](LICENSE) for details.

## Project Philosophy

Software behavior is not always determined exclusively by its current configuration.

Sometimes, the order of changes is part of the state.

**Don't just test the state. Test the journey.**