"""Complete controlled backend workflow through real ASGI APIs, CLI and MCP.

No live Flagsmith calls, listening sockets, credentials or global configuration.
The optional directory is explicit private operator storage, never HTTP input.
"""

import argparse
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from fastapi.testclient import TestClient

from app.cli import main as cli_main
from app.experiment_lab import ControlledExperimentLab
from app.main import app
from app.state_generator import ConfigurationState


def demonstrate(directory: Path):
    lab = ControlledExperimentLab(directory)
    old_registry = app.state.target_registry
    old_lab = getattr(app.state, "experiment_lab", None)
    app.state.target_registry, app.state.experiment_lab = lab.registry, lab
    try:
        with TestClient(app, base_url="http://127.0.0.1:8002") as client:

            def post(path, data):
                response = client.post(path, json=data)
                if response.status_code != 200:
                    raise RuntimeError("controlled_demo_api_failed")
                return response.json()

            flags = [1, 2, 3]
            states = post("/api/planning/states", {"flag_ids": flags})
            graph = post("/api/planning/graph", {"flag_ids": flags})
            initial = ConfigurationState(tuple((i, False) for i in flags)).state_id
            final = ConfigurationState(tuple((i, True) for i in flags)).state_id
            sequences = post(
                "/api/planning/sequences",
                {
                    "flag_ids": flags,
                    "initial_state_id": initial,
                    "target_state_id": final,
                },
            )
            safe = post("/api/experiments", {"scenario_id": "bank-schema-first"})
            failing = post("/api/experiments", {"scenario_id": "bank-engine-first"})
            ids = [safe["experiment_id"], failing["experiment_id"]]
            comparison = post(
                "/api/experiments/compare",
                {
                    "left_id": ids[0],
                    "right_id": ids[1],
                },
            )
            coverage = post("/api/experiments/coverage", {"experiment_ids": ids})
            signature = client.get(f"/api/experiments/{ids[1]}/fingerprint").json()
            replay = post(f"/api/experiments/{ids[1]}/replay", {})
            minimization = post(
                f"/api/experiments/{ids[1]}/minimize",
                {
                    "max_attempts": 12,
                    "max_seconds": 30,
                },
            )
            differences = post(
                "/api/experiments/diff",
                {
                    "left_id": ids[0],
                    "right_id": ids[1],
                },
            )
            plan = post(
                "/api/experiments/release-plans",
                {
                    "experiment_ids": ids,
                    "initial_state_id": safe["initial_state_id"],
                    "target_state_id": safe["final_state_id"],
                },
            )
            validated = post(
                f"/api/experiments/release-plans/{plan['plan_id']}/validate", {}
            )
            export = client.get(
                f"/api/experiments/release-plans/{validated['plan_id']}/export"
            )
            if export.status_code != 200:
                raise RuntimeError("controlled_export_failed")
            consistency = post("/api/consistency/experiments", {})
            nullable = post(
                "/api/experiments/remote-config",
                {
                    "feature": "nullable_policy",
                    "candidates": [
                        {"kind": "null", "value": None},
                        {"kind": "string", "value": "relaxed"},
                    ],
                },
            )

            def bridge(request):
                # Sync CLI transport injection routes into actual ASGI handlers.
                # No listener/network is needed; request destinations stay fixed.
                response = client.request(
                    request.method,
                    request.url.raw_path.decode(),
                    content=request.content,
                    headers={"content-type": "application/json"},
                )
                return httpx.Response(
                    response.status_code,
                    content=response.content,
                    headers=response.headers,
                )

            cli_output = io.StringIO()
            cli_code = cli_main(
                ["history", "--limit", "2"],
                transport=httpx.MockTransport(bridge),
                stdout=cli_output,
            )
            gates = []
            for record in (safe, failing):
                path = directory / (record["scenario_id"] + ".json")
                path.write_text(json.dumps(record))
                output = io.StringIO()
                code = cli_main(["gate", str(path)], stdout=output)
                gates.append(
                    {"exit_code": code, "result": json.loads(output.getvalue())}
                )
            policy = directory / "require-live.json"
            policy.write_text('{"require_live_verification":true}')
            output = io.StringIO()
            code = cli_main(
                [
                    "gate",
                    str(directory / "bank-schema-first.json"),
                    "--policy",
                    str(policy),
                ],
                stdout=output,
            )
            gates.append({"exit_code": code, "result": json.loads(output.getvalue())})

        messages = [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "vultur-demo-client", "version": "1"},
                },
            },
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        ]
        names = (
            "list_experiments",
            "get_experiment_results",
            "get_failed_transitions",
            "get_validated_paths",
            "get_failure_details",
        )
        for number, name in enumerate(names, 3):
            arguments = (
                {"limit": 2}
                if name in {"list_experiments", "get_validated_paths"}
                else {"experiment_id": ids[1]}
            )
            messages.append(
                {
                    "jsonrpc": "2.0",
                    "id": number,
                    "method": "tools/call",
                    "params": {"name": name, "arguments": arguments},
                }
            )
        process = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "app.mcp_server",
                "--database",
                str(directory / "experiments.sqlite3"),
            ],
            input="".join(json.dumps(m) + "\n" for m in messages).encode(),
            capture_output=True,
            timeout=15,
            env={
                "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
                "PATH": os.defpath,
            },
        )
        replies = [json.loads(line) for line in process.stdout.splitlines()]
        tool_results = replies[2:]
        checks = {
            "mcp": process.returncode == 0
            and len(tool_results) == 5
            and all(not r.get("result", {}).get("isError", True) for r in tool_results),
            "schema_first": safe["execution"] == "completed",
            "engine_first_failure": failing["execution"] == "failed",
            "comparison": comparison["status"] == "observed_divergence",
            "replay": replay["status"] == "reproduced",
            "minimization": minimization["status"] == "reproduced",
            "release_validation": validated["status"] == "validated",
            "consistency": consistency["outcome"] == "converged"
            and consistency["recovery"] == "verified",
            "nullable": all(
                c["outcome"] == "matched" and c["recovery"] == "verified"
                for c in nullable["cases"]
            ),
            "cli": cli_code == 0,
            "release_gates": [g["exit_code"] for g in gates] == [0, 1, 4],
        }
        return {
            "workflow_checks": checks,
            "workflow_passed": all(checks.values()),
            "mode": "controlled",
            "live_integration": "unverified",
            "planning": {
                "state_count": states["state_count"],
                "edge_count": graph["edge_count"],
                "sequence_count": sequences["sequence_count"],
            },
            "experiments": [safe, failing],
            "comparison": comparison,
            "coverage": coverage,
            "fingerprint": signature,
            "replay": replay,
            "minimization": minimization,
            "diff": differences,
            "release_plan": validated,
            "export_bytes": len(export.content),
            "consistency": consistency,
            "nullable_config": nullable,
            "cli_history_exit": cli_code,
            "cli_history_count": len(json.loads(cli_output.getvalue())["records"]),
            "mcp": {
                "transport": "stdio",
                "external_assistant_verified": False,
                "tools": [
                    tool["name"]
                    for tool in (
                        replies[1].get("result", {}).get("tools", [])
                        if len(replies) > 1
                        else []
                    )
                ],
                "successful_tool_calls": sum(
                    isinstance(reply.get("result"), dict)
                    and reply["result"].get("isError") is False
                    for reply in tool_results
                ),
            },
            "gates": gates,
        }
    finally:
        app.state.target_registry = old_registry
        if old_lab is None:
            del app.state.experiment_lab
        else:
            app.state.experiment_lab = old_lab


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path)
    args = parser.parse_args()
    if args.directory is None:
        with TemporaryDirectory(prefix="vultur-complete-demo-") as directory:
            result = demonstrate(Path(directory))
    else:
        result = demonstrate(args.directory)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["workflow_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
