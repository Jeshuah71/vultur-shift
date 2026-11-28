"""Integrate scenario declarations, HTTP evidence and Bank invariants."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

from app.bank_observation_projection import project_bank_observation
from app.http_assertion_engine import HttpAssertionEngine
from app.invariant_engine import (
    baseline_observation_operation,
    evaluate_scenario_invariants,
)
from app.invariant_evidence import InvariantOperationEvidence
from app.scenario_bank_fixtures import BANK_FLAG_NAMES, build_bank_scenarios
from app.scenario_http import HttpOperation
from app.target_registry import TargetRegistry
from app.targets import TargetRegistration


class InvariantBankIntegrationTests(unittest.IsolatedAsyncioTestCase):
    """Exercise actual Bank handlers without external network requests."""

    def setUp(self) -> None:
        self.enterContext(
            patch(
                "socket.socket.connect",
                side_effect=AssertionError("Network access forbidden"),
            )
        )

        self.enterContext(
            patch(
                "socket.getaddrinfo",
                side_effect=AssertionError("DNS access forbidden"),
            )
        )

        self.registry = TargetRegistry()

        self.target = self.registry.register(
            TargetRegistration(
                name="Bank",
                base_url="http://127.0.0.1:8003",
                reset={"path": "/reset"},
                observation={"path": "/observe"},
            )
        )

        self.flag_ids = {
            name: index + 1
            for index, name in enumerate(BANK_FLAG_NAMES)
        }

        self.flag_names = {
            identifier: name
            for name, identifier in self.flag_ids.items()
        }

        self.scenarios = build_bank_scenarios(
            self.target,
            self.flag_ids,
        )

    async def execute_history(self, scenario, database_path):
        """Execute a controlled history using real application handlers."""

        root = Path(__file__).resolve().parents[2]

        with patch(
            "sys.path",
            [str(root / "sandbox-app"), *sys.path],
        ):
            from bank_sandbox.main import create_app

        app = create_app(database_path)

        async with app.router.lifespan_context(app):
            engine = HttpAssertionEngine(
                self.registry,
                transport=httpx.ASGITransport(app=app),
            )

            # Each experiment starts with its own fresh SQLite database.
            # Baseline evidence must be captured before changing flags.
            baseline_operation = baseline_observation_operation(
                scenario
            )

            baseline_execution = await engine.execute(
                baseline_operation,
                scenario.target,
                require_json=True,
            )

            self.assertEqual(
                baseline_execution.result.status,
                "completed",
            )

            baseline_evidence = InvariantOperationEvidence(
                operation=baseline_operation,
                execution=baseline_execution,
                sequence=0,
            )

            evidence = {}

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://127.0.0.1:8003",
                trust_env=False,
            ) as client:

                for index, step in enumerate(scenario.program.steps):
                    sequence = index + 1

                    if isinstance(step, HttpOperation):
                        execution = await engine.execute(
                            step,
                            scenario.target,
                            require_json=True,
                        )

                        self.assertEqual(
                            execution.result.status,
                            "completed",
                        )

                        evidence[step.operation_id] = (
                            InvariantOperationEvidence(
                                operation=step,
                                execution=execution,
                                sequence=sequence,
                            )
                        )

                    else:
                        # Test-only mock flag changes.
                        # F14 deliberately does not authorize /flags.
                        flag_name = self.flag_names[
                            step.change.flag_id
                        ]

                        response = await client.post(
                            "/flags",
                            json={
                                "name": flag_name,
                                "enabled": step.change.new_value,
                            },
                        )

                        self.assertEqual(
                            response.status_code,
                            200,
                        )

            final_document = evidence[
                "observe-final"
            ].execution.document

            results = evaluate_scenario_invariants(
                scenario,
                evidence=evidence,
                baseline_evidence=baseline_evidence,
            )

            return (
                baseline_execution.document,
                final_document,
                results,
            )

    async def test_matched_histories_produce_different_invariants(
        self,
    ) -> None:
        """Identical final flags do not guarantee identical behavior."""

        schema_first, engine_first = self.scenarios

        with TemporaryDirectory(
            prefix="vultur-f15-integration-"
        ) as temporary:
            directory = Path(temporary)

            safe_baseline, safe_final, safe_results = (
                await self.execute_history(
                    schema_first,
                    directory / "safe.sqlite3",
                )
            )

            unsafe_baseline, unsafe_final, unsafe_results = (
                await self.execute_history(
                    engine_first,
                    directory / "unsafe.sqlite3",
                )
            )

        # Both experiments must begin from equivalent business data.
        self.assertEqual(
            project_bank_observation(safe_baseline),
            project_bank_observation(unsafe_baseline),
        )

        self.assertEqual(
            safe_baseline["flags"],
            unsafe_baseline["flags"],
        )

        # Every final feature flag must match.
        self.assertEqual(
            safe_final["flags"],
            unsafe_final["flags"],
        )

        self.assertTrue(
            all(
                safe_final["flags"][name] is True
                for name in BANK_FLAG_NAMES
            )
        )

        # Account balances remain identical despite the ledger defect.
        safe_balances = {
            account["id"]: account["balance_cents"]
            for account in safe_final["accounts"]
        }

        unsafe_balances = {
            account["id"]: account["balance_cents"]
            for account in unsafe_final["accounts"]
        }

        self.assertEqual(safe_balances, unsafe_balances)

        self.assertEqual(
            sum(safe_balances.values()),
            150000,
        )

        # The safe history contains both debit and credit postings.
        self.assertEqual(len(safe_final["ledger"]), 2)
        self.assertEqual(len(unsafe_final["ledger"]), 1)

        self.assertEqual(
            safe_results[0].outcome,
            "passed",
        )

        self.assertEqual(
            unsafe_results[0].outcome,
            "violated",
        )

        unsafe_checks = {
            check.check_id: check.outcome
            for check in unsafe_results[0].checks
        }

        self.assertEqual(
            unsafe_checks["ledger_conservation"],
            "violated",
        )

        self.assertEqual(
            unsafe_checks["account_ledger_agreement"],
            "violated",
        )

        self.assertEqual(
            unsafe_checks["transaction_postings"],
            "violated",
        )


if __name__ == "__main__":
    unittest.main()