"""Real sidecar exclusion and durable recovery handoff without mutation."""

import asyncio
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import test_runner_preparation as preparation_tests

from app.restoration_service import RestorationService, RestorationServiceError
from app.runner_coordination import RunnerCoordinationError, RunnerCoordinator
from app.runner_preparation import RunnerPreparationError


class RunnerCoordinationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = preparation_tests.RunnerPreparationTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.fixture.prepare()
        self.context = self.fixture.context
        self.journal = self.fixture.journal
        self.coordinator = RunnerCoordinator(
            self.fixture.snapshots,
            self.journal,
            self.fixture.bank.registry,
        )
        self.lock_path = Path(str(self.fixture.snapshots._path) + ".restoration.lock")

    def history(self):
        return self.journal.get(
            self.context.experiment_id,
            expected_scope=self.context.scope,
            expected_target_id=self.context.scenario.target.target_id,
        )

    def test_owner_required_and_revoked_after_exit(self):
        with self.assertRaises(RunnerCoordinationError):
            self.coordinator.require_execution(self.context)
        with self.coordinator.execution(self.context):
            self.assertEqual(
                self.coordinator.require_execution(self.context).view.lifecycle,
                "prepared",
            )
            other = self.context.model_copy(update={"experiment_id": uuid4()})
            with self.assertRaises(RunnerCoordinationError):
                self.coordinator.require_execution(other)
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(self.coordinator.require_execution, self.context)
                with self.assertRaises(RunnerCoordinationError):
                    future.result(timeout=5)
        self.assertIsNone(self.coordinator._owner)
        with self.assertRaises(RunnerCoordinationError):
            self.coordinator.require_execution(self.context)

    def test_other_async_task_cannot_borrow_ownership(self):
        async def verify():
            with self.coordinator.execution(self.context):
                self.coordinator.require_execution(self.context)

                async def borrower():
                    with self.assertRaises(RunnerCoordinationError):
                        self.coordinator.require_execution(self.context)

                await asyncio.create_task(borrower())
                self.coordinator.require_execution(self.context)

        asyncio.run(verify())
        self.assertIsNone(self.coordinator._owner)

    def test_owner_cannot_continue_after_recovery_begins(self):
        with self.coordinator.execution(self.context):
            self.journal.append(
                self.context.experiment_id,
                uuid4(),
                "recovery_requested",
                expected_scope=self.context.scope,
                expected_target_id=self.context.scenario.target.target_id,
                expected_last_position=1,
            )
            with self.assertRaises(RunnerCoordinationError) as caught:
                self.coordinator.require_execution(self.context)
            self.assertEqual(caught.exception.code, "execution_not_prepared")

    def test_normal_exit_records_recovery_and_preserves_sidecar(self):
        before = self.fixture.bank.store.observe()
        with self.coordinator.execution(self.context) as history:
            self.assertEqual(history.view.lifecycle, "prepared")
            inode = self.lock_path.stat().st_ino
        self.assertEqual(self.history().view.lifecycle, "recovery_required")
        self.assertEqual(self.history().events[-1].kind, "recovery_requested")
        self.assertEqual(self.lock_path.stat().st_ino, inode)
        self.assertEqual(self.fixture.bank.store.observe(), before)
        with self.coordinator._exclusive():
            self.assertEqual(self.history().view.lifecycle, "recovery_required")

    def test_competing_execution_is_busy_without_stealing_handoff(self):
        other = RunnerCoordinator(
            self.fixture.snapshots, self.journal, self.fixture.bank.registry
        )
        with self.coordinator.execution(self.context):
            with self.assertRaises(RunnerCoordinationError) as caught:
                with other.execution(self.context):
                    self.fail("Second execution acquired ownership")
            self.assertEqual(caught.exception.code, "runner_busy")
            self.assertEqual(self.history().view.lifecycle, "prepared")

    def test_exception_still_handoffs_and_releases(self):
        with self.assertRaisesRegex(RuntimeError, "work failed"):
            with self.coordinator.execution(self.context):
                raise RuntimeError("work failed")
        self.assertEqual(self.history().view.lifecycle, "recovery_required")
        with self.coordinator._exclusive():
            pass

    def test_cancelled_error_triggers_handoff(self):
        with self.assertRaises(asyncio.CancelledError):
            with self.coordinator.execution(self.context):
                raise asyncio.CancelledError()
        self.assertEqual(self.history().view.lifecycle, "recovery_required")

    def test_recovery_state_cannot_reenter_execution(self):
        with self.coordinator.execution(self.context):
            pass
        original = self.history()
        with self.assertRaises(RunnerCoordinationError) as caught:
            with self.coordinator.execution(self.context):
                self.fail("Recovery state entered execution")
        self.assertEqual(caught.exception.code, "execution_not_prepared")
        self.assertEqual(self.history(), original)

    def test_existing_recovery_request_is_not_duplicated(self):
        with self.coordinator.execution(self.context):
            self.journal.append(
                self.context.experiment_id,
                uuid4(),
                "recovery_requested",
                expected_scope=self.context.scope,
                expected_target_id=self.context.scenario.target.target_id,
                expected_last_position=1,
            )
        self.assertEqual(self.history().view.last_position, 2)

    def test_handoff_failure_is_fixed_retains_history_and_releases_lock(self):
        with patch.object(
            self.journal, "append", side_effect=RuntimeError("private details")
        ):
            with self.assertRaises(RunnerCoordinationError) as caught:
                with self.coordinator.execution(self.context):
                    pass
        self.assertEqual(str(caught.exception), "recovery_handoff_failed")
        self.assertEqual(self.history().view.lifecycle, "prepared")
        with self.coordinator._exclusive():
            pass
        # Explicit operator recovery is required; do not retry execution.
        other = self.context.model_copy(update={"experiment_id": uuid4()})
        with self.assertRaises(RunnerPreparationError):
            self.fixture.prepare(context=other)

    def test_real_f31_lock_is_mutually_exclusive_and_available_after_exit(self):
        # Exercise F31's actual lock implementation without invoking recovery
        # or supplying fake authorization evidence to the production service.
        service = SimpleNamespace(_snapshots=self.fixture.snapshots)
        with self.coordinator.execution(self.context):
            with self.assertRaises(RestorationServiceError) as caught:
                with RestorationService._exclusive(service):
                    self.fail("F31 lock acquired during execution")
            self.assertEqual(caught.exception.code, "restoration_busy")
        with RestorationService._exclusive(service):
            with self.assertRaises(RunnerCoordinationError) as caught:
                with self.coordinator._exclusive():
                    self.fail("Execution lock acquired during restoration")
            self.assertEqual(caught.exception.code, "runner_busy")

    def test_unsafe_sidecar_and_invalid_context_reject(self):
        self.lock_path.touch(mode=0o600)
        os.chmod(self.lock_path, 0o644)
        with self.assertRaises(RunnerCoordinationError) as caught:
            with self.coordinator.execution(self.context):
                self.fail("Public sidecar accepted")
        self.assertEqual(caught.exception.code, "execution_lock_failed")
        os.chmod(self.lock_path, 0o600)
        invalid = self.context.model_copy(update={"experiment_id": True})
        with self.assertRaises(RunnerCoordinationError) as caught:
            with self.coordinator.execution(invalid):
                self.fail("Invalid context accepted")
        self.assertEqual(caught.exception.code, "invalid_execution_context")
        self.assertEqual(self.history().view.lifecycle, "prepared")


if __name__ == "__main__":
    unittest.main()
