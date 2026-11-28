"""Read-only MCP stdio server, JSON-RPC 2.0 / MCP 2025-11-25.

Protocol references are recorded in docs/DEVELOPER_ECOSYSTEM.md. Stdout contains
only newline-delimited protocol messages; startup paths never enter tool schemas.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.evidence_reader import EvidenceReader
from app.scenario_configuration import ScenarioModel

MAX_MESSAGE_BYTES = 16384
MAX_RESULT_BYTES = 2 * 1024 * 1024
PROTOCOL_VERSION = "2025-11-25"


class PageArguments(ScenarioModel):
    limit: int = Field(default=20, ge=1, le=50)
    after: UUID | None = None


class ExperimentArguments(ScenarioModel):
    experiment_id: UUID


TOOLS = {
    "list_experiments": (
        PageArguments,
        "List safe experiment results with keyset pagination.",
    ),
    "get_experiment_results": (
        ExperimentArguments,
        "Retrieve one experiment and provenance.",
    ),
    "get_failed_transitions": (
        ExperimentArguments,
        "Get failed and uncertain observed transitions.",
    ),
    "get_validated_paths": (
        PageArguments,
        "List evidence-checked validated complete paths.",
    ),
    "get_failure_details": (
        ExperimentArguments,
        "Get stable failure signature and invariant findings.",
    ),
}


def _error(identifier, code, message):
    return {
        "jsonrpc": "2.0",
        "id": identifier,
        "error": {"code": code, "message": message},
    }


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


class McpServer:
    def __init__(self, reader):
        self.reader = reader
        self.state: Literal["new", "initializing", "ready"] = "new"

    def handle(self, data: bytes):
        try:
            if not 1 <= len(data) <= MAX_MESSAGE_BYTES:
                raise ValueError()
            message = json.loads(
                data,
                object_pairs_hook=_unique_object,
                parse_constant=lambda _: (_ for _ in ()).throw(ValueError()),
            )
        except (ValueError, UnicodeError, RecursionError):
            return _error(None, -32700, "Parse error")
        if (
            type(message) is not dict
            or message.get("jsonrpc") != "2.0"
            or type(message.get("method")) is not str
            or set(message) - {"jsonrpc", "id", "method", "params"}
            or (
                "id" in message
                and (
                    type(message["id"]) not in (int, str)
                    or len(str(message["id"])) > 128
                )
            )
        ):
            return _error(None, -32600, "Invalid Request")
        notification = "id" not in message
        identifier = message.get("id")
        method, params = message["method"], message.get("params", {})
        if type(params) is not dict:
            return (
                None if notification else _error(identifier, -32602, "Invalid params")
            )
        if notification:
            if method == "notifications/initialized" and self.state == "initializing":
                self.state = "ready"
            return None
        if method == "ping":
            return {"jsonrpc": "2.0", "id": identifier, "result": {}}
        if method == "initialize":
            if (
                self.state != "new"
                or type(params.get("protocolVersion")) is not str
                or type(params.get("capabilities")) is not dict
                or type(params.get("clientInfo")) is not dict
                or type(params["clientInfo"].get("name")) is not str
                or type(params["clientInfo"].get("version")) is not str
            ):
                return _error(identifier, -32602, "Invalid initialization")
            # Unsupported clients receive the server's version and may disconnect.
            self.state = "initializing"
            return {
                "jsonrpc": "2.0",
                "id": identifier,
                "result": {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "vultur-shift", "version": "0.1.0"},
                    "instructions": "Read-only evidence; uncertainty is not safety.",
                },
            }
        if self.state != "ready":
            return _error(identifier, -32600, "Initialization required")
        if method == "tools/list":
            if set(params) - {"cursor", "_meta"} or params.get("cursor") is not None:
                return _error(identifier, -32602, "Invalid cursor")
            tools = [
                {
                    "name": name,
                    "description": description,
                    "inputSchema": model.model_json_schema(),
                    "annotations": {
                        "readOnlyHint": True,
                        "destructiveHint": False,
                        "idempotentHint": True,
                        "openWorldHint": False,
                    },
                }
                for name, (model, description) in TOOLS.items()
            ]
            return {"jsonrpc": "2.0", "id": identifier, "result": {"tools": tools}}
        if method != "tools/call":
            return _error(identifier, -32601, "Method not found")
        name = params.get("name")
        if (
            type(name) is not str
            or name not in TOOLS
            or (set(params) - {"name", "arguments", "_meta"})
        ):
            return _error(identifier, -32602, "Unknown tool or invalid params")
        try:
            arguments = TOOLS[name][0].model_validate_json(
                json.dumps(params.get("arguments", {}))
            )
        except ValueError:
            return _error(identifier, -32602, "Invalid tool arguments")
        try:
            if name in {"list_experiments", "get_validated_paths"}:
                result = getattr(self.reader, name)(
                    limit=arguments.limit, after=arguments.after
                )
            else:
                result = getattr(self.reader, name)(arguments.experiment_id)
            text = json.dumps(result, sort_keys=True, allow_nan=False)
            if len(text.encode()) > MAX_RESULT_BYTES:
                raise ValueError("Result budget")
            payload = {
                "content": [{"type": "text", "text": text}],
                "structuredContent": result,
                "isError": False,
            }
        except Exception:
            payload = {
                "content": [{"type": "text", "text": "evidence_unavailable"}],
                "isError": True,
            }
        return {"jsonrpc": "2.0", "id": identifier, "result": payload}


def serve(reader, stdin=None, stdout=None):
    source, destination = stdin or sys.stdin.buffer, stdout or sys.stdout.buffer
    server = McpServer(reader)
    while True:
        line = source.readline(MAX_MESSAGE_BYTES + 1)
        if not line:
            return 0
        if len(line) > MAX_MESSAGE_BYTES:
            # Terminate instead of buffering/discarding an attacker-sized line.
            response = _error(None, -32700, "Message too large")
            destination.write(json.dumps(response).encode() + b"\n")
            destination.flush()
            return 2
        response = server.handle(line)
        if response is not None:
            destination.write(json.dumps(response, allow_nan=False).encode() + b"\n")
            destination.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    args = parser.parse_args()
    try:
        return serve(EvidenceReader(args.database))
    except Exception:
        print("MCP evidence database unavailable", file=sys.stderr)
        return 4


if __name__ == "__main__":
    raise SystemExit(main())
