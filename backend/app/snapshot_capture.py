"""Capture and persist original configuration without authorizing mutations."""

from collections.abc import Callable
from datetime import datetime, timezone
from uuid import UUID, uuid4

import httpx

from app.compatibility import check_compatibility
from app.compatibility_models import CompatibilityReport
from app.config import Settings
from app.integrations.snapshot_discovery import (
    SnapshotDiscoveryError,
    read_snapshot_features,
)
from app.safety_models import EnvironmentScope
from app.safety_policy import InstanceBinding
from app.snapshot_models import ConfigurationSnapshot
from app.snapshot_store import SnapshotStore
from app.state_generator import BooleanStateSpace
from app.target_registry import TargetRegistry, TargetRegistryError


class SnapshotCaptureError(Exception):
    """Fixed capture errors; never include original values or upstream data."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SnapshotCaptureService:
    """Coordinate read-only capture using server-owned dependencies."""

    def __init__(
        self,
        store: SnapshotStore,
        registry: TargetRegistry,
        instance: InstanceBinding,
        *,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        if (
            type(store) is not SnapshotStore
            or type(registry) is not TargetRegistry
            or type(instance) is not InstanceBinding
            or not callable(clock)
        ):
            raise SnapshotCaptureError("invalid_capture_dependencies")

        try:
            self._instance = InstanceBinding.model_validate(
                instance.model_dump(warnings="error")
            )
        except Exception:
            raise SnapshotCaptureError("invalid_capture_dependencies") from None

        self._store = store
        self._registry = registry
        self._clock = clock

    def capture(
        self,
        settings: Settings,
        scope: EnvironmentScope,
        target_id: UUID,
        feature_ids: tuple[int, ...],
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> ConfigurationSnapshot:
        """Persist a complete selected-default snapshot or fail without saving."""

        if (
            type(settings) is not Settings
            or type(scope) is not EnvironmentScope
            or type(target_id) is not UUID
        ):
            raise SnapshotCaptureError("invalid_capture_selection")

        try:
            selected = BooleanStateSpace(feature_ids).flag_ids
            if not selected:
                raise ValueError("No features selected")

            validated_scope = EnvironmentScope.model_validate(
                scope.model_dump(warnings="error")
            )
            configured = Settings(
                flagsmith_base_url=settings.flagsmith_base_url,
                flagsmith_management_key=settings.flagsmith_management_key,
                http_timeout_seconds=settings.http_timeout_seconds,
            )
        except Exception:
            raise SnapshotCaptureError("invalid_capture_selection") from None

        if (
            validated_scope.instance_id != self._instance.instance_id
            or validated_scope.instance_url != self._instance.instance_url
            or configured.flagsmith_base_url.removesuffix("/")
            != self._instance.instance_url
        ):
            raise SnapshotCaptureError("snapshot_instance_mismatch")

        try:
            self._registry.get(target_id)
        except TargetRegistryError:
            raise SnapshotCaptureError("snapshot_target_not_registered") from None

        try:
            # Obtain fresh read evidence ourselves rather than accepting
            # an unbound or stale report from a request.
            report = check_compatibility(
                configured,
                self._registry,
                validated_scope.project_id,
                validated_scope.environment_id,
                target_id=target_id,
                transport=transport,
            )
            verified = self._verified_context(
                report, validated_scope, target_id
            )
        except Exception:
            raise SnapshotCaptureError("snapshot_compatibility_failed") from None

        if not verified:
            raise SnapshotCaptureError("snapshot_compatibility_failed")

        started_at = self._timestamp()

        try:
            features = read_snapshot_features(
                configured,
                validated_scope.project_id,
                validated_scope.environment_id,
                selected,
                transport=transport,
            )
        except SnapshotDiscoveryError as error:
            # Preserve only the adapter's known safe vocabulary.
            safe_codes = {
                "invalid_snapshot_selection",
                "invalid_snapshot_response",
                "snapshot_scan_limit_exceeded",
                "incomplete_snapshot_state",
                "unsupported_snapshot_capability",
                "snapshot_scope_mismatch",
                "unsupported_snapshot_value",
                "selected_features_not_found",
            }
            code = (
                error.code
                if error.code in safe_codes
                else "snapshot_read_failed"
            )
            raise SnapshotCaptureError(code) from None
        except Exception:
            raise SnapshotCaptureError("snapshot_read_failed") from None

        try:
            # Detect incomplete or inconsistent results before persisting.
            if tuple(feature.feature_id for feature in features) != selected:
                raise ValueError("Captured selection does not match request")

            snapshot = ConfigurationSnapshot(
                snapshot_id=uuid4(),
                scope=validated_scope,
                target_id=target_id,
                capture_started_at=started_at,
                capture_completed_at=self._timestamp(),
                features=features,
            )
        except Exception:
            raise SnapshotCaptureError("invalid_captured_snapshot") from None

        # Nothing is saved until every selected feature has been captured.
        # SQLite then commits the complete immutable record atomically.
        self._store.save(snapshot)

        # Read back through checksum, schema and context validation.
        return self._store.get(
            snapshot.snapshot_id,
            expected_scope=validated_scope,
            expected_target_id=target_id,
        )

    def _timestamp(self) -> datetime:
        try:
            value = self._clock()
            if type(value) is not datetime or value.utcoffset() is None:
                raise ValueError("An aware server timestamp is required")
            return value.astimezone(timezone.utc)
        except Exception:
            raise SnapshotCaptureError("invalid_capture_timestamp") from None

    @staticmethod
    def _verified_context(
        report: CompatibilityReport,
        scope: EnvironmentScope,
        target_id: UUID,
    ) -> bool:
        if type(report) is not CompatibilityReport:
            return False

        validated = CompatibilityReport.model_validate(
            report.model_dump(warnings="error")
        )
        if (
            validated.project_id != scope.project_id
            or validated.environment_id != scope.environment_id
            or validated.target_id != target_id
            or validated.read_status != "verified"
        ):
            return False

        required = {
            "connection": ("verified", "read_succeeded"),
            "projects_read": ("verified", "read_succeeded"),
            "environments_read": ("verified", "read_succeeded"),
            "feature_states_read": ("verified", "read_succeeded"),
            "target_registration": ("verified", "declaration_registered"),
        }
        observed = {
            item.capability: (item.status, item.reason)
            for item in validated.capabilities
        }

        # Duplicate entries could hide contradictory evidence.
        if len(observed) != len(validated.capabilities):
            return False

        return all(
            observed.get(capability) == evidence
            for capability, evidence in required.items()
        )
        
