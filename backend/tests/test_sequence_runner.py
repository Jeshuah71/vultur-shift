"""Controlled end-to-end execution, fault injection and explicit recovery."""

import asyncio
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

from app.experiment_comparison import compare_experiments
from app.experiment_lab import ControlledExperimentLab, ExperimentLabError
from app.http_assertion_engine import HttpAssertionExecution
from app.http_operation_results import HttpOperationResult
from app.restoration_contracts import RestorationAdapterError
from app.runner_coordination import RunnerCoordinationError
from app.runner_transition import RunnerTransitionService, TransitionError
from app.safety_models import SafetyDecision
from app.state_generator import BooleanStateSpace
from app.state_graph import build_state_graph
from app.transition_coverage import summarize_transition_coverage


class SequenceRunnerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[2]
        self.enterContext(patch("sys.path", [str(root / "sandbox-app"), *sys.path]))
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("No sockets"))
        )
        self.enterContext(
            patch("socket.getaddrinfo", side_effect=AssertionError("No DNS"))
        )
        self.enterContext(
            patch("httpx.Client.send", side_effect=AssertionError("No live reads"))
        )
        self.directory = Path(
            self.enterContext(TemporaryDirectory(prefix="vultur-runner-"))
        )
        self.lab = ControlledExperimentLab(self.directory)

    def bank(self, record):
        from bank_sandbox.store import BankStore

        return BankStore(self.directory / str(record.experiment_id) / "bank.sqlite3")

    async def test_actual_matched_histories_and_restoration(self):
        safe = await self.lab.run("bank-schema-first")
        unsafe = await self.lab.run("bank-engine-first")
        self.assertEqual((safe.execution, unsafe.execution), ("completed", "failed"))
        self.assertEqual((safe.recovery, unsafe.recovery), ("verified", "verified"))
        self.assertEqual(safe.baseline_fingerprint, unsafe.baseline_fingerprint)
        self.assertEqual(safe.workload_fingerprint, unsafe.workload_fingerprint)
        self.assertEqual(safe.final_state_id, unsafe.final_state_id)
        self.assertEqual(safe.invariants[0].outcome, "passed")
        self.assertEqual(
            {
                c.check_id
                for c in unsafe.invariants[0].checks
                if c.outcome == "violated"
            },
            {"ledger_conservation", "account_ledger_agreement", "transaction_postings"},
        )
        actual = [self.bank(record).observe() for record in (safe, unsafe)]
        self.assertEqual(
            [a["balance_cents"] for a in actual[0]["accounts"]],
            [a["balance_cents"] for a in actual[1]["accounts"]],
        )
        self.assertEqual([len(o["ledger"]) for o in actual], [2, 1])
        self.assertTrue(all(not any(o["flags"].values()) for o in actual))
        comparison = compare_experiments(safe, unsafe)
        self.assertTrue(comparison.comparable)
        self.assertEqual(comparison.status, "observed_divergence")
        self.lab.history.save_comparison(comparison)
        self.assertEqual(
            self.lab.history.get_comparison(comparison.comparison_id), comparison
        )
        coverage = summarize_transition_coverage(
            build_state_graph(BooleanStateSpace(safe.flag_ids)), (safe, unsafe)
        )
        self.assertEqual(coverage.denominator, 384)
        self.assertEqual(len(coverage.confirmed_edge_ids), 8)
        self.assertEqual(len(coverage.passed_edge_ids), 1)
        self.assertEqual(coverage.passed_edge_ids, coverage.failed_edge_ids)
        self.assertNotIn("demo-transfer", safe.model_dump_json())

    async def test_durable_attempt_and_active_owner_exist_at_every_write(self):
        seen = []

        def hook(runner, context):
            original = runner.transitions.adapter.apply_change

            def checked(scope, target, change):
                history = runner.transitions.coordinator.require_execution(context)
                seen.append(history.events[-1].kind)
                self.assertEqual(history.events[-1].kind, "mutation_attempted")
                return original(scope, target, change)

            runner.transitions.adapter.apply_change = checked

        self.lab.runner_hook = hook
        record = await self.lab.run("bank-schema-first")
        self.assertEqual(record.recovery, "verified")
        self.assertEqual(seen, ["mutation_attempted"] * 6)

    async def test_guard_denial_never_mutates(self):
        def hook(runner, context):
            runner.transitions.guard._policy = (
                runner.transitions.guard._policy.model_copy(
                    update={"authorizations": ()}
                )
            )

        self.lab.runner_hook = hook
        record = await self.lab.run("bank-schema-first")
        self.assertEqual(record.code, "authorization_denied")
        self.assertEqual(record.recovery, "blocked")
        self.assertEqual(record.transitions, ())
        self.assertFalse(any(self.bank(record).observe()["flags"].values()))

    async def test_authorization_rechecked_after_durable_attempt(self):
        writes = []

        def hook(runner, context):
            original = runner.transitions.guard.check

            def check(settings, scope, target):
                history = runner.transitions.journal.get(
                    context.experiment_id,
                    expected_scope=scope,
                    expected_target_id=target,
                )
                if history.events[-1].kind == "mutation_attempted":
                    return SafetyDecision(reason="expired_authorization")
                return original(settings, scope, target)

            runner.transitions.guard.check = check
            runner.transitions.adapter.apply_change = lambda *args: writes.append(args)

        self.lab.runner_hook = hook
        record = await self.lab.run("bank-schema-first")
        self.assertEqual(record.code, "authorization_denied")
        self.assertEqual(writes, [])
        self.assertEqual(record.recovery, "verified")

    async def test_lost_write_response_is_uncertain_then_restored(self):
        def hook(runner, context):
            original = runner.transitions.adapter.apply_change

            def lost(*args):
                original(*args)
                raise RestorationAdapterError("outcome_unknown")

            runner.transitions.adapter.apply_change = lost

        self.lab.runner_hook = hook
        record = await self.lab.run("bank-schema-first")
        self.assertEqual(record.execution, "unknown")
        self.assertEqual(record.recovery, "verified")
        self.assertEqual(record.transitions[0].status, "uncertain")
        self.assertFalse(any(self.bank(record).observe()["flags"].values()))

    async def test_attempt_journal_failure_prevents_cas(self):
        original = self.lab.journal.append

        def fail_attempt(*args, **kwargs):
            if args[2] == "mutation_attempted":
                raise RuntimeError("private details")
            return original(*args, **kwargs)

        with patch.object(self.lab.journal, "append", side_effect=fail_attempt):
            record = await self.lab.run("bank-schema-first")
        self.assertEqual(record.code, "journal_failed")
        self.assertEqual(record.transitions, ())
        self.assertEqual(record.recovery, "verified")
        self.assertNotIn("transition_attempted", [e.kind for e in record.chronology])

    async def test_confirmation_journal_failure_preserves_attempt(self):
        original = self.lab.journal.append

        def fail_confirmation(*args, **kwargs):
            if args[2] == "mutation_confirmed":
                raise RuntimeError("private details")
            return original(*args, **kwargs)

        with patch.object(self.lab.journal, "append", side_effect=fail_confirmation):
            record = await self.lab.run("bank-schema-first")
        self.assertEqual(record.code, "journal_failed")
        self.assertEqual(record.transitions[0].status, "uncertain")
        self.assertEqual(record.recovery, "verified")

    async def test_missing_effective_observation_is_not_confirmation(self):
        def hook(runner, context):
            original = runner.transitions.http.execute

            async def fail_observation(operation, target, **kwargs):
                if operation.operation_id.startswith("enable-"):
                    return HttpAssertionExecution(
                        HttpOperationResult(
                            operation_id=operation.operation_id,
                            target_id=target.target_id,
                            status="timeout",
                            code="request_timeout",
                            request_outcome="unknown",
                            duration_seconds=0.0,
                        )
                    )
                return await original(operation, target, **kwargs)

            runner.transitions.http.execute = fail_observation

        self.lab.runner_hook = hook
        record = await self.lab.run("bank-schema-first")
        self.assertEqual(record.code, "observation_failed")
        self.assertEqual(record.transitions[0].status, "uncertain")
        self.assertEqual(record.recovery, "verified")

    async def test_restoration_conflict_is_separate_from_execution(self):
        def hook(runner, context):
            def conflict(*args):
                raise RestorationAdapterError("configuration_conflict")

            runner.transitions.adapter.compare_and_set = conflict

        self.lab.runner_hook = hook
        record = await self.lab.run("bank-schema-first")
        self.assertEqual(record.execution, "completed")
        self.assertEqual(record.recovery, "manual_required")

    async def test_nonpristine_reset_rejected_without_erasing_workload(self):
        def hook(runner, context):
            from bank_sandbox.models import Transfer

            runner.transitions.adapter._store.transfer(
                Transfer(
                    source="alice",
                    destination="bob",
                    amount_cents=1,
                    idempotency_key="prior",
                )
            )

        self.lab.runner_hook = hook
        record = await self.lab.run("bank-schema-first")
        self.assertEqual(record.code, "baseline_failed")
        self.assertEqual(len(self.bank(record).observe()["transfers"]), 1)
        self.assertFalse(record.baseline_verified)

    async def test_total_deadline_drains_before_recovery(self):
        def hook(runner, context):
            original = runner.transitions.http.execute

            async def slow(*args, **kwargs):
                await asyncio.sleep(0.03)
                return await original(*args, **kwargs)

            runner.transitions.http.execute = slow

        self.lab.runner_hook = hook
        with patch("app.sequence_runner.MAX_RUN_SECONDS", 0.01):
            record = await self.lab.run("bank-schema-first")
        self.assertEqual(record.execution, "unknown")
        self.assertEqual(record.recovery, "verified")

    async def test_cancelled_post_is_drained_once_and_history_saved(self):
        reached, release = asyncio.Event(), asyncio.Event()
        calls = []

        def hook(runner, context):
            original = runner.transitions.http.execute

            async def delayed(operation, target, **kwargs):
                if operation.operation_id == "transfer":
                    calls.append(operation.operation_id)
                    reached.set()
                    await release.wait()
                return await original(operation, target, **kwargs)

            runner.transitions.http.execute = delayed

        self.lab.runner_hook = hook
        task = asyncio.create_task(self.lab.run("bank-schema-first"))
        await asyncio.wait_for(reached.wait(), 10)
        task.cancel()
        release.set()
        with self.assertRaises(asyncio.CancelledError):
            await task
        record = self.lab.history.list().records[0]
        self.assertEqual(record.execution, "cancelled")
        self.assertEqual(record.recovery, "verified")
        self.assertEqual(calls, ["transfer"])
        self.assertEqual(len(self.bank(record).observe()["transfers"]), 1)

    async def test_busy_and_unsupported_fixture_rejected(self):
        with self.assertRaises(ExperimentLabError):
            await self.lab.run("external-scenario")
        self.lab._busy.acquire()
        try:
            with self.assertRaises(ExperimentLabError) as caught:
                await self.lab.run("bank-schema-first")
            self.assertEqual(caught.exception.code, "experiment_busy")
        finally:
            self.lab._busy.release()

    async def test_f14_post_timeout_retains_flags_until_handler_quiescent(self):
        finished, entered = Event(), Event()
        flags_at_transfer = []
        scenario = self.lab.scenarios[0]
        steps = tuple(
            step.model_copy(update={"timeout_seconds": 1})
            if getattr(step, "method", None) == "POST"
            else step
            for step in scenario.program.steps
        )
        self.lab.scenarios = (
            scenario.model_copy(
                update={"program": scenario.program.model_copy(update={"steps": steps})}
            ),
            self.lab.scenarios[1],
        )

        def hook(runner, context):
            store = runner.transitions.adapter._store
            original = store.transfer

            def slow(request):
                entered.set()
                try:
                    time.sleep(1.3)
                    flags_at_transfer.append(store.observe()["flags"])
                    return original(request)
                finally:
                    finished.set()

            store.transfer = slow

        self.lab.runner_hook = hook
        record = await self.lab.run("bank-schema-first")
        self.assertTrue(entered.is_set())
        self.assertEqual(record.execution, "unknown")
        self.assertEqual(record.recovery, "manual_required")
        self.assertTrue(await asyncio.to_thread(finished.wait, 5))
        self.assertTrue(all(flags_at_transfer[0].values()))
        self.assertTrue(all(self.bank(record).observe()["flags"].values()))

    async def test_preparation_commit_with_lost_discovery_is_incomplete(self):
        with patch.object(
            self.lab.journal, "get", side_effect=RuntimeError("private failure")
        ):
            record = await self.lab.run("bank-schema-first")
        self.assertEqual(record.code, "journal_failed")
        self.assertEqual(record.recovery, "incomplete")
        persisted = self.lab.journal.get(
            record.experiment_id,
            expected_scope=self.lab.scope,
            expected_target_id=self.lab.target.id,
        )
        self.assertEqual(persisted.view.lifecycle, "prepared")

    async def test_business_checkpoint_before_last_edge_stays_unknown(self):
        scenario = self.lab.scenarios[0]
        steps = list(scenario.program.steps)
        last_configuration = steps.pop(5)
        steps.append(last_configuration)
        changed = scenario.model_copy(
            update={
                "program": scenario.program.model_copy(update={"steps": tuple(steps)})
            }
        )
        self.lab.scenarios = (changed, self.lab.scenarios[1])
        record = await self.lab.run("bank-schema-first")
        self.assertEqual(record.execution, "completed")
        self.assertEqual(record.transitions[-1].observation, "unknown")
        self.assertTrue(all(t.observation == "unknown" for t in record.transitions))

    async def test_owned_instance_admission_is_bounded(self):
        with patch("app.experiment_lab.MAX_OWNED_BANKS", 1):
            await self.lab.run("bank-schema-first")
            with self.assertRaises(ExperimentLabError) as caught:
                await self.lab.run("bank-engine-first")
        self.assertEqual(caught.exception.code, "lab_capacity_exceeded")
        self.assertEqual(len([p for p in self.directory.iterdir() if p.is_dir()]), 1)

    async def test_mismatched_asgi_store_dependency_is_rejected(self):
        import httpx
        from fastapi import FastAPI

        from app.http_assertion_engine import HttpAssertionEngine

        def hook(runner, context):
            service = runner.transitions
            other = FastAPI()
            other.state.bank = object()
            http = HttpAssertionEngine(
                self.lab.registry, transport=httpx.ASGITransport(app=other)
            )
            with self.assertRaises(TransitionError):
                RunnerTransitionService(
                    coordinator=service.coordinator,
                    journal=service.journal,
                    adapter=service.adapter,
                    guard=service.guard,
                    settings=service.settings,
                    http=http,
                )

        self.lab.runner_hook = hook
        record = await self.lab.run("bank-schema-first")
        self.assertEqual(record.execution, "completed")

    async def test_transition_requires_owner_and_ordinal(self):
        def hook(runner, context):
            self.runner, self.context = runner, context

        self.lab.runner_hook = hook
        await self.lab.run("bank-schema-first")
        with self.assertRaises(RunnerCoordinationError):
            await self.runner.transitions.execute(self.context, 1)
        self.assertIsNone(self.runner.transitions.coordinator._owner)


if __name__ == "__main__":
    unittest.main()
