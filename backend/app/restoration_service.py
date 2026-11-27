"""Restoration orchestration infrastructure; no live Flagsmith adapter."""

import fcntl
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from app.config import Settings
from app.recovery_events import JournalEventKind
from app.recovery_models import (
    MAX_EVENTS_PER_EXPERIMENT,
    MAX_OPERATIONS_PER_EXPERIMENT,
    MutationIntent,
)
from app.recovery_state import value_digest
from app.recovery_store import JournalHistory, RecoveryJournalStore
from app.restoration_contracts import (
    MAX_RESTORATION_ATTEMPTS_PER_FIELD,
    RestorationAdapter,
    RestorationAdapterError,
    RestorationObservation,
)
from app.restoration_planner import RestorationPlanError, plan_restoration
from app.restoration_state import configuration_digest
from app.safety_guard import EnvironmentSafetyGuard
from app.safety_models import EnvironmentScope, SafetyDecision
from app.snapshot_models import SnapshotValue
from app.snapshot_store import SnapshotStore
from app.state_generator import MAX_FLAGS
from app.target_registry import TargetRegistry, TargetRegistryError


class RestorationServiceError(Exception):
    """Fixed errors without credentials, values or upstream messages."""

    def __init__(self, code: str) -> None:
        allowed = {
            "invalid_restoration_dependencies",
            "invalid_restoration_clock",
            "target_untrusted",
            "authorization_denied",
            "restoration_busy",
            "restoration_lock_failed",
            "invalid_restoration_observation",
            "restoration_journal_failed",
        }
        self.code = code if code in allowed else "restoration_failed"
        super().__init__(self.code)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


MAX_RESTORATION_STEPS = MAX_FLAGS * 2 * (MAX_RESTORATION_ATTEMPTS_PER_FIELD * 3 + 3) + 4


@dataclass(frozen=True, slots=True)
class RestorationResult:
    status: Literal["verified", "blocked", "manual_required", "incomplete"]
    reason: str

    # Restoring configuration does not reset application data.
    application_reset: Literal["not_performed"] = field(
        default="not_performed",
        init=False,
    )
    live_integration: Literal["unverified"] = field(
        default="unverified",
        init=False,
    )


