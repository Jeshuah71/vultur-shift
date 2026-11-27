"""Internal restoration state machine; no external reads or writes."""

import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from hashlib import sha256
from typing import Literal
from uuid import UUID

from app.recovery_events import JournalEvent
from app.recovery_models import (
    MAX_EVENTS_PER_EXPERIMENT,
    MAX_OPERATIONS_PER_EXPERIMENT,
    MutationIntent,
)
from app.restoration_contracts import MAX_RESTORATION_ATTEMPTS_PER_FIELD
from app.snapshot_models import ConfigurationSnapshot, FeatureSnapshot, SnapshotValue
from app.state_generator import MAX_FLAGS

FieldKey = tuple[int, str]


class RestorationStateError(Exception):
    """Fixed state errors without configuration values."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class RestorationProgress:
    intent: MutationIntent
    status: Literal["intended", "attempted", "confirmed", "unknown"]
    attempts: int = 0


def configuration_digest(features: tuple[FeatureSnapshot, ...]) -> str:
    """Fingerprint configuration fields independently of capture timestamps."""

    if type(features) is not tuple or not 1 <= len(features) <= MAX_FLAGS:
        raise RestorationStateError("invalid_restoration_configuration")

    try:
        validated = tuple(
            FeatureSnapshot.model_validate(feature.model_dump(warnings="error"))
            for feature in features
        )
        if len({feature.feature_id for feature in validated}) != len(validated):
            raise ValueError("Duplicate feature identifiers")
        if len({feature.feature_state_id for feature in validated}) != len(validated):
            raise ValueError("Duplicate feature-state identifiers")

        ordered = sorted(validated, key=lambda feature: feature.feature_id)
        payload = json.dumps(
            [feature.model_dump(mode="json") for feature in ordered],
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("utf-8")
    except Exception:
        raise RestorationStateError("invalid_restoration_configuration") from None

    return sha256(payload).hexdigest()


class RestorationState:
    """Internal mutable bookkeeping used during pure journal replay."""

    def __init__(
        self,
        snapshot: ConfigurationSnapshot,
        digest_value: Callable[[SnapshotValue], str],
    ) -> None:
        # The main reducer supplies its already-validated snapshot and
        # existing typed-value digest function, not request-provided code.
        self._features = {
            feature.feature_id: feature for feature in snapshot.features
        }
        self._baseline: dict[FieldKey, str] = {}
        for feature in snapshot.features:
            self._baseline[(feature.feature_id, "enabled")] = digest_value(
                SnapshotValue(kind="boolean", value=feature.enabled)
            )
            self._baseline[(feature.feature_id, "remote_value")] = digest_value(
                feature.remote_value
            )

        self._configuration_digest = configuration_digest(snapshot.features)
        self._allowed: dict[FieldKey, frozenset[str]] = {}
        self._used_ids: set[UUID] = set()
        self._operations: dict[UUID, RestorationProgress] = {}
        self._fields: set[FieldKey] = set()
        self._pending: UUID | None = None
        self._started = False

    @property
    def operations(self) -> tuple[RestorationProgress, ...]:
        return tuple(self._operations.values())

    def start(
        self,
        allowed_current: dict[FieldKey, frozenset[str]],
        mutation_ids: frozenset[UUID],
    ) -> None:
        if self._started:
            raise RestorationStateError("invalid_restoration_transition")

        self._allowed = dict(allowed_current)
        self._used_ids = set(mutation_ids)
        self._started = True

    def apply(self, event: JournalEvent) -> Literal["restoring", "restored"]:
        """Apply one event after the main reducer validates history ordering."""

        if not self._started:
            raise RestorationStateError("invalid_restoration_transition")

        if event.kind == "restoration_intended":
            intent = event.intent
            key = (intent.feature_id, intent.field_name)
            feature = self._features.get(intent.feature_id)

            if self._pending is not None or key in self._fields:
                raise RestorationStateError("invalid_restoration_transition")
            if len(self._used_ids) >= MAX_OPERATIONS_PER_EXPERIMENT:
                raise RestorationStateError("restoration_operation_limit_exceeded")
            if event.position > MAX_EVENTS_PER_EXPERIMENT - 8:
                raise RestorationStateError("restoration_event_limit_exceeded")

            if (
                intent.operation_id in self._used_ids
                or feature is None
                or feature.feature_state_id != intent.feature_state_id
                or key not in self._allowed
                or intent.expected_before_digest not in self._allowed[key]
                or intent.intended_after_digest != self._baseline[key]
            ):
                raise RestorationStateError("restoration_value_conflict")

            self._operations[intent.operation_id] = RestorationProgress(
                intent=intent,
                status="intended",
            )
            self._used_ids.add(intent.operation_id)
            self._fields.add(key)
            self._pending = intent.operation_id
            return "restoring"

        if event.kind == "restoration_verified":
            if self._pending is not None:
                raise RestorationStateError("unresolved_restoration_operation")
            if event.observed_digest != self._configuration_digest:
                raise RestorationStateError("restoration_verification_failed")
            return "restored"

        if self._pending is None or event.operation_id != self._pending:
            raise RestorationStateError("invalid_restoration_transition")

        progress = self._operations[self._pending]

        if event.kind == "restoration_attempted":
            if progress.status != "intended":
                raise RestorationStateError("invalid_restoration_transition")
            if progress.attempts >= MAX_RESTORATION_ATTEMPTS_PER_FIELD:
                raise RestorationStateError("restoration_retry_limit_exceeded")

            updated = replace(
                progress,
                status="attempted",
                attempts=progress.attempts + 1,
            )

        elif event.kind == "restoration_unknown":
            if progress.status != "attempted":
                raise RestorationStateError("invalid_restoration_transition")
            updated = replace(progress, status="unknown")

        elif event.kind == "restoration_reconciled":
            if progress.status not in {"attempted", "unknown"}:
                raise RestorationStateError("invalid_restoration_transition")
            if event.observed_digest != progress.intent.expected_before_digest:
                raise RestorationStateError("restoration_value_conflict")

            # A fresh read established that the expected pre-write value
            # remains. Retry can be considered, without resetting its budget.
            updated = replace(progress, status="intended")

        elif event.kind == "restoration_confirmed":
            if event.observed_digest != progress.intent.intended_after_digest:
                raise RestorationStateError("restoration_verification_failed")

            # Fresh readback may confirm the desired value after a crash or
            # before any write is needed. Confirmation is not a write receipt.
            updated = replace(progress, status="confirmed")
            self._operations[self._pending] = updated
            self._pending = None
            return "restoring"

        else:
            raise RestorationStateError("invalid_restoration_transition")

        self._operations[self._pending] = updated
        return "restoring"
    
    