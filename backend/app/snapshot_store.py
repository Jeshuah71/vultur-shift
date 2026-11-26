"""Append-only SQLite snapshot presistence; no Flagsmith operations"""

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import UUID

from app.safety_models import EnvironmentScope
from app.snapshot_models import ConfigurationSnapshot
from app.snapshot_serialization import (
    MAX_SNAPSHOT_BYTES,
    deserialize_snapshot,
    serialize_snapshot,
    snapshot_checksum,
)

MAX_STORED_SNAPSHOTS = 1024


class SnapshotStoreError(Exception):
    """Fixed persistence errors without database paths or record contents."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class SnapshotStore:
    """Store immutable recovery records in a server-selected local database."""

    def __init__(self, path: Path) -> None:
        # The server chooses this path. Never accept it from an API request.
        if not isinstance(path, Path):
            raise SnapshotStoreError("invalid_database_path")
        if path.suffix not in {".db", ".sqlite", ".sqlite3"}:
            raise SnapshotStoreError("invalid_database_path")

        self._path = path.absolute()

        try:
            if self._path.is_symlink():
                raise SnapshotStoreError("invalid_database_path")

            # New databases are private to the current OS user.
            # Existing file permissions are not silently changed.
            try:
                descriptor = os.open(
                    self._path,
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                    0o600,
                )
            except FileExistsError:
                pass
            else:
                os.close(descriptor)

            if not self._path.is_file():
                raise SnapshotStoreError("invalid_database_path")
            if self._path.stat().st_mode & 0o077:
                raise SnapshotStoreError("database_permissions_too_open")

            self._initialize()
        except SnapshotStoreError:
            raise
        except (OSError, sqlite3.Error):
            raise SnapshotStoreError("database_unavailable") from None

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=5.0)
        try:
            # Ask SQLite to synchronize transaction commits to storage.
            # Durability still depends on the filesystem and hardware.
            connection.execute("PRAGMA synchronous = FULL")
        except sqlite3.Error:
            connection.close()
            raise
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS configuration_snapshots_v1 (
                        snapshot_id TEXT PRIMARY KEY NOT NULL,
                        payload BLOB NOT NULL,
                        checksum TEXT NOT NULL,
                        CHECK (
                            typeof(payload) = 'blob'
                            AND length(payload) BETWEEN 1 AND 262144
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
                    CREATE TRIGGER IF NOT EXISTS snapshot_v1_no_update
                    BEFORE UPDATE ON configuration_snapshots_v1
                    BEGIN
                        SELECT RAISE(ABORT, 'immutable_snapshot');
                    END
                    """
                )
                connection.execute(
                    """
                    CREATE TRIGGER IF NOT EXISTS snapshot_v1_no_delete
                    BEFORE DELETE ON configuration_snapshots_v1
                    BEGIN
                        SELECT RAISE(ABORT, 'immutable_snapshot');
                    END
                    """
                )

    @staticmethod
    def _read_row(
        connection: sqlite3.Connection,
        snapshot_id: UUID,
    ) -> tuple | None:
        # Check sizes inside SQLite before transferring potentially corrupted
        # oversized values into Python.
        return connection.execute(
            """
            SELECT
                CASE
                    WHEN typeof(payload) = 'blob'
                        AND length(payload) BETWEEN 1 AND ?
                    THEN payload
                    ELSE NULL
                END,
                CASE
                    WHEN typeof(checksum) = 'text' AND length(checksum) = 64
                    THEN checksum
                    ELSE NULL
                END
            FROM configuration_snapshots_v1
            WHERE snapshot_id = ?
            """,
            (MAX_SNAPSHOT_BYTES, str(snapshot_id)),
        ).fetchone()

    def save(self, snapshot: ConfigurationSnapshot) -> UUID:
        payload = serialize_snapshot(snapshot)
        checksum = snapshot_checksum(payload)

        try:
            with closing(self._connect()) as connection:
                with connection:
                    # Reserve the writer before checking capacity and inserting.
                    # Concurrent saves cannot both claim the final available slot.
                    connection.execute("BEGIN IMMEDIATE")

                    existing = self._read_row(connection, snapshot.snapshot_id)
                    if existing is not None:
                        if existing != (payload, checksum):
                            raise SnapshotStoreError("snapshot_conflict")
                        return snapshot.snapshot_id

                    count = connection.execute(
                        "SELECT COUNT(*) FROM configuration_snapshots_v1"
                    ).fetchone()[0]
                    if count >= MAX_STORED_SNAPSHOTS:
                        raise SnapshotStoreError("snapshot_capacity_exceeded")

                    # Parameters keep values separate from executable SQL.
                    connection.execute(
                        """
                        INSERT INTO configuration_snapshots_v1
                            (snapshot_id, payload, checksum)
                        VALUES (?, ?, ?)
                        """,
                        (str(snapshot.snapshot_id), payload, checksum),
                    )
        except sqlite3.Error:
            raise SnapshotStoreError("snapshot_persistence_failed") from None

        return snapshot.snapshot_id

    def get(
        self,
        snapshot_id: UUID,
        *,
        expected_scope: EnvironmentScope,
        expected_target_id: UUID,
    ) -> ConfigurationSnapshot:
        if (
            type(snapshot_id) is not UUID
            or type(expected_scope) is not EnvironmentScope
            or type(expected_target_id) is not UUID
        ):
            raise SnapshotStoreError("invalid_snapshot_selector")

        try:
            scope = EnvironmentScope.model_validate(
                expected_scope.model_dump(warnings="error")
            )
        except Exception:
            raise SnapshotStoreError("invalid_snapshot_selector") from None

        try:
            with closing(self._connect()) as connection:
                row = self._read_row(connection, snapshot_id)
        except sqlite3.Error:
            raise SnapshotStoreError("snapshot_retrieval_failed") from None

        if row is None:
            raise SnapshotStoreError("snapshot_not_found")

        snapshot = deserialize_snapshot(row[0], row[1])

        # Valid content must also belong to the exact requested recovery scope.
        if (
            snapshot.snapshot_id != snapshot_id
            or snapshot.scope != scope
            or snapshot.target_id != expected_target_id
        ):
            raise SnapshotStoreError("snapshot_context_mismatch")

        return snapshot