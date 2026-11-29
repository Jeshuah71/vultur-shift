"""Final integration: nullable CAS, streaming reads, artifact API and full demo."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "sandbox-app"))

from app.config import Settings
from app.experiment_lab import ControlledExperimentLab
from app.integrations.flagsmith import FlagsmithReadError, _get_json
from app.main import app
from app.remote_config_testing import RemoteCandidate, RemoteConfigService


class FinalAsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_null_and_boolean_actual_cas_observation_and_restoration(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = ControlledExperimentLab(Path(directory))
            for feature, candidates in (
                (
                    "nullable_policy",
                    (
                        RemoteCandidate(kind="null", value=None),
                        RemoteCandidate(kind="string", value="relaxed"),
                    ),
                ),
                ("lab_switch", (RemoteCandidate(kind="boolean", value=True),)),
            ):
                report = await RemoteConfigService(lab).run(feature, candidates)
                self.assertTrue(
                    all(
                        c.outcome == "matched" and c.recovery == "verified"
                        for c in report.cases
                    )
                )
                self.assertEqual(report.cases[0].requested.kind, candidates[0].kind)


class FinalIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.settings = Settings(
            flagsmith_base_url="http://127.0.0.1:8000",
            flagsmith_management_key="synthetic-test-only",
        )

    def test_discovery_stream_limits_before_accumulation(self):
        class Stream(httpx.SyncByteStream):
            reads = 0

            def __iter__(self):
                for _ in range(100):
                    self.reads += 1
                    yield b"x" * (128 * 1024)

        stream = Stream()
        transport = httpx.MockTransport(lambda _: httpx.Response(200, stream=stream))
        with self.assertRaisesRegex(FlagsmithReadError, "response_too_large"):
            _get_json(self.settings, "/api/v1/projects/", transport=transport)
        self.assertLess(stream.reads, 100)

    def test_discovery_cooperative_deadline(self):
        with patch(
            "app.integrations.flagsmith.time.monotonic", side_effect=[0.0, 99.0]
        ):
            with self.assertRaisesRegex(FlagsmithReadError, "timeout"):
                _get_json(
                    self.settings,
                    "/api/v1/projects/",
                    transport=httpx.MockTransport(
                        lambda _: httpx.Response(200, json=[])
                    ),
                )

    def test_discovery_nonfinite_json_and_encoding_rejected(self):
        for response, code in (
            (httpx.Response(200, content=b"[NaN]"), "invalid_json"),
            (
                httpx.Response(200, content=b"", headers={"content-encoding": "br"}),
                "unsupported_encoding",
            ),
        ):
            with self.assertRaisesRegex(FlagsmithReadError, code):
                _get_json(
                    self.settings,
                    "/api/v1/projects/",
                    transport=httpx.MockTransport(lambda _: response),
                )

    def test_evidence_index_and_readiness_no_credentials_or_network(self):
        with tempfile.TemporaryDirectory() as directory:
            old_registry = app.state.target_registry
            old_lab = getattr(app.state, "experiment_lab", None)
            lab = ControlledExperimentLab(Path(directory))
            app.state.target_registry, app.state.experiment_lab = lab.registry, lab
            try:
                with TestClient(app, base_url="http://127.0.0.1:8002") as client:
                    response = client.get("/api/evidence/readiness")
                    self.assertEqual(response.status_code, 200)
                    self.assertFalse(response.json()["live_writes_authorized"])
                    result = client.post(
                        "/api/experiments/remote-config",
                        json={
                            "feature": "nullable_policy",
                            "candidates": [{"kind": "null", "value": None}],
                        },
                    )
                    self.assertEqual(result.status_code, 200, result.text)
                    page = client.get(
                        "/api/evidence/artifacts?kind=remote_config&limit=1"
                    ).json()
                    self.assertEqual(page["identifiers"], [result.json()["report_id"]])
                    self.assertEqual(
                        client.get(
                            "/api/evidence/artifacts?kind=target_identity"
                        ).status_code,
                        422,
                    )
                    self.assertEqual(
                        client.get(
                            "/api/evidence/artifacts?kind=remote_config&limit=51"
                        ).status_code,
                        422,
                    )
            finally:
                app.state.target_registry = old_registry
                if old_lab is None:
                    del app.state.experiment_lab
                else:
                    app.state.experiment_lab = old_lab

    def test_complete_demonstration_uses_real_api_cli_and_stdio_tools(self):
        from app.complete_demo import demonstrate

        with tempfile.TemporaryDirectory() as directory:
            report = demonstrate(Path(directory))
        self.assertEqual(
            report["planning"],
            {"state_count": 8, "edge_count": 24, "sequence_count": 6},
        )
        self.assertEqual(report["comparison"]["status"], "observed_divergence")
        self.assertEqual(report["replay"]["status"], "reproduced")
        self.assertEqual(report["minimization"]["status"], "reproduced")
        self.assertEqual(report["release_plan"]["status"], "validated")
        self.assertEqual(report["consistency"]["outcome"], "converged")
        self.assertEqual(report["mcp"]["successful_tool_calls"], 5)
        self.assertEqual([g["exit_code"] for g in report["gates"]], [0, 1, 4])
        self.assertEqual(report["live_integration"], "unverified")
        json.dumps(report, allow_nan=False)
        import subprocess

        original_run = subprocess.run

        def one_failed_tool(*args, **kwargs):
            process = original_run(*args, **kwargs)
            replies = [json.loads(line) for line in process.stdout.splitlines()]
            replies[-1]["result"] = {
                "content": [{"type": "text", "text": "unavailable"}],
                "isError": True,
            }
            return subprocess.CompletedProcess(
                process.args,
                process.returncode,
                stdout=b"".join(json.dumps(r).encode() + b"\n" for r in replies),
                stderr=process.stderr,
            )

        with tempfile.TemporaryDirectory() as directory:
            with patch("app.complete_demo.subprocess.run", side_effect=one_failed_tool):
                partial = demonstrate(Path(directory))
        self.assertFalse(partial["workflow_passed"])
        self.assertEqual(partial["mcp"]["successful_tool_calls"], 4)
