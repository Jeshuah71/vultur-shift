"""Capture controlled Bank originals using existing F30 persistence."""

from collections.abc import Callable
from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.controlled_bank_adapter import ControlledBankAdapter
from app.restoration_contracts import RestorationObservation
from app.safety_models import EnvironmentScope
from app.snapshot_capture import SnapshotCaptureError
from app.snapshot_models import ConfigurationSnapshot
from app.snapshot_serialization import serialize_snapshot
from app.snapshot_store import SnapshotStore
from app.state_generator import BooleanStateSpace


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ControlledSnapshotCapture:
    """Read and persist originals without contacting live Flagsmith."""

    def __init__(
        self,
        store: SnapshotStore,
        adapter: ControlledBankAdapter,
        *,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        if (
            type(store) is not SnapshotStore
            or type(adapter) is not ControlledBankAdapter
            or not callable(clock)
        ):
            raise SnapshotCaptureError("invalid_capture_dependencies")

        # Dependencies are selected by trusted server/test setup.
        # Never accept a database path or adapter from scenario input.
        self._store = store
        self._adapter = adapter
        self._clock = clock

    def _timestamp(self) -> datetime:
        try:
            value = self._clock()
            if type(value) is not datetime or value.utcoffset() is None:
                raise ValueError("An aware timestamp is required")
            return value.astimezone(timezone.utc)
        except Exception:
            raise SnapshotCaptureError("invalid_capture_timestamp") from None

    def capture(
        self,
        scope: EnvironmentScope,
        target_id: UUID,
        feature_ids: tuple[int, ...],
    ) -> ConfigurationSnapshot:
        """Save complete selected originals and verify their durable copy."""

        try:
            if (
                type(scope) is not EnvironmentScope
                or type(target_id) is not UUID
                or target_id.int == 0
                or type(feature_ids) is not tuple
            ):
                raise ValueError("Invalid capture selection")

            selected_scope = EnvironmentScope.model_validate(
                scope.model_dump(warnings="error")
            )
            if selected_scope.instance_id.int == 0:
                raise ValueError("Instance identifier must not be nil")

            # Reuse F05's strict ID, duplicate and selection-size checks.
            # This only validates a plan; it does not enumerate its states.
            selected = BooleanStateSpace(feature_ids).flag_ids
            if not selected:
                raise ValueError("Selected features are required")
        except Exception:
            raise SnapshotCaptureError("invalid_capture_selection") from None

        started_at = self._timestamp()

        try:
            raw = self._adapter.read(
                selected_scope,
                target_id,
                selected,
            )
        except Exception:
            raise SnapshotCaptureError("snapshot_read_failed") from None

        completed_at = self._timestamp()

        try:
            if type(raw) is not RestorationObservation:
                raise ValueError("Unexpected observation type")

            # Reconstruct nested legacy models rather than trusting objects
            # created through model_construct() or model_copy().
            observed = RestorationObservation.model_validate(
                raw.model_dump(warnings="error")
            )
            if (
                observed.scope != selected_scope
                or observed.target_id != target_id
                or tuple(
                    feature.feature_id for feature in observed.features
                ) != selected
                or not started_at <= observed.observed_at <= completed_at
            ):
                raise ValueError("Observation does not match this fresh read")

            # This capture path supports the controlled Boolean Bank model.
            # Remote configuration and overrides must not silently enter it.
            if any(
                feature.remote_value.kind != "null"
                for feature in observed.features
            ):
                raise ValueError("Unsupported controlled configuration")

            snapshot = ConfigurationSnapshot(
                snapshot_id=uuid4(),
                scope=selected_scope,
                target_id=target_id,
                capture_started_at=started_at,
                capture_completed_at=completed_at,
                features=observed.features,
            )
            expected_payload = serialize_snapshot(snapshot)
        except Exception:
            raise SnapshotCaptureError("invalid_captured_snapshot") from None

        try:
            # SnapshotStore commits the complete record atomically.
            # No external configuration effects occur during capture.
            self._store.save(snapshot)

            # Use F30 checksum/schema/context validation on readback.
            persisted = self._store.get(
                snapshot.snapshot_id,
                expected_scope=selected_scope,
                expected_target_id=target_id,
            )
            if serialize_snapshot(persisted) != expected_payload:
                raise ValueError("Persisted snapshot differs from capture")
        except Exception:
            # Saving may have succeeded before readback failed.
            # Report failure and prohibit execution; do not delete or
            # overwrite an existing recovery record to hide that uncertainty.
            raise SnapshotCaptureError(
                "snapshot_persistence_failed"
            ) from None

        return persisted


# A snapshot preserves originals; it is neither authorization nor a lock.
# Another writer can change configuration after capture. The runner must
# coordinate execution and use expected-value CAS at each write boundary.
#
# The next stage must create the F32 journal/reservation before mutations,
# including any reset that changes mock flags. Capture alone is insufficient.
#
# This controlled path intentionally uses controlled adapter evidence.
# It does not fabricate live compatibility results or alter the existing
# live-read SnapshotCaptureService.
#
# Keep the returned snapshot private: original configuration values can be
# sensitive. Existing consistency/restoration_contract labels remain unchanged.
# Snapshot integrity checks detect changes; they do not authenticate writers.