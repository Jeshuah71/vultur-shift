"""Cooperative execution ownership and durable recovery handoff."""

import fcntl
import os
import stat
from asyncio import current_task
from collections.abc import Iterator
from contextlib import contextmanager
from threading import get_ident
from uuid import uuid4

from app.recovery_store import JournalHistory, RecoveryJournalStore
from app.runner_contracts import RunnerContext
from app.scenario_validation import validate_scenario
from app.snapshot_store import SnapshotStore
from app.target_registry import TargetRegistry


def _task_identity() -> object | None:
    """Identify the current async task, or synchronous execution."""

    try:
        return current_task()
    except RuntimeError:
        # Synchronous callers have no running asyncio event loop.
        return None


class RunnerCoordinationError(Exception):
    """Fixed coordination failures without paths or recovery contents."""

    def __init__(self, code: str) -> None:
        allowed = {
            "invalid_coordination_dependencies",
            "invalid_execution_context",
            "runner_busy",
            "execution_lock_failed",
            "execution_not_prepared",
            "execution_history_failed",
            "recovery_handoff_failed",
        }
        self.code = code if code in allowed else "execution_history_failed"
        super().__init__(self.code)


class RunnerCoordinator:
    """Serialize cooperating execution and restoration services."""

    def __init__(
        self,
        snapshots: SnapshotStore,
        journal: RecoveryJournalStore,
        registry: TargetRegistry,
    ) -> None:
        if (
            type(snapshots) is not SnapshotStore
            or type(journal) is not RecoveryJournalStore
            or type(registry) is not TargetRegistry
            or journal._snapshots is not snapshots
        ):
            raise RunnerCoordinationError(
                "invalid_coordination_dependencies"
            )

        self._snapshots = snapshots
        self._journal = journal
        self._registry = registry
        self._owner: tuple[RunnerContext, int, object | None] | None = None

    @contextmanager
    def _exclusive(self) -> Iterator[None]:
        # Exact same pathname/protocol as RestorationService.
        # Locking SQLite itself would interfere with SQLite transactions.
        lock_path = f"{self._snapshots._path}.restoration.lock"

        try:
            descriptor = os.open(
                lock_path,
                os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW,
                0o600,
            )
        except OSError:
            raise RunnerCoordinationError("execution_lock_failed") from None

        try:
            try:
                metadata = os.fstat(descriptor)
                if (
                    not stat.S_ISREG(metadata.st_mode)
                    or metadata.st_uid != os.getuid()
                    or metadata.st_mode & 0o077
                ):
                    raise RunnerCoordinationError("execution_lock_failed")

                # Nonblocking acquisition avoids waiting behind another run
                # or restoration while holding unrelated application resources.
                fcntl.flock(
                    descriptor,
                    fcntl.LOCK_EX | fcntl.LOCK_NB,
                )
            except BlockingIOError:
                raise RunnerCoordinationError("runner_busy") from None
            except OSError:
                raise RunnerCoordinationError("execution_lock_failed") from None

            yield
        finally:
            # Keep the file. Unlinking it could allow different processes
            # to lock different inodes under the same pathname.
            os.close(descriptor)

    def _history(self, context: RunnerContext) -> JournalHistory:
        try:
            return self._journal.get(
                context.experiment_id,
                expected_scope=context.scope,
                expected_target_id=context.scenario.target.target_id,
            )
        except Exception:
            raise RunnerCoordinationError("execution_history_failed") from None

    def _handoff(self, context: RunnerContext) -> None:
        """Request recovery while execution still owns the sidecar lock."""

        try:
            history = self._history(context)

            if history.view.lifecycle in {"prepared", "running"}:
                self._journal.append(
                    context.experiment_id,
                    uuid4(),
                    "recovery_requested",
                    expected_scope=context.scope,
                    expected_target_id=context.scenario.target.target_id,
                    expected_last_position=history.view.last_position,
                )

            # An uncertain mutation may already have requested recovery.
            # Never append an invalid second recovery transition.
            verified = self._history(context)
            if verified.view.lifecycle not in {
                "recovery_required",
                "restoring",
                "manual_required",
                "restored",
                "cancelled",
            }:
                raise ValueError("Recovery handoff was not established")
        except Exception:
            # Preserve existing records/reservation and report failure.
            # The caller must inspect/recover explicitly, never restart
            # execution on the assumption that nothing happened.
            raise RunnerCoordinationError("recovery_handoff_failed") from None

    @contextmanager
    def execution(
        self,
        context: RunnerContext,
    ) -> Iterator[JournalHistory]:
        """Own one prepared execution phase, then hand off to recovery."""

        try:
            selected = RunnerContext.model_validate(context)
        except Exception:
            raise RunnerCoordinationError("invalid_execution_context") from None

        with self._exclusive():
            try:
                validate_scenario(selected.scenario, self._registry)
            except Exception:
                raise RunnerCoordinationError(
                    "invalid_execution_context"
                ) from None

            history = self._history(selected)

            if (
                history.view.lifecycle != "prepared"
                or history.view.last_position != 1
                or history.view.operations
            ):
                raise RunnerCoordinationError("execution_not_prepared")

            # Thread and task identity prevent another caller from borrowing
            # this coordinator merely because its lock is currently held.
            self._owner = (
                selected,
                get_ident(),
                _task_identity(),
            )

            try:
                yield history
            finally:
                # Revoke execution permission BEFORE recovery handoff.
                # This also prevents reuse after an exception or cancellation.
                self._owner = None
                self._handoff(selected)
                
    def require_execution(
        self,
        context: RunnerContext,
    ) -> JournalHistory:
        """Require this caller's active ownership and fresh execution state."""

        try:
            selected = RunnerContext.model_validate(context)
            owner = self._owner

            if (
                owner is None
                or owner[1] != get_ident()
                or owner[2] is not _task_identity()
                or owner[0].model_dump_json() != selected.model_dump_json()
            ):
                raise ValueError("Caller does not own this execution")
        except Exception:
            raise RunnerCoordinationError("invalid_execution_context") from None

        # Ownership is necessary but not sufficient. Recovery may have been
        # requested since the caller last inspected its entry snapshot.
        history = self._history(selected)
        if history.view.lifecycle not in {"prepared", "running"}:
            raise RunnerCoordinationError("execution_not_prepared")

        return history


# Usage shape:
#
# with coordinator.execution(context):
#     ... authorized, journaled, independently observed execution ...
#
# restoration_service.restore(...)  # AFTER leaving the context
#
# Calling F31 inside the context would attempt to acquire the same lock.
# Releasing ownership after durable recovery handoff permits F31 to acquire
# it; another cooperating executor then sees recovery state and refuses entry.
#
# This advisory lock coordinates users of the same recovery database path.
# It does not lock external administrators, Bank endpoints or database copies.
# Do not nest execution contexts or automatically retry an interrupted run.
#
# No authorization, flag mutation, application reset or restoration occurs here.