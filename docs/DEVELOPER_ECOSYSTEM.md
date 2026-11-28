# CLI, YAML, local CI and read-only MCP

F37–F40 accepted in bounded local/library/protocol scope (2026-11-28).
Full regressions: 831 backend, 32 sandbox passed; independent QA: 80 focused tests.
All40 features remain targets. Hosted CI and an external coding-assistant MCP
connection were not executed. Live Flagsmith mutations remain blocked.

## Environment

Existing Python>=3.11/backend environment is reused. Human approved adding
`PyYAML>=6.0.2,<7`; installed and verified version6.0.4. No MCP SDK dependency:
the server implements the bounded stdio transport directly against the official
fixed-version protocol. No other dependencies were installed.

Run from repository root using module commands below; no editable project
installation is needed. `pyproject.toml` also declares `vultur` and `vultur-mcp`
entry points for future normal package installation; these shell commands were
not installed or claimed verified as installed executables.

## CLI

```sh
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli --help
# Explicit loopback controlled API opt-in, one worker (operator launches):
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.experiment_server --directory /private/tmp/vultur-api
# In another terminal:
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli capabilities
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli run --scenario bank-schema-first
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli history --limit 10
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli fingerprint EXPERIMENT_UUID
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli replay EXPERIMENT_UUID
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli compare LEFT_UUID RIGHT_UUID
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli coverage EXPERIMENT_UUID
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli release-plan --ids EXPERIMENT_UUID --initial INITIAL_STATE_ID --target FINAL_STATE_ID
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli validate-plan PLAN_UUID
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli plan-risk PLAN_UUID
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli export PLAN_UUID --format markdown
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli consistency
```

Other commands: connection, projects, environments --project ID,
features/compatibility --project ID --environment ID, result UUID, plan-result
UUID, and states/graph/pairwise/constraints/sequences --input FILE.json.
Discovery calls existing backend read-only endpoints; it does not load or accept
credentials in the CLI. No authenticated discovery requests were made during
this milestone. Backend read configuration remains operator-owned.

CLI accepts only exact localhost/127.0.0.1 port8002 origins, fixed endpoint
selection, no proxy inheritance/redirect following, finite HTTP timeouts and a
2MiB streamed response cap. Local JSON inputs are bounded and reject duplicate
keys/nonfinite values; errors exclude raw backend bodies and exceptions. API
safety remains authoritative. A timeout is uncertain and is never retried.

Results use JSON; explicit YAML template and passive exports use their selected
text format. Conventional help/argument-usage output uses argparse. Exit codes:
0 successful operation or passing gate;1 failed experiment/gate;2 invalid local
input/usage;3 uncertain/incomplete/nonconverged result;4 rejected/unavailable or
unverified-required integration. Inspection can successfully return failed
records with code0. A reproduced failure returns replay code0, not release
approval: use the release gate to evaluate business success.

## YAML scenarios

```sh
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli yaml-check examples/scenarios/bank-schema-first.yaml
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli yaml-template bank-schema-first > /private/tmp/my-bank.yaml
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli yaml-check /private/tmp/my-bank.yaml --registered
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli run --file /private/tmp/my-bank.yaml
```

Both example files validate structurally; their fixed example target UUID is
not a trusted registration. Fetch yaml-template from the current lab to obtain
its actual binding. Declaration excerpt (complete examples are in
`examples/scenarios/`):

```yaml
schema_version: scenario-v1
scenario_id: bank-schema-first
target:
  target_id: 11111111-1111-4111-8111-111111111111
  registration:
    name: Controlled Bank
    base_url: http://127.0.0.1:8003
    reset: {path: /reset, method: POST}
    observation: {path: /observe, method: GET}
# baseline, program and invariants are required in the complete declaration.
```

`scenario_yaml.py` parses through PyYAML SafeLoader after event-budget checks,
then reuses strict ScenarioDefinition. This composes parsing with domain
validation rather than building a second scenario model. No Python constructors,
custom/explicit tags, anchors, aliases, merge keys, duplicate keys or non-string
mapping keys are accepted. Raw input64KiB,4096 nodes,depth24, one UTF-8 document.
Nonfinite values and ambiguous octal/hex integer forms are rejected. Lowercase
true/false preserve Booleans; integer operands stay integers; null stays null.
YAML1.1 yes/no are strings. F13 preserves Boolean transitions and supported typed
HTTP/assertion/trait values; YAML does not invent typed remote transitions absent
from F13. Unknown executable-expression/shell fields are rejected.

Schema validity is separate from registered-target/reference/continuity
validation, authorization and experimental safety. POST /api/scenarios/validate
accepts the same F13 JSON model (64KiB streamed/5s), checks current registry and
references and returns valid:true, authorized:false, experimentally_safe:false.
GET /api/scenarios/templates/{fixed_scenario_id} returns a server-owned fixture.
POST /api/scenarios/run executes only an EXACT match of one current server-owned
fixture; changed declarations are refused. No arbitrary YAML file can authorize
network destinations or configuration writes. YAML input is parsed locally by
CLI; HTTP accepts bounded JSON, not filesystem paths. These routes are local
Host/Origin guarded, and template/run require the opt-in controlled lab.

