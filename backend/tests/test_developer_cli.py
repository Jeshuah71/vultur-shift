"""CLI results, finite transport, safe destination selection and exit codes."""

import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "sandbox-app"))

import httpx
from test_experiment_evidence import example_record

from app.cli import LocalApi, main


class CliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def invoke(self, args, handler=None):
        output = io.StringIO()
        code = main(
            args,
            transport=httpx.MockTransport(handler) if handler else None,
            stdout=output,
        )
        return code, output.getvalue()

    def test_help_and_documented_commands(self):
        from app.cli import parser

        help_text = parser().format_help()
        for name in (
            "run-local",
            "gate",
            "coverage",
            "replay",
            "consistency",
            "yaml-check",
            "release-plan",
            "connection",
        ):
            self.assertIn(name, help_text)

    def test_planning_and_discovery_use_fixed_api_paths(self):
        plan = self.directory / "input.json"
        plan.write_text('{"flag_ids":[1,2,3]}')
        paths = []

        def handle(request):
            paths.append((request.method, request.url.path))
            return httpx.Response(200, json={"ok": True})

        for args in (
            ["states", "--input", str(plan)],
            ["projects"],
            ["environments", "--project", "1"],
            ["features", "--project", "1", "--environment", "1"],
            ["compatibility", "--project", "1", "--environment", "1"],
        ):
            code, output = self.invoke(args, handle)
            self.assertEqual(code, 0)
            self.assertTrue(json.loads(output)["ok"])
        self.assertEqual(paths[0], ("POST", "/api/planning/states"))
        self.assertEqual(paths[1], ("GET", "/api/projects"))

    def test_run_uses_actual_evidence_exit_code(self):
        for unsafe, expected in ((False, 0), (True, 1)):
            record = example_record(unsafe=unsafe)
            code, output = self.invoke(
                ["run", "--scenario", "bank-schema-first"],
                lambda _: httpx.Response(200, json=record.model_dump(mode="json")),
            )
            self.assertEqual(code, expected)
            self.assertEqual(
                json.loads(output)["experiment_id"], str(record.experiment_id)
            )

    def test_unapproved_origin_rejected_before_request(self):
        for url in (
            "http://example.com",
            "http://localhost:8002@evil",
            "http://127.0.0.1:8002/path",
            "http://127.0.0.1:8002?x",
        ):
            code, output = self.invoke(["--server", url, "projects"])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(output)["error"], "unapproved_backend_origin")

    def test_redirect_transport_error_timeout_and_response_bounds(self):
        for handler, expected in (
            (lambda _: httpx.Response(302, headers={"location": "http://evil"}), 4),
            (lambda _: httpx.Response(200, content=b"x" * (2 * 1024 * 1024 + 1)), 4),
            (lambda _: httpx.Response(200, content=b"{invalid"), 4),
        ):
            code, _ = self.invoke(["projects"], handler)
            self.assertEqual(code, expected)

        def timeout(request):
            raise httpx.ReadTimeout("secret", request=request)

        code, output = self.invoke(["replay", str(uuid4())], timeout)
        self.assertEqual(code, 3)
        self.assertIn("outcome_unknown", output)
        self.assertNotIn("secret", output)

    def test_failed_api_is_redacted(self):
        code, output = self.invoke(
            ["projects"],
            lambda _: httpx.Response(500, json={"password": "must-not-print"}),
        )
        self.assertEqual(code, 4)
        self.assertNotIn("must-not-print", output)

    def test_local_gate_pass_failure_live_and_malformed(self):
        path = self.directory / "result.json"
        policy = self.directory / "policy.json"
        for unsafe, expected in ((False, 0), (True, 1)):
            path.write_text(example_record(unsafe=unsafe).model_dump_json())
            code, _ = self.invoke(["gate", str(path)])
            self.assertEqual(code, expected)
        path.write_text(example_record().model_dump_json())
        policy.write_text('{"require_live_verification":true}')
        code, output = self.invoke(["gate", str(path), "--policy", str(policy)])
        self.assertEqual(code, 4)
        self.assertEqual(json.loads(output)["decision"], "unverified")
        policy.write_text('{"allow_failures":true}')
        self.assertEqual(
            self.invoke(["gate", str(path), "--policy", str(policy)])[0], 2
        )
        path.write_text("not-json")
        self.assertEqual(self.invoke(["gate", str(path)])[0], 2)

    def test_history_limits_and_structured_json(self):
        self.assertEqual(self.invoke(["history", "--limit", "51"])[0], 2)
        code, output = self.invoke(
            ["history", "--limit", "1"],
            lambda _: httpx.Response(200, json={"records": [], "next_after": None}),
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["records"], [])

    def test_export_is_passive_and_preserves_text(self):
        identifier = str(uuid4())
        seen = []

        def handler(request):
            seen.append(request.method)
            return httpx.Response(200, text="# Passive plan")

        code, output = self.invoke(
            ["export", identifier, "--format", "markdown"], handler
        )
        self.assertEqual(code, 0)
        self.assertEqual(output.strip(), "# Passive plan")
        self.assertEqual(seen, ["GET"])

    def test_yaml_check_is_not_authorization(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "examples/scenarios/bank-schema-first.yaml"
        )
        code, output = self.invoke(["yaml-check", str(path)])
        self.assertEqual(code, 0)
        self.assertFalse(json.loads(output)["authorized"])
        self.assertFalse(json.loads(output)["registered_target_verified"])

    def test_comparison_coverage_and_release_requests(self):
        identifiers = [str(uuid4()), str(uuid4())]
        calls = []

        def handler(request):
            calls.append(request.url.path)
            return httpx.Response(200, json={"status": "candidate"})

        for args in (
            ["compare", *identifiers],
            ["coverage", *identifiers],
            ["release-plan", "--ids", *identifiers, "--initial", "x", "--target", "y"],
        ):
            self.assertEqual(self.invoke(args, handler)[0], 0)
        self.assertEqual(
            calls,
            [
                "/api/experiments/compare",
                "/api/experiments/coverage",
                "/api/experiments/release-plans",
            ],
        )

    def test_real_local_run_and_subprocess_gate(self):
        # Real Bank ASGI execution; synthetic-only owned directory.
        code, output = self.invoke(
            [
                "run-local",
                "--directory",
                str(self.directory / "lab"),
                "--scenario",
                "bank-schema-first",
            ]
        )
        self.assertEqual(code, 0, output)
        path = self.directory / "actual.json"
        path.write_text(output)
        result = subprocess.run(
            [sys.executable, "-B", "-m", "app.cli", "gate", str(path)],
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["decision"], "passed")

    def test_http_client_never_uses_ambient_proxy(self):
        from unittest.mock import patch

        with patch.dict("os.environ", {"HTTP_PROXY": "http://invalid:9999"}):
            result = LocalApi(
                transport=httpx.MockTransport(lambda _: httpx.Response(200, json={}))
            ).request("GET", "/health")
        self.assertEqual(result, {})

    def test_duplicate_release_policy_keys_rejected(self):
        path = self.directory / "actual.json"
        path.write_text(example_record().model_dump_json())
        policy = self.directory / "policy.json"
        policy.write_text(
            '{"require_live_verification":true,"require_live_verification":false}'
        )
        code, output = self.invoke(["gate", str(path), "--policy", str(policy)])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output)["error"], "invalid_json_input")

    def test_incomparable_comparison_and_plan_read_commands(self):
        identifiers = [str(uuid4()), str(uuid4())]
        self.assertEqual(
            self.invoke(
                ["compare", *identifiers],
                lambda _: httpx.Response(200, json={"status": "incomparable"}),
            )[0],
            3,
        )
        calls = []

        def handler(request):
            calls.append(request.url.path)
            return httpx.Response(200, json={})

        for command in ("plan-result", "plan-risk"):
            self.assertEqual(self.invoke([command, identifiers[0]], handler)[0], 0)
        self.assertEqual(calls[1], calls[0] + "/risk")
