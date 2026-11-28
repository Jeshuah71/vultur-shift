"""Prepare durable recovery records before controlled execution."""

from datetime import datetime, timezone
from uuid import uuid4

from app.recovery_models import RecoveryExperiment
from app.recovery_store import JournalHistory, RecoveryJournalStore
from app.runner_contracts import RunnerContext
from app.scenario_validation import validate_scenario
from app.snapshot_models import ConfigurationSnapshot
from app.snapshot_serialization import serialize_snapshot, snapshot_checksum
from app.snapshot_store import SnapshotStore
from app.target_registry import TargetRegistry


class RunnerPreparationError(Exception):
    """Fixed errors without configuration values or database details."""

    def __init__(self, code: str) -> None:
        allowed = {
            "invalid_preparation_dependencies",
            "invalid_preparation_context",
            "invalid_preparation_snapshot",
            "journal_preparation_failed",
        }
        self.code = code if code in allowed else "journal_preparation_failed"
        super().__init__(self.code)


def prepare_run(
    context: RunnerContext,
    snapshot: ConfigurationSnapshot,
    *,
    snapshots: SnapshotStore,
    journal: RecoveryJournalStore,
    registry: TargetRegistry,
) -> JournalHistory:
    """Bind a stored original snapshot to a new experiment reservation."""

    if (
        type(snapshots) is not SnapshotStore
        or type(journal) is not RecoveryJournalStore
        or type(registry) is not TargetRegistry
        or journal._snapshots is not snapshots
    ):
        raise RunnerPreparationError("invalid_preparation_dependencies")

    try:
        selected = RunnerContext.model_validate(context)

        # Structural validity alone does not establish target registration,
        # configuration continuity or valid operation references.
        validate_scenario(selected.scenario, registry)

        target_id = selected.scenario.target.target_id
        selected_ids = tuple(
            assignment.flag_id
            for assignment in selected.scenario.baseline.configuration.assignments
        )
    except Exception:
        raise RunnerPreparationError("invalid_preparation_context") from None

    try:
        if type(snapshot) is not ConfigurationSnapshot:
            raise ValueError("A stored snapshot is required")

        # Canonical serialization also revalidates nested legacy models.
        supplied_payload = serialize_snapshot(snapshot)

        persisted = snapshots.get(
            snapshot.snapshot_id,
            expected_scope=selected.scope,
            expected_target_id=target_id,
        )
        persisted_payload = serialize_snapshot(persisted)

        if supplied_payload != persisted_payload:
            raise ValueError("Supplied snapshot differs from storage")

        if tuple(
            feature.feature_id for feature in persisted.features
        ) != selected_ids:
            raise ValueError("Snapshot selection differs from scenario")

        if any(
            feature.remote_value.kind != "null"
            for feature in persisted.features
        ):
            raise ValueError("Unsupported controlled snapshot")

        # Snapshot originals and scenario baseline have different meanings:
        # originals are what recovery restores; baseline is where a run starts.
        # They need not contain identical Boolean values.
        header = RecoveryExperiment(
            experiment_id=selected.experiment_id,
            scope=selected.scope,
            target_id=target_id,
            snapshot_id=persisted.snapshot_id,
            snapshot_checksum=snapshot_checksum(persisted_payload),
            created_at=datetime.now(timezone.utc),
        )
    except Exception:
        raise RunnerPreparationError("invalid_preparation_snapshot") from None

    prepared_event_id = uuid4()

    try:
        # F32 atomically creates the header, first event and reservation.
        # Competing experiments cannot both reserve this environment.
        journal.create(header, prepared_event_id)

        history = journal.get(
            header.experiment_id,
            expected_scope=selected.scope,
            expected_target_id=target_id,
        )

        if (
            history.experiment != header
            or history.view.lifecycle != "prepared"
            or history.view.last_position != 1
            or len(history.events) != 1
            or history.events[0].event_id != prepared_event_id
            or history.events[0].kind != "experiment_prepared"
        ):
            raise ValueError("Unexpected prepared history")
    except Exception:
        # Creation may have committed before readback failed.
        # Retain the reservation and recovery records; never silently remove
        # them, start execution, or retry creation with another experiment ID.
        raise RunnerPreparationError("journal_preparation_failed") from None

    return history

# Preparation is not an execution token or a mutation intent.
# Before each configuration effect, the runner must still:
# authorize through F29, coordinate ownership, persist intent/attempt,
# perform atomic CAS and independently observe the result.
#
# The reservation coordinates cooperating journal users. It does not lock
# external administrators, another database copy or the Bank application.
#
# This function creates a NEW experiment only. An existing experiment must
# use explicit journal inspection/recovery, not automatic recreation.
#
# No application reset, HTTP workload, mutation or restoration occurs here.