## Local-first release gates and CI

```sh
sh scripts/local_quality_gate.sh
# NEW private owned directory; executes real in-process Bank handlers:
sh scripts/controlled_release_gate.sh /private/tmp/vultur-ci-safe schema-first > /private/tmp/result.json
PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli gate /private/tmp/result.json --policy examples/ci/gate-policy.json
```

`run-local` is an explicit operator command requiring a private directory;
there is no live adapter selection. `controlled_release_gate.sh` outputs one
ExperimentRecord and preserves the runner/gate exit code. The pure release gate
requires verified reset/baseline/final configuration, completed workload/program,
confirmed transitions, successful HTTP, evaluated passing invariant checks and
verified restoration. Unknown/unevaluable/missing evidence never passes.
Validated policy thresholds can strengthen minimum evidence; violations cannot
be waived. require_live_verification:true refuses current controlled evidence.
No gate automatically deploys or mutates a Flagsmith environment.

Actual local demonstration: schema-first run0/gate0 (passed); engine-first
run1/gate1 (failed); successful controlled result with live-required policy
returned4/unverified. Corrupt/invalid declarations return2. Gates inspect trusted
runner output; JSON schema validation is NOT cryptographic provenance and cannot
detect an attacker fabricating otherwise-consistent evidence. Protect CI
artifacts/runner access and use immutable history where appropriate.

`examples/ci/pipeline.sh` is a portable sequential local pipeline. The optional
`github-actions.example.yml` uses an operator-managed self-hosted runner and is
not installed under .github/workflows. It is documentation, not verified hosted
CI execution. Existing local dependencies must already be provisioned; no paid
Actions minutes or hosted services are required. Synthetic experiments themselves
have no deployment authority.

## Read-only MCP server

```sh
PYTHONPATH=backend backend/.venv/bin/python -B -m app.mcp_server --database /PRIVATE/LAB/experiments.sqlite3
```

The assistant normally launches this command as a subprocess. Adapt
`examples/mcp-client.json` with actual absolute paths. It contains no keys:

```json
{
  "mcpServers": {
    "vultur-shift": {
      "command": "/ABSOLUTE/vultur-shift/backend/.venv/bin/python",
      "args": ["-B", "-m", "app.mcp_server", "--database", "/PRIVATE/LAB/experiments.sqlite3"],
      "env": {"PYTHONPATH": "/ABSOLUTE/vultur-shift/backend"}
    }
  }
}
```

Official protocol contracts used:
[stdio transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports),
[initialization lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle),
[tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).
The fixed supported version is2025-11-25; clients negotiate during initialize.
Messages are UTF-8 newline-delimited JSON-RPC2.0; stdout contains protocol only,
startup errors go to stderr. Initialization plus initialized notification precede
tools; ping, tools/list and tools/call are implemented. Unknown methods/tools and
invalid arguments receive stable protocol errors; unavailable evidence is a
bounded MCP tool error. No task/sampling/resources capability is advertised.

| Tool | Arguments | Evidence |
|---|---|---|
| list_experiments | limit1–50, optional after UUID | Safe history and next_after cursor |
| get_experiment_results | experiment_id UUID | Full safe recorded result and provenance |
| get_failed_transitions | experiment_id UUID | Failed outcomes separated from uncertain transitions |
| get_validated_paths | limit1–50, optional after UUID | Validated complete paths with checked child evidence |
| get_failure_details | experiment_id UUID | Stable signature and redacted invariant results |

Only five fixed read-only tools exist. Tool arguments cannot select database
paths, URLs, credentials, SQL, replay, recovery or mutation. `evidence_reader.py`
opens an existing private regular file through SQLite mode=ro/query_only and
never creates schema or a lab. Canonical checksums, model validation and record
identity are reused. Path retrieval verifies referenced records, full successful
child/provenance and private manifest consistency; missing evidence fails closed.
No restart target rebinding is needed for read-only retrieval, and retrieval
never grants execution authority. Sparse path pages advance over scanned
artifacts even when they contain no validated matches.

Input messages16KiB, closed schemas, page max50, result budget2MiB. If a result
exceeds the budget, the tool returns evidence_unavailable; request a smaller page.
Tool output stays fixed/redacted. Protocol framing can add overhead because structuredContent
and text carry the same bounded result. Oversized input lines terminate the
session without unrestricted draining/buffering. All five tools have tool-level
tests; actual subprocess initialization/discovery/read and read-only SQLite
behavior were verified. An external coding assistant was not connected.

## QA and remaining work

80 new backend tests: consistency20, CLI15, YAML13, gates10, MCP15, APIs7.
Independent QA found no remaining blocker after timing/control/baseline fixes;
uniform unexpected values and duplicate policies were also corrected. The full
backend has831 passing tests and sandbox32. Frontend was not modified/retested
by this milestone. Nonblocking opportunities include further restoration-conflict
and cancellation-stage coverage and less wall-clock dependence in real-cache
tests. F10 live Management API, trusted restart rebinding and full F16
SDK/identity/segment/multivariate integration remain incomplete.
