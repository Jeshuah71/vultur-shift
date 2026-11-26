# Vultur Shift

Software Transition Testing Laboratory.

*Don't just test the state. Test the journey.*

Open-source project under development. See [project context](docs/PROJECT_CONTEXT.md), [features](docs/FEATURES.md), and [status](docs/STATUS.md). F01 Instance Connector and F02 Environment Explorer are accepted for the local learning instance. F03 Target Registration is accepted as process-local metadata storage without target execution or Flagsmith authorization. F04 Compatibility Check is accepted for scoped read-only reporting, with version unknown and writes/target execution explicitly untested. F05 State Generator is accepted as a pure, bounded boolean configuration generator. F06 State Graph is accepted as a pure, bounded Boolean graph builder with possible-only transitions. F07 Pairwise Generator is accepted with independent feasible-pair verification and no optimality claim. F08 Constraint Engine is accepted as a pure declarative evaluator retaining invalid-state diagnostics and feasible coverage denominators. F09 Transition Generator is accepted for bounded monotonic candidate sequences. F10–F40 remain implementation targets; F29–F32 safety/recovery are prioritized before live execution.

Backend entry point: backend/app/main.py; configuration: backend/app/config.py. With dependencies available in the backend virtual environment, run from backend/ with `python -m uvicorn app.main:app --host 127.0.0.1 --port 8002`. GET /health reports liveness. Connection and read-only project/environment/feature discovery use validated server-side configuration. Public discovery excludes credentials, environment keys and raw configuration values. Local test commands and evidence are in docs/TESTING.md and docs/STATUS.md.
