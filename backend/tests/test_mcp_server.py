"""Protocol framing/lifecycle plus actual read-only SQLite evidence tools."""

import asyncio
import io
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "sandbox-app"))

from test_experiment_evidence import example_record

from app.evidence_reader import EvidenceReader
from app.experiment_history import ExperimentHistoryStore
from app.experiment_lab import ControlledExperimentLab
from app.mcp_server import MAX_MESSAGE_BYTES, McpServer, serve
from app.release_service import ReleasePlanningService
from app.snapshot_store import SnapshotStore


class McpTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.path = self.directory / "history.sqlite3"
        snapshots = SnapshotStore(self.path)
        self.history = ExperimentHistoryStore(snapshots)
        # Empty artifact schema exists before MCP starts, never created by MCP.
        from app.experiment_manifests import IntelligenceStore

        IntelligenceStore(snapshots)
        self.record = example_record(unsafe=True)
        self.history.save(self.record)
        self.reader = EvidenceReader(self.path)
        self.server = McpServer(self.reader)

    def send(self, method, params=None, identifier=1):
        return self.server.handle(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": identifier,
                    "method": method,
                    "params": params or {},
                }
            ).encode()
        )

    def ready(self):
        result = self.send(
            "initialize",
            {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "test", "version": "1"},
            },
        )
        self.assertEqual(result["result"]["protocolVersion"], "2025-11-25")
        self.assertIsNone(
            self.server.handle(
                b'{"jsonrpc":"2.0","method":"notifications/initialized"}'
            )
        )

    def test_initialization_lifecycle_capabilities_and_ping(self):
        self.assertIn("error", self.send("tools/list"))
        self.assertEqual(self.send("ping")["result"], {})
        self.ready()
        self.assertIn("error", self.send("initialize", {}))
        self.assertEqual(self.server.state, "ready")

    def test_discovery_has_exact_readonly_tools_and_closed_schemas(self):
        self.ready()
        tools = self.send("tools/list")["result"]["tools"]
        self.assertEqual(
            {t["name"] for t in tools},
            {
                "list_experiments",
                "get_experiment_results",
                "get_failed_transitions",
                "get_validated_paths",
                "get_failure_details",
            },
        )
        for tool in tools:
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            self.assertFalse(tool["inputSchema"]["additionalProperties"])
        self.assertIn("error", self.send("tools/list", {"cursor": "fabricated"}))

    def test_all_tools_use_actual_records(self):
        self.ready()
        for name in (
            "list_experiments",
            "get_experiment_results",
            "get_failed_transitions",
            "get_validated_paths",
            "get_failure_details",
        ):
            args = (
                {}
                if name in {"list_experiments", "get_validated_paths"}
                else {"experiment_id": str(self.record.experiment_id)}
            )
            reply = self.send("tools/call", {"name": name, "arguments": args})["result"]
            self.assertFalse(reply["isError"], reply)
            self.assertEqual(
                json.loads(reply["content"][0]["text"]), reply["structuredContent"]
            )
        failure = self.reader.get_failure_details(self.record.experiment_id)
        self.assertEqual(failure["failure"]["category"], "failure")
        self.assertIn("source_experiment_id", failure)

    def test_tool_arguments_bounded_and_no_mutation_or_filesystem(self):
        self.ready()
        for name, args in (
            ("list_experiments", {"limit": 51}),
            ("list_experiments", {"limit": True}),
            (
                "get_experiment_results",
                {"experiment_id": str(uuid4()), "path": "/etc/passwd"},
            ),
            ("replay", {"experiment_id": str(uuid4())}),
            ("list_experiments", {"url": "http://evil"}),
        ):
            reply = self.send("tools/call", {"name": name, "arguments": args})
            self.assertEqual(reply["error"]["code"], -32602)

    def test_execution_errors_are_tool_errors_not_raw_exception(self):
        self.ready()
        result = self.send(
            "tools/call",
            {
                "name": "get_experiment_results",
                "arguments": {"experiment_id": str(uuid4())},
            },
        )["result"]
        self.assertTrue(result["isError"])
        self.assertEqual(result["content"][0]["text"], "evidence_unavailable")

    def test_jsonrpc_parse_invalid_requests_and_notifications(self):
        for data, code in (
            (b"broken", -32700),
            (b"[]", -32600),
            (b'{"jsonrpc":"2.0","id":true,"method":"ping"}', -32600),
            (b'{"jsonrpc":"2.0","id":1,"id":2,"method":"ping"}', -32700),
            (b'{"jsonrpc":"2.0","id":1,"method":"ping","params":[]}', -32602),
        ):
            self.assertEqual(self.server.handle(data)["error"]["code"], code)
        self.assertIsNone(self.server.handle(b'{"jsonrpc":"2.0","method":"unknown"}'))
        self.ready()
        self.assertEqual(self.send("mutate")["error"]["code"], -32601)

    def test_pagination_is_stable_with_no_duplicates(self):
        for _ in range(3):
            self.history.save(example_record())
        ids = []
        after = None
        while True:
            result = self.reader.list_experiments(limit=1, after=after)
            ids.extend(r["experiment_id"] for r in result["records"])
            if result["next_after"] is None:
                break
            after = UUID(result["next_after"])
        self.assertEqual(len(ids), 4)
        self.assertEqual(ids, sorted(set(ids)))

    def test_database_is_readonly_and_unchanged(self):
        before = self.path.read_bytes()
        with closing(self.reader.database._connect()) as db:
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("CREATE TABLE forbidden(x)")
        self.reader.list_experiments()
        self.assertEqual(before, self.path.read_bytes())

    def test_missing_database_is_not_created(self):
        missing = self.directory / "missing.sqlite3"
        with self.assertRaises(OSError):
            EvidenceReader(missing)
        self.assertFalse(missing.exists())

    def test_corruption_not_exposed(self):
        self.ready()
        with patch.object(
            self.reader, "list_experiments", side_effect=ValueError("secret")
        ):
            result = self.send("tools/call", {"name": "list_experiments"})["result"]
        self.assertTrue(result["isError"])
        self.assertNotIn("secret", json.dumps(result))

    def test_stdio_framing_and_oversize_shutdown(self):
        source = io.BytesIO(b'{"jsonrpc":"2.0","id":1,"method":"ping"}\n')
        output = io.BytesIO()
        self.assertEqual(serve(self.reader, source, output), 0)
        self.assertEqual(len(output.getvalue().splitlines()), 1)
        self.assertEqual(json.loads(output.getvalue())["result"], {})
        self.assertEqual(
            serve(
                self.reader, io.BytesIO(b"x" * (MAX_MESSAGE_BYTES + 2)), io.BytesIO()
            ),
            2,
        )

    def test_actual_mcp_subprocess_handshake_discovery_and_read(self):
        messages = [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "local-test", "version": "1"},
                },
            },
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "get_experiment_results",
                    "arguments": {"experiment_id": str(self.record.experiment_id)},
                },
            },
        ]
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "app.mcp_server",
                "--database",
                str(self.path),
            ],
            input="".join(json.dumps(m) + "\n" for m in messages).encode(),
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        replies = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(len(replies), 3)
        self.assertFalse(replies[-1]["result"]["isError"])
        self.assertEqual(len(replies[1]["result"]["tools"]), 5)

    def test_validated_paths_have_real_fresh_evidence(self):
        async def work():
            lab = ControlledExperimentLab(self.directory / "lab")
            source = await lab.run("bank-schema-first")
            service = ReleasePlanningService(lab)
            candidate = service.plan(
                [source.experiment_id], source.initial_state_id, source.final_state_id
            )
            plan = await service.validate(candidate.plan_id)
            return lab, plan

        lab, plan = asyncio.run(work())
        reader = EvidenceReader(lab.directory / "experiments.sqlite3")
        result = reader.get_validated_paths(limit=50)
        self.assertEqual([p["plan_id"] for p in result["paths"]], [str(plan.plan_id)])
        self.assertIsNotNone(result["paths"][0]["validation_experiment_id"])
        original = reader._record

        def missing_child(identifier):
            if identifier == plan.validation_experiment_id:
                raise ValueError("missing validation evidence")
            return original(identifier)

        with patch.object(reader, "_record", side_effect=missing_child):
            with self.assertRaises(ValueError):
                reader.get_validated_paths(limit=50)

    def test_sparse_validated_pages_advance_cursor(self):
        from app.experiment_manifests import IntelligenceStore
        from app.release_planning import plan_candidate

        store = IntelligenceStore(SnapshotStore(self.path))
        for number in (1, 2, 3):
            plan = plan_candidate(
                (example_record(),),
                self.record.initial_state_id,
                self.record.final_state_id,
            )
            plan = plan.model_copy(update={"plan_id": UUID(int=number)})
            store.save_artifact(plan.plan_id, "release_plan", plan)
        page = self.reader.get_validated_paths(limit=1)
        self.assertEqual(page["paths"], [])
        self.assertEqual(page["next_after"], str(UUID(int=1)))
        page = self.reader.get_validated_paths(limit=1, after=UUID(page["next_after"]))
        self.assertEqual(page["next_after"], str(UUID(int=2)))

    def test_result_size_budget_returns_bounded_tool_error(self):
        self.ready()
        with patch.object(
            self.reader,
            "list_experiments",
            return_value={"content": "x" * (2 * 1024 * 1024 + 1)},
        ):
            response = self.send("tools/call", {"name": "list_experiments"})
        self.assertTrue(response["result"]["isError"])
        self.assertLess(len(json.dumps(response)), 1024)