class RestorationService:
    """Use trusted server dependencies rather than request-defined adapters."""

    def __init__(
        self,
        snapshots: SnapshotStore,
        journal: RecoveryJournalStore,
        registry: TargetRegistry,
        guard: EnvironmentSafetyGuard,
        adapter: RestorationAdapter,
        *,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        if (
            type(snapshots) is not SnapshotStore
            or type(journal) is not RecoveryJournalStore
            or type(registry) is not TargetRegistry
            or type(guard) is not EnvironmentSafetyGuard
            or not callable(clock)
            or not callable(getattr(adapter, "read", None))
            or not callable(getattr(adapter, "compare_and_set", None))
        ):
            raise RestorationServiceError("invalid_restoration_dependencies")

        # These components must share the same trusted runtime context.
        if journal._snapshots is not snapshots or guard._registry is not registry:
            raise RestorationServiceError("invalid_restoration_dependencies")

        self._snapshots = snapshots
        self._journal = journal
        self._registry = registry
        self._guard = guard
        self._adapter = adapter
        self._clock = clock

    def _now(self) -> datetime:
        try:
            value = self._clock()
            if type(value) is not datetime or value.utcoffset() is None:
                raise ValueError("An aware timestamp is required")
            return value.astimezone(timezone.utc)
        except Exception:
            raise RestorationServiceError("invalid_restoration_clock") from None

    @contextmanager
    def _exclusive(self) -> Iterator[None]:
        """Lock a separate file so SQLite can use its own database locks."""

        lock_path = f"{self._snapshots._path}.restoration.lock"

        try:
            descriptor = os.open(
                lock_path,
                os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW,
                0o600,
            )
        except OSError:
            raise RestorationServiceError("restoration_lock_failed") from None

        try:
            if os.fstat(descriptor).st_mode & 0o077:
                raise RestorationServiceError("restoration_lock_failed")

            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RestorationServiceError("restoration_busy") from None
            except OSError:
                raise RestorationServiceError("restoration_lock_failed") from None

            yield
        finally:
            # Closing releases ownership, including after an exception.
            # Keep the file: deleting it could let processes lock different
            # file objects under the same pathname.
            os.close(descriptor)

    def _authorize(
        self,
        settings: Settings,
        scope: EnvironmentScope,
        target_id: UUID,
    ) -> None:
        try:
            # A journal's persisted UUID does not recreate trusted registration.
            self._registry.get(target_id)
        except TargetRegistryError:
            raise RestorationServiceError("target_untrusted") from None

        try:
            decision = self._guard.check(settings, scope, target_id)
        except Exception:
            raise RestorationServiceError("authorization_denied") from None

        if type(decision) is not SafetyDecision or not decision.allowed:
            raise RestorationServiceError("authorization_denied")

    def _observe(
        self,
        scope: EnvironmentScope,
        target_id: UUID,
        feature_ids: tuple[int, ...],
    ) -> RestorationObservation:
        started = self._now()

        try:
            raw = self._adapter.read(scope, target_id, feature_ids)
            completed = self._now()

            if type(raw) is not RestorationObservation:
                raise ValueError("Unexpected observation type")

            observed = RestorationObservation.model_validate(
                raw.model_dump(warnings="error")
            )
            if (
                observed.scope != scope
                or observed.target_id != target_id
                or tuple(feature.feature_id for feature in observed.features)
                != feature_ids
                or not started <= observed.observed_at <= completed
            ):
                raise ValueError("Observation does not match this fresh read")
        except Exception:
            raise RestorationServiceError("invalid_restoration_observation") from None

        return observed

    def _append(
        self,
        history: JournalHistory,
        kind: JournalEventKind,
        **fields,
    ) -> JournalHistory:
        header = history.experiment
        try:
            self._journal.append(
                header.experiment_id,
                uuid4(),
                kind,
                expected_scope=header.scope,
                expected_target_id=header.target_id,
                expected_last_position=history.view.last_position,
                **fields,
            )
            return self._journal.get(
                header.experiment_id,
                expected_scope=header.scope,
                expected_target_id=header.target_id,
            )
        except Exception:
            raise RestorationServiceError("restoration_journal_failed") from None

    def _manual(
        self,
        history: JournalHistory,
        reason: str,
        *,
        conflict: bool = False,
    ) -> RestorationResult:
        if history.view.lifecycle not in {"manual_required", "cancelled", "restored"}:
            self._append(
                history,
                "recovery_conflict" if conflict else "manual_required",
                reason="configuration_conflict" if conflict else "operator_required",
            )
        return RestorationResult("manual_required", reason)

    def restore(
        self,
        settings: Settings,
        experiment_id: UUID,
        *,
        scope: EnvironmentScope,
        target_id: UUID,
    ) -> RestorationResult:
        """Reconcile one experiment through an injected conditional adapter."""

        if (
            type(settings) is not Settings
            or type(experiment_id) is not UUID
            or type(scope) is not EnvironmentScope
            or type(target_id) is not UUID
        ):
            return RestorationResult("blocked", "invalid_request")

        try:
            with self._exclusive():
                history = self._journal.get(
                    experiment_id,
                    expected_scope=scope,
                    expected_target_id=target_id,
                )
                snapshot = self._snapshots.get(
                    history.experiment.snapshot_id,
                    expected_scope=scope,
                    expected_target_id=target_id,
                )
                feature_ids = tuple(feature.feature_id for feature in snapshot.features)

                if history.view.lifecycle in {"cancelled", "manual_required"}:
                    return RestorationResult("blocked", "lifecycle_blocked")

                for _ in range(MAX_RESTORATION_STEPS):
                    self._authorize(settings, scope, target_id)
                    observation = self._observe(scope, target_id, feature_ids)

                    try:
                        changes = plan_restoration(
                            snapshot,
                            history.experiment,
                            history.events,
                            observation,
                        )
                    except RestorationPlanError:
                        return self._manual(
                            history,
                            "configuration_conflict",
                            conflict=True,
                        )

                    if history.view.lifecycle == "restored":
                        # Repeated recovery still performs fresh verification,
                        # but never adds writes to an already closed journal.
                        return RestorationResult("verified", "verified_readback")

                    if history.view.lifecycle != "restoring":
                        history = self._append(history, "restoration_started")
                        continue

                    pending = next(
                        (
                            progress
                            for progress in history.view.restorations
                            if progress.status != "confirmed"
                        ),
                        None,
                    )

                    if pending is not None:
                        intent = pending.intent
                        current_feature = next(
                            feature
                            for feature in observation.features
                            if feature.feature_id == intent.feature_id
                        )
                        current_value = (
                            SnapshotValue(
                                kind="boolean",
                                value=current_feature.enabled,
                            )
                            if intent.field_name == "enabled"
                            else current_feature.remote_value
                        )
                        observed_digest = value_digest(current_value)

                        if observed_digest == intent.intended_after_digest:
                            history = self._append(
                                history,
                                "restoration_confirmed",
                                operation_id=intent.operation_id,
                                observed_digest=observed_digest,
                            )
                            continue

                        if pending.status in {"attempted", "unknown"}:
                            # Read before retry: an earlier request may have
                            # succeeded even when its response was lost.
                            history = self._append(
                                history,
                                "restoration_reconciled",
                                operation_id=intent.operation_id,
                                observed_digest=observed_digest,
                            )
                            continue

                        if pending.attempts >= MAX_RESTORATION_ATTEMPTS_PER_FIELD:
                            return self._manual(history, "retry_limit_exceeded")

                        change = next(
                            change
                            for change in changes
                            if change.feature_id == intent.feature_id
                            and change.field_name == intent.field_name
                        )

                        # Commit the attempted-operation record before crossing
                        # the external boundary. Its outcome remains unresolved.
                        history = self._append(
                            history,
                            "restoration_attempted",
                            operation_id=intent.operation_id,
                        )
                        self._authorize(settings, scope, target_id)

                        try:
                            self._adapter.compare_and_set(scope, target_id, change)
                        except Exception as error:
                            history = self._append(
                                history,
                                "restoration_unknown",
                                operation_id=intent.operation_id,
                                reason="outcome_unknown",
                            )

                            if isinstance(error, RestorationAdapterError):
                                if error.code == "conditional_write_unsupported":
                                    return self._manual(history, "adapter_unsupported")
                                if error.code == "configuration_conflict":
                                    return self._manual(
                                        history,
                                        "configuration_conflict",
                                        conflict=True,
                                    )

                        # Even a normal response is not confirmation.
                        # The next iteration independently reads the value.
                        continue

                    if changes:
                        if (
                            len(history.view.operations)
                            + len(history.view.restorations)
                            >= MAX_OPERATIONS_PER_EXPERIMENT
                            or history.view.last_position + 1
                            > MAX_EVENTS_PER_EXPERIMENT - 8
                        ):
                            return self._manual(history, "journal_capacity_exceeded")

                        change = changes[0]
                        intent = MutationIntent(
                            operation_id=uuid4(),
                            feature_id=change.feature_id,
                            feature_state_id=change.feature_state_id,
                            field_name=change.field_name,
                            expected_before_digest=value_digest(
                                change.expected_current
                            ),
                            intended_after_digest=value_digest(change.desired_original),
                        )
                        history = self._append(
                            history,
                            "restoration_intended",
                            intent=intent,
                        )
                        continue

                    # Final verification is another fresh read of every
                    # selected field, not a cached write response.
                    self._authorize(settings, scope, target_id)
                    verified = self._observe(scope, target_id, feature_ids)
                    digest = configuration_digest(verified.features)

                    if digest != configuration_digest(snapshot.features):
                        return self._manual(history, "verification_failed")

                    self._append(
                        history,
                        "restoration_verified",
                        observed_digest=digest,
                    )
                    return RestorationResult("verified", "verified_readback")

                return self._manual(history, "step_limit_exceeded")

        except RestorationServiceError as error:
            blocked = {
                "target_untrusted",
                "authorization_denied",
                "restoration_busy",
            }
            status = "blocked" if error.code in blocked else "incomplete"
            return RestorationResult(status, error.code)
        except Exception:
            # Corruption, persistence failures and unexpected errors cannot
            # become successful restoration or expose raw exception details.
            return RestorationResult("incomplete", "restoration_failed")
