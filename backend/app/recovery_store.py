"""SQLite recovery journal infrastructure; no external operations"""

import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from uuid import UUID

from app.recovery_events import (
    JournalEvent,
    JournalEventKind,
    JournalLifecycle,
    JournalReason,
)
from app.recovery_models import (
    MAX_EVENTS_PER_EXPERIMENT,
    MAX_RECOVERY_EXPERIMENTS,
    MutationIntent,
    RecoveryExperiment,
)
from app.recovery_serialization import (
    MAX_RECOVERY_RECORD_BYTES,
    decode_recovery_record,
    encode_recovery_record,
)
from app.recovery_state import RecoveryView, replay_recovery
from app.safety_models import EnvironmentScope
from app.snapshot_models import ConfigurationSnapshot
from app.snapshot_serialization import deserialize_snapshot
from app.snapshot_store import SnapshotStore


def _journal_utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RecoveryStoreError(Exception):
    """Fixed persistence errors without paths or recovery contents."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code
        

@dataclass(frozen=True, slots=True)
class JournalHistory:
    experiment: RecoveryExperiment
    events: tuple[JournalEvent, ...]
    view: RecoveryView
    
MAX_RECOVERY_PAGE_SIZE = 50


@dataclass(frozen=True, slots=True)
class RecoverySummary:
    experiment: RecoveryExperiment
    lifecycle: JournalLifecycle
    last_position: int
    requires_recovery: bool
    unresolved_operation_ids: tuple[UUID, ...]


@dataclass(frozen=True, slots=True)
class RecoveryPage:
    experiments: tuple[RecoverySummary, ...]
    next_after: UUID | None
    
    
class RecoveryJournalStore:
    """Keep snapshots and recovery records in the same local database."""

    def __init__(
        self,
        snapshots: SnapshotStore,
        *,
        clock: Callable[[], datetime] = _journal_utc_now,
    ) -> None:
        if type(snapshots) is not SnapshotStore:
            raise RecoveryStoreError("invalid_snapshot_store")
        if not callable(clock):
            raise RecoveryStoreError("invalid_recovery_clock")

        # The clock is a server-owned dependency, never request input.
        self._snapshots = snapshots
        self._clock = clock

        try:
            self._initialize()
        except sqlite3.Error:
            raise RecoveryStoreError("recovery_database_unavailable") from None

    def _connect(self) -> sqlite3.Connection:
        # Share F30's database and synchronous FULL connection settings.
        # This is an internal persistence integration, not a public API.
        connection = self._snapshots._connect()
        try:
            connection.execute("PRAGMA foreign_keys = ON")
        except sqlite3.Error:
            connection.close()
            raise
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            with connection:
                # A transaction makes schema initialization all-or-nothing.
                connection.execute("BEGIN IMMEDIATE")

                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS recovery_headers_v1 (
                        experiment_id TEXT PRIMARY KEY NOT NULL,
                        payload BLOB NOT NULL,
                        checksum TEXT NOT NULL,
                        CHECK (
                            typeof(payload) = 'blob'
                            AND length(payload) BETWEEN 1 AND 16384
                        ),
                        CHECK (
                            typeof(checksum) = 'text'
                            AND length(checksum) = 64
                        )
                    )
                    """
                )

                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS recovery_events_v1 (
                        event_id TEXT PRIMARY KEY NOT NULL,
                        experiment_id TEXT NOT NULL
                            REFERENCES recovery_headers_v1(experiment_id),
                        position INTEGER NOT NULL
                            CHECK (position BETWEEN 1 AND 256),
                        payload BLOB NOT NULL,
                        checksum TEXT NOT NULL,
                        previous_digest TEXT NOT NULL,
                        chain_digest TEXT NOT NULL,
                        UNIQUE (experiment_id, position),
                        CHECK (
                            typeof(payload) = 'blob'
                            AND length(payload) BETWEEN 1 AND 16384
                        ),
                        CHECK (
                            typeof(checksum) = 'text'
                            AND length(checksum) = 64
                            AND length(previous_digest) = 64
                            AND length(chain_digest) = 64
                        )
                    )
                    """
                )

                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS recovery_heads_v1 (
                        experiment_id TEXT PRIMARY KEY NOT NULL
                            REFERENCES recovery_headers_v1(experiment_id),
                        position INTEGER NOT NULL
                            CHECK (position BETWEEN 1 AND 256),
                        chain_digest TEXT NOT NULL
                            CHECK (length(chain_digest) = 64)
                    )
                    """
                )

                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS recovery_reservations_v1 (
                        instance_id TEXT NOT NULL,
                        project_id INTEGER NOT NULL CHECK (project_id > 0),
                        environment_id INTEGER NOT NULL CHECK (environment_id > 0),
                        experiment_id TEXT NOT NULL UNIQUE
                            REFERENCES recovery_headers_v1(experiment_id),
                        PRIMARY KEY (instance_id, project_id, environment_id)
                    )
                    """
                )

                # Only fixed table names appear in these SQL statements.
                # Recovery data will always use SQL parameters.
                for table in ("recovery_headers_v1", "recovery_events_v1"):
                    for action in ("UPDATE", "DELETE"):
                        connection.execute(
                            f"""
                            CREATE TRIGGER IF NOT EXISTS {table}_no_{action.lower()}
                            BEFORE {action} ON {table}
                            BEGIN
                                SELECT RAISE(ABORT, 'immutable_recovery_record');
                            END
                            """
                        )

                # BEFORE INSERT guards also reject INSERT OR REPLACE attempts
                # against existing records, unlike UPDATE/DELETE guards alone.
                connection.execute(
                    """
                    CREATE TRIGGER IF NOT EXISTS recovery_header_no_replace
                    BEFORE INSERT ON recovery_headers_v1
                    WHEN EXISTS (
                        SELECT 1 FROM recovery_headers_v1
                        WHERE experiment_id = NEW.experiment_id
                    )
                    BEGIN
                        SELECT RAISE(ABORT, 'duplicate_recovery_header');
                    END
                    """
                )

                connection.execute(
                    """
                    CREATE TRIGGER IF NOT EXISTS recovery_event_no_replace
                    BEFORE INSERT ON recovery_events_v1
                    WHEN EXISTS (
                        SELECT 1 FROM recovery_events_v1
                        WHERE event_id = NEW.event_id
                           OR (
                               experiment_id = NEW.experiment_id
                               AND position = NEW.position
                           )
                    )
                    BEGIN
                        SELECT RAISE(ABORT, 'duplicate_recovery_event');
                    END
                    """
                )
                
    
    @staticmethod
    def _chain_digest(previous_digest: str, event_checksum: str) -> str:
        # Bind each event to its predecessor. This detects accidental changes
        # to orderin/content, but does not authenticate a database writer.
        content = (previous_digest + event_checksum).encode("ascii")
        return sha256(content).hexdigest()
    
    def create(
        self,
        experiment: RecoveryExperiment,
        prepared_event_id: UUID,
    ) -> JournalEvent:
        """Atomically create an experiment and reserve its environment."""

        if type(prepared_event_id) is not UUID:
            raise RecoveryStoreError("invalid_recovery_event_id")

        header_payload, header_checksum = encode_recovery_record(experiment)
        header = decode_recovery_record(
            header_payload, header_checksum, RecoveryExperiment
        )

        prepared = JournalEvent(
            event_id=prepared_event_id,
            experiment_id=header.experiment_id,
            position=1,
            recorded_at=header.created_at,
            kind="experiment_prepared",
        )
        event_payload, event_checksum = encode_recovery_record(prepared)
        chain_digest = self._chain_digest(header_checksum, event_checksum)

        try:
            with closing(self._connect()) as connection:
                with connection:
                    # Serialize writers before checking capacity/reservations.
                    # Two processes cannot both reserve the same environment.
                    connection.execute("BEGIN IMMEDIATE")

                    existing = connection.execute(
                        """
                        SELECT 1 FROM recovery_headers_v1
                        WHERE experiment_id = ?
                        """,
                        (str(header.experiment_id),),
                    ).fetchone()
                    if existing is not None:
                        raise RecoveryStoreError("recovery_experiment_exists")

                    count = connection.execute(
                        "SELECT COUNT(*) FROM recovery_headers_v1"
                    ).fetchone()[0]
                    if count >= MAX_RECOVERY_EXPERIMENTS:
                        raise RecoveryStoreError("recovery_capacity_exceeded")

                    scope = header.scope
                    reservation_key = (
                        str(scope.instance_id),
                        scope.project_id,
                        scope.environment_id,
                    )
                    reserved = connection.execute(
                        """
                        SELECT 1 FROM recovery_reservations_v1
                        WHERE instance_id = ?
                          AND project_id = ?
                          AND environment_id = ?
                        """,
                        reservation_key,
                    ).fetchone()
                    if reserved is not None:
                        raise RecoveryStoreError("recovery_environment_reserved")

                    # Read the original snapshot inside this same transaction.
                    # A separate connection would not share its database view.
                    row = self._snapshots._read_row(
                        connection, header.snapshot_id
                    )
                    if row is None:
                        raise RecoveryStoreError("recovery_snapshot_not_found")

                    snapshot = deserialize_snapshot(row[0], row[1])

                    # Validate snapshot identity, checksum, scope, target and
                    # timestamps before creating any recovery records.
                    replay_recovery(header, snapshot, (prepared,))

                    connection.execute(
                        """
                        INSERT INTO recovery_headers_v1
                            (experiment_id, payload, checksum)
                        VALUES (?, ?, ?)
                        """,
                        (
                            str(header.experiment_id),
                            header_payload,
                            header_checksum,
                        ),
                    )
                    connection.execute(
                        """
                        INSERT INTO recovery_events_v1
                            (
                                event_id, experiment_id, position,
                                payload, checksum, previous_digest, chain_digest
                            )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(prepared.event_id),
                            str(header.experiment_id),
                            1,
                            event_payload,
                            event_checksum,
                            header_checksum,
                            chain_digest,
                        ),
                    )
                    connection.execute(
                        """
                        INSERT INTO recovery_heads_v1
                            (experiment_id, position, chain_digest)
                        VALUES (?, ?, ?)
                        """,
                        (str(header.experiment_id), 1, chain_digest),
                    )
                    connection.execute(
                        """
                        INSERT INTO recovery_reservations_v1
                            (
                                instance_id, project_id,
                                environment_id, experiment_id
                            )
                        VALUES (?, ?, ?, ?)
                        """,
                        reservation_key + (str(header.experiment_id),),
                    )
        except sqlite3.Error:
            raise RecoveryStoreError("recovery_creation_failed") from None

        return prepared

    def _load(
        self,
        connection: sqlite3.Connection,
        experiment_id: UUID,
    ) -> tuple[JournalHistory, ConfigurationSnapshot, str]:
        """Validate one complete journal using the caller's transaction."""

        row = connection.execute(
            """
            SELECT
                CASE
                    WHEN typeof(payload) = 'blob'
                        AND length(payload) BETWEEN 1 AND ?
                    THEN payload
                    ELSE NULL
                END,
                substr(checksum, 1, 65)
            FROM recovery_headers_v1
            WHERE experiment_id = ?
            """,
            (MAX_RECOVERY_RECORD_BYTES, str(experiment_id)),
        ).fetchone()
        if row is None:
            raise RecoveryStoreError("recovery_experiment_not_found")

        header = decode_recovery_record(row[0], row[1], RecoveryExperiment)
        if header.experiment_id != experiment_id:
            raise RecoveryStoreError("recovery_identifier_mismatch")

        head = connection.execute(
            """
            SELECT position, substr(chain_digest, 1, 65)
            FROM recovery_heads_v1
            WHERE experiment_id = ?
            """,
            (str(experiment_id),),
        ).fetchone()
        if (
            head is None
            or type(head[0]) is not int
            or not 1 <= head[0] <= MAX_EVENTS_PER_EXPERIMENT
        ):
            raise RecoveryStoreError("invalid_recovery_head")

        rows = connection.execute(
            """
            SELECT
                substr(event_id, 1, 37),
                position,
                CASE
                    WHEN typeof(payload) = 'blob'
                        AND length(payload) BETWEEN 1 AND ?
                    THEN payload
                    ELSE NULL
                END,
                substr(checksum, 1, 65),
                substr(previous_digest, 1, 65),
                substr(chain_digest, 1, 65)
            FROM recovery_events_v1
            WHERE experiment_id = ?
            ORDER BY position
            LIMIT ?
            """,
            (
                MAX_RECOVERY_RECORD_BYTES,
                str(experiment_id),
                MAX_EVENTS_PER_EXPERIMENT + 1,
            ),
        ).fetchall()

        if not rows or len(rows) != head[0]:
            raise RecoveryStoreError("incomplete_recovery_history")

        events: list[JournalEvent] = []
        previous_digest = row[1]

        for position, stored in enumerate(rows, start=1):
            event_id, stored_position, payload, checksum, predecessor, chain = stored

            if type(stored_position) is not int or stored_position != position:
                raise RecoveryStoreError("invalid_recovery_event_order")

            event = decode_recovery_record(payload, checksum, JournalEvent)
            if (
                str(event.event_id) != event_id
                or event.experiment_id != experiment_id
                or event.position != position
                or predecessor != previous_digest
                or chain != self._chain_digest(previous_digest, checksum)
            ):
                raise RecoveryStoreError("recovery_chain_mismatch")

            events.append(event)
            previous_digest = chain

        # A separate committed head helps detect a missing final event,
        # rather than accepting a truncated but otherwise valid prefix.
        if previous_digest != head[1]:
            raise RecoveryStoreError("recovery_head_mismatch")

        snapshot_row = self._snapshots._read_row(connection, header.snapshot_id)
        if snapshot_row is None:
            raise RecoveryStoreError("recovery_snapshot_not_found")

        snapshot = deserialize_snapshot(snapshot_row[0], snapshot_row[1])
        ordered_events = tuple(events)
        view = replay_recovery(header, snapshot, ordered_events)

        scope = header.scope
        reservation_count = connection.execute(
            """
            SELECT COUNT(*) FROM recovery_reservations_v1
            WHERE experiment_id = ?
            """,
            (str(experiment_id),),
        ).fetchone()[0]

        if view.lifecycle in {"cancelled", "restored"}:
            if reservation_count != 0:
                raise RecoveryStoreError("invalid_recovery_reservation")
        else:
            matching_count = connection.execute(
                """
                SELECT COUNT(*) FROM recovery_reservations_v1
                WHERE experiment_id = ?
                  AND instance_id = ?
                  AND project_id = ?
                  AND environment_id = ?
                """,
                (
                    str(experiment_id),
                    str(scope.instance_id),
                    scope.project_id,
                    scope.environment_id,
                ),
            ).fetchone()[0]
            if reservation_count != 1 or matching_count != 1:
                raise RecoveryStoreError("invalid_recovery_reservation")

        return JournalHistory(header, ordered_events, view), snapshot, previous_digest

    def get(
        self,
        experiment_id: UUID,
        *,
        expected_scope: EnvironmentScope,
        expected_target_id: UUID,
    ) -> JournalHistory:
        """Read a verified journal without granting execution permission."""

        if (
            type(experiment_id) is not UUID
            or type(expected_scope) is not EnvironmentScope
            or type(expected_target_id) is not UUID
        ):
            raise RecoveryStoreError("invalid_recovery_selector")

        try:
            scope = EnvironmentScope.model_validate(
                expected_scope.model_dump(warnings="error")
            )
        except Exception:
            raise RecoveryStoreError("invalid_recovery_selector") from None

        try:
            with closing(self._connect()) as connection:
                with connection:
                    # All reads observe the same SQLite transaction snapshot.
                    connection.execute("BEGIN")
                    history, _, _ = self._load(connection, experiment_id)

                    if (
                        history.experiment.scope != scope
                        or history.experiment.target_id != expected_target_id
                    ):
                        raise RecoveryStoreError("recovery_context_mismatch")
        except sqlite3.Error:
            raise RecoveryStoreError("recovery_read_failed") from None

        return history

    def append(
        self,
        experiment_id: UUID,
        event_id: UUID,
        kind: JournalEventKind,
        *,
        expected_scope: EnvironmentScope,
        expected_target_id: UUID,
        expected_last_position: int,
        intent: MutationIntent | None = None,
        operation_id: UUID | None = None,
        observed_digest: str | None = None,
        reason: JournalReason | None = None,
    ) -> JournalEvent:
        """Commit one validated event before any future external operation."""

        if (
            type(experiment_id) is not UUID
            or type(event_id) is not UUID
            or type(expected_target_id) is not UUID
            or type(expected_scope) is not EnvironmentScope
            or type(expected_last_position) is not int
            or not 1 <= expected_last_position <= MAX_EVENTS_PER_EXPERIMENT
        ):
            raise RecoveryStoreError("invalid_recovery_submission")

        try:
            scope = EnvironmentScope.model_validate(
                expected_scope.model_dump(warnings="error")
            )
        except Exception:
            raise RecoveryStoreError("invalid_recovery_submission") from None

        try:
            with closing(self._connect()) as connection:
                with connection:
                    connection.execute("BEGIN IMMEDIATE")
                    history, snapshot, previous_digest = self._load(
                        connection, experiment_id
                    )

                    if (
                        history.experiment.scope != scope
                        or history.experiment.target_id != expected_target_id
                    ):
                        raise RecoveryStoreError("recovery_context_mismatch")

                    existing = next(
                        (
                            event
                            for event in history.events
                            if event.event_id == event_id
                        ),
                        None,
                    )

                    if existing is None:
                        if expected_last_position != history.view.last_position:
                            raise RecoveryStoreError("stale_recovery_position")
                        if len(history.events) >= MAX_EVENTS_PER_EXPERIMENT:
                            raise RecoveryStoreError("recovery_event_limit_exceeded")

                    try:
                        # Retried submissions reuse the original server metadata.
                        # They do not receive a new timestamp or position.
                        recorded_at = (
                            existing.recorded_at
                            if existing is not None
                            else self._clock()
                        )
                        position = (
                            existing.position
                            if existing is not None
                            else history.view.last_position + 1
                        )
                        event = JournalEvent(
                            event_id=event_id,
                            experiment_id=experiment_id,
                            position=position,
                            recorded_at=recorded_at,
                            kind=kind,
                            intent=intent,
                            operation_id=operation_id,
                            observed_digest=observed_digest,
                            reason=reason,
                        )
                        payload, checksum = encode_recovery_record(event)

                        # Work with a detached, fully revalidated event.
                        event = decode_recovery_record(
                            payload, checksum, JournalEvent
                        )
                    except Exception:
                        raise RecoveryStoreError("invalid_recovery_event") from None

                    if existing is not None:
                        # Idempotency: same event ID and content returns the
                        # original event, even if later events were appended.
                        if event != existing:
                            raise RecoveryStoreError("recovery_event_conflict")
                        return existing

                    reused = connection.execute(
                        "SELECT 1 FROM recovery_events_v1 WHERE event_id = ?",
                        (str(event_id),),
                    ).fetchone()
                    if reused is not None:
                        raise RecoveryStoreError("recovery_event_conflict")

                    # Reject invalid lifecycle/value transitions before writing.
                    view = replay_recovery(
                        history.experiment,
                        snapshot,
                        history.events + (event,),
                    )
                    chain_digest = self._chain_digest(previous_digest, checksum)

                    connection.execute(
                        """
                        INSERT INTO recovery_events_v1
                            (
                                event_id, experiment_id, position,
                                payload, checksum, previous_digest, chain_digest
                            )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(event_id),
                            str(experiment_id),
                            position,
                            payload,
                            checksum,
                            previous_digest,
                            chain_digest,
                        ),
                    )

                    updated = connection.execute(
                        """
                        UPDATE recovery_heads_v1
                        SET position = ?, chain_digest = ?
                        WHERE experiment_id = ?
                          AND position = ?
                          AND chain_digest = ?
                        """,
                        (
                            position,
                            chain_digest,
                            str(experiment_id),
                            history.view.last_position,
                            previous_digest,
                        ),
                    )
                    if updated.rowcount != 1:
                        raise RecoveryStoreError("recovery_head_conflict")

                    if view.lifecycle in {"cancelled", "restored"}:
                        # The reducer permits cancellation only before any
                        # mutation intent. Dirty experiments retain ownership.
                        deleted = connection.execute(
                            """
                            DELETE FROM recovery_reservations_v1
                            WHERE experiment_id = ?
                            """,
                            (str(experiment_id),),
                        )
                        if deleted.rowcount != 1:
                            raise RecoveryStoreError("invalid_recovery_reservation")

                    # Validate the resulting stored history before committing.
                    self._load(connection, experiment_id)
        except sqlite3.Error:
            raise RecoveryStoreError("recovery_append_failed") from None

        return event

    def list_unfinished(
        self,
        *,
        limit: int = 25,
        after_experiment_id: UUID | None = None,
    ) -> RecoveryPage:
        """Discover unfinished journals after restart without executing them."""

        if type(limit) is not int or not 1 <= limit <= MAX_RECOVERY_PAGE_SIZE:
            raise RecoveryStoreError("invalid_recovery_page")
        if (
            after_experiment_id is not None
            and type(after_experiment_id) is not UUID
        ):
            raise RecoveryStoreError("invalid_recovery_page")

        cursor = (
            str(after_experiment_id)
            if after_experiment_id is not None
            else ""
        )
        summaries: list[RecoverySummary] = []

        try:
            with closing(self._connect()) as connection:
                with connection:
                    connection.execute("BEGIN")

                    # Keyset pagination uses the indexed experiment ID.
                    # The extra row tells us whether another page exists.
                    rows = connection.execute(
                        """
                        SELECT substr(experiment_id, 1, 37)
                        FROM recovery_headers_v1
                        WHERE experiment_id > ?
                        ORDER BY experiment_id
                        LIMIT ?
                        """,
                        (cursor, limit + 1),
                    ).fetchall()

                    scanned_ids: list[UUID] = []

                    for row in rows[:limit]:
                        try:
                            experiment_id = UUID(row[0])
                            if str(experiment_id) != row[0]:
                                raise ValueError("Noncanonical identifier")
                        except Exception:
                            raise RecoveryStoreError(
                                "invalid_recovery_identifier"
                            ) from None

                        # Verify each journal before trusting its status.
                        # Keep only summaries, not all histories/snapshots.
                        history, _, _ = self._load(connection, experiment_id)
                        scanned_ids.append(experiment_id)

                        if history.view.lifecycle in {"cancelled", "restored"}:
                            continue

                        summaries.append(RecoverySummary(
                            experiment=history.experiment,
                            lifecycle=history.view.lifecycle,
                            last_position=history.view.last_position,
                            requires_recovery=history.view.requires_recovery,
                            unresolved_operation_ids=(
                                history.view.unresolved_operation_ids
                            ),
                        ))

                    next_after = (
                        scanned_ids[-1] if len(rows) > limit else None
                    )
        except sqlite3.Error:
            raise RecoveryStoreError("recovery_discovery_failed") from None

        return RecoveryPage(
            experiments=tuple(summaries),
            next_after=next_after,
        )


