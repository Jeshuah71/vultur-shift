"""Synthetic snapshot model, codec, SQLite and read-only capture regressions."""

import json
import os
import sqlite3
import unittest
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

import httpx
from pydantic import ValidationError

from app.config import Settings
from app.integrations.snapshot_discovery import (
    SnapshotDiscoveryError,
    read_snapshot_features,
)
from app.safety_models import EnvironmentScope
from app.safety_policy import InstanceBinding
from app.snapshot_capture import SnapshotCaptureError, SnapshotCaptureService
from app.snapshot_models import ConfigurationSnapshot, FeatureSnapshot, SnapshotValue
from app.snapshot_serialization import (
    MAX_SNAPSHOT_BYTES,
    SnapshotCodecError,
    deserialize_snapshot,
    serialize_snapshot,
    snapshot_checksum,
)
from app.snapshot_store import SnapshotStore, SnapshotStoreError
from app.target_registry import TargetRegistry
from app.targets import ObservationContract, ResetContract, TargetRegistration


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "snapshots.sqlite3"
        self.now = datetime(2026, 11, 26, 12, tzinfo=timezone.utc)
        self.scope = EnvironmentScope(
            instance_id=uuid4(),
            instance_url="http://localhost:8000",
            project_id=101,
            environment_id=202,
        )
        self.registry = TargetRegistry()
        self.target = self.registry.register(
            TargetRegistration(
                name="Synthetic target",
                base_url="http://localhost:8003",
                reset=ResetContract(path="/reset"),
                observation=ObservationContract(path="/observe"),
            )
        )
        self.settings = Settings(flagsmith_management_key="synthetic-management-secret")
        self.requests = []
        blocker = patch(
            "httpx.HTTPTransport.handle_request",
            side_effect=AssertionError("Real HTTP forbidden"),
        )
        blocker.start()
        self.addCleanup(blocker.stop)

    def feature(self, identifier=1, value=5):
        return {
            "id": identifier,
            "name": f"feature_{identifier}",
            "project": 101,
            "type": "STANDARD",
            "environment_feature_state": {
                "id": identifier + 10,
                "enabled": False,
                "feature_state_value": value,
                "environment": 202,
                "identity": None,
                "feature_segment": None,
            },
        }

    def snapshot(self, values=(True, 5, "synthetic-configuration", None)):
        kinds = {bool: "boolean", int: "integer", str: "string", type(None): "null"}
        return ConfigurationSnapshot(
            snapshot_id=uuid4(),
            scope=self.scope,
            target_id=self.target.id,
            capture_started_at=self.now,
            capture_completed_at=self.now,
            features=tuple(
                FeatureSnapshot(
                    feature_id=index,
                    feature_state_id=index + 10,
                    enabled=False,
                    remote_value=SnapshotValue(kind=kinds[type(value)], value=value),
                )
                for index, value in enumerate(values, 1)
            ),
        )

    def transport(self, pages=None, status=200):
        pages = pages or {1: {"count": 1, "next": None, "results": [self.feature()]}}

        def respond(request):
            self.requests.append(request)
            self.assertEqual(request.method, "GET")
            if status != 200:
                return httpx.Response(status, text="synthetic-private-upstream")
            if request.url.path == "/api/v1/projects/":
                body = [{"id": 101, "name": "Synthetic", "organisation": 1}]
            elif request.url.path == "/api/v1/environments/":
                body = {
                    "count": 1,
                    "next": None,
                    "results": [
                        {
                            "id": 202,
                            "name": "Synthetic",
                            "project": 101,
                            "api_key": "synthetic-environment-secret",
                        }
                    ],
                }
            else:
                self.assertEqual(request.url.path, "/api/v1/projects/101/features/")
                self.assertEqual(request.url.params["environment"], "202")
                body = pages[int(request.url.params["page"])]
            return httpx.Response(200, json=body)

        return httpx.MockTransport(respond)

    def service(self, store=None, clock=None):
        return SnapshotCaptureService(
            store or SnapshotStore(self.path),
            self.registry,
            InstanceBinding(
                instance_id=self.scope.instance_id, instance_url=self.scope.instance_url
            ),
            clock=clock or (lambda: self.now),
        )

    @contextmanager
    def database(self):
        with closing(sqlite3.connect(self.path)) as connection:
            with connection:
                yield connection

    def count(self):
        with self.database() as connection:
            return connection.execute(
                "SELECT COUNT(*) FROM configuration_snapshots_v1"
            ).fetchone()[0]

    def test_typed_round_trip_and_deterministic_bytes(self):
        snapshot = self.snapshot()
        payload = serialize_snapshot(snapshot)
        loaded = deserialize_snapshot(payload, snapshot_checksum(payload))
        self.assertEqual(loaded, snapshot)
        self.assertEqual(
            [type(f.remote_value.value) for f in loaded.features],
            [bool, int, str, type(None)],
        )
        reordered = snapshot.model_copy(update={"features": snapshot.features[::-1]})
        self.assertEqual(serialize_snapshot(reordered), payload)
        self.assertEqual(serialize_snapshot(loaded), payload)
        self.assertNotIn("synthetic-configuration", repr(snapshot))

    def test_mismatched_types_and_value_limits(self):
        for kind, value in (
            ("integer", True),
            ("boolean", 1),
            ("null", ""),
            ("string", "x" * 4097),
            ("integer", 1 << 63),
            ("integer", -(1 << 63) - 1),
        ):
            with self.subTest(kind=kind), self.assertRaises(ValidationError):
                SnapshotValue(kind=kind, value=value)

    def test_duplicate_missing_and_unsupported_fields(self):
        snapshot = self.snapshot()
        for updates in (
            {"features": ()},
            {"features": snapshot.features[:1] * 2},
            {"features": snapshot.features[:1] * 11},
            {"schema_version": 2},
            {"management_key": "synthetic-secret"},
        ):
            with self.assertRaises(ValidationError):
                ConfigurationSnapshot.model_validate(
                    {**snapshot.model_dump(), **updates}
                )
        for field in ("scope", "target_id", "capture_started_at", "features"):
            data = snapshot.model_dump()
            del data[field]
            with self.assertRaises(ValidationError):
                ConfigurationSnapshot.model_validate(data)
        for field, value in (
            ("feature_kind", "MULTIVARIATE"),
            ("scope_kind", "identity_override"),
        ):
            with self.assertRaises(ValidationError):
                FeatureSnapshot.model_validate(
                    {
                        **snapshot.features[0].model_dump(),
                        field: value,
                    }
                )

    def test_utc_normalization_and_invalid_timestamps(self):
        snapshot = self.snapshot()
        offset = self.now.astimezone(timezone(timedelta(hours=-7)))
        equivalent = ConfigurationSnapshot.model_validate(
            {
                **snapshot.model_dump(),
                "capture_started_at": offset,
                "capture_completed_at": offset,
            }
        )
        self.assertEqual(serialize_snapshot(equivalent), serialize_snapshot(snapshot))
        for changes in (
            {"capture_started_at": self.now.replace(tzinfo=None)},
            {"capture_completed_at": self.now - timedelta(seconds=1)},
        ):
            with self.assertRaises(ValidationError):
                ConfigurationSnapshot.model_validate(
                    {**snapshot.model_dump(), **changes}
                )

    def test_corruption_bad_checksums_and_oversized_payloads(self):
        payload = serialize_snapshot(self.snapshot())
        for body, checksum in (
            (payload + b" ", snapshot_checksum(payload)),
            (payload, "invalid"),
            (b"x" * (MAX_SNAPSHOT_BYTES + 1), "0" * 64),
            (b"", "0" * 64),
            ("not-bytes", "0" * 64),
        ):
            with self.assertRaises(SnapshotCodecError):
                deserialize_snapshot(body, checksum)

    def test_noncanonical_and_ambiguous_json_rejected(self):
        payload = serialize_snapshot(self.snapshot())
        data = json.loads(payload)
        no_default = dict(data)
        del no_default["consistency"]
        for body in (
            payload + b" ",
            b'{"x":1,"x":2}',
            b'{"value":NaN}',
            b"[]",
            json.dumps(no_default).encode(),
            json.dumps({**data, "features": []}).encode(),
        ):
            with self.assertRaises(SnapshotCodecError):
                deserialize_snapshot(body, snapshot_checksum(body))

    def test_validation_bypass_is_rechecked_before_serialization(self):
        forged = self.snapshot().model_copy(update={"features": ()})
        with self.assertRaises(SnapshotCodecError):
            serialize_snapshot(forged)

    def test_persistence_reopen_idempotency_and_private_permissions(self):
        snapshot = self.snapshot()
        store = SnapshotStore(self.path)
        self.assertEqual(store.save(snapshot), snapshot.snapshot_id)
        store.save(snapshot)
        self.assertEqual(self.count(), 1)
        self.assertEqual(os.stat(self.path).st_mode & 0o777, 0o600)
        self.assertEqual(
            SnapshotStore(self.path).get(
                snapshot.snapshot_id,
                expected_scope=self.scope,
                expected_target_id=self.target.id,
            ),
            snapshot,
        )

    def test_conflicting_record_and_sql_mutation_are_rejected(self):
        store = SnapshotStore(self.path)
        snapshot = self.snapshot()
        store.save(snapshot)
        with self.assertRaises(SnapshotStoreError):
            store.save(
                snapshot.model_copy(
                    update={
                        "capture_completed_at": self.now + timedelta(seconds=1),
                    }
                )
            )
        for statement in (
            "UPDATE configuration_snapshots_v1 SET checksum = 'changed'",
            "DELETE FROM configuration_snapshots_v1",
        ):
            with self.database() as connection:
                with self.assertRaises(sqlite3.IntegrityError):
                    connection.execute(statement)
        self.assertEqual(self.count(), 1)

    def test_missing_records_and_context_mismatches(self):
        store = SnapshotStore(self.path)
        snapshot = self.snapshot()
        store.save(snapshot)
        for identifier, scope, target in (
            (uuid4(), self.scope, self.target.id),
            (snapshot.snapshot_id, self.scope, uuid4()),
            (
                snapshot.snapshot_id,
                self.scope.model_copy(update={"project_id": 102}),
                self.target.id,
            ),
            (
                snapshot.snapshot_id,
                self.scope.model_copy(update={"environment_id": 203}),
                self.target.id,
            ),
            (
                snapshot.snapshot_id,
                self.scope.model_copy(update={"instance_id": uuid4()}),
                self.target.id,
            ),
        ):
            with self.assertRaises(SnapshotStoreError):
                store.get(identifier, expected_scope=scope, expected_target_id=target)

    def test_database_corruption_is_detected_on_retrieval(self):
        store = SnapshotStore(self.path)
        snapshot = self.snapshot()
        store.save(snapshot)
        # Simulate external file tampering, outside the append-only API.
        with self.database() as connection:
            connection.execute("DROP TRIGGER snapshot_v1_no_update")
            connection.execute(
                "UPDATE configuration_snapshots_v1 SET payload = ?", (b"{}",)
            )
        with self.assertRaises(SnapshotCodecError):
            store.get(
                snapshot.snapshot_id,
                expected_scope=self.scope,
                expected_target_id=self.target.id,
            )

    def test_capacity_rejection_and_failed_insert_rollback(self):
        store = SnapshotStore(self.path)
        with patch("app.snapshot_store.MAX_STORED_SNAPSHOTS", 1):
            store.save(self.snapshot())
            with self.assertRaises(SnapshotStoreError):
                store.save(self.snapshot())
        with self.database() as connection:
            connection.execute("""
                CREATE TRIGGER injected_insert_failure
                BEFORE INSERT ON configuration_snapshots_v1
                BEGIN SELECT RAISE(ABORT, 'synthetic-private-error'); END
            """)
        with self.assertRaisesRegex(
            SnapshotStoreError, "^snapshot_persistence_failed$"
        ):
            store.save(self.snapshot())
        self.assertEqual(self.count(), 1)

    def test_capture_real_services_mocked_http_and_no_secrets_persisted(self):
        store = SnapshotStore(self.path)
        result = self.service(store).capture(
            self.settings, self.scope, self.target.id, (1,), transport=self.transport()
        )
        self.assertEqual(result.features[0].remote_value.value, 5)
        self.assertEqual(result.restoration_contract, "unverified")
        self.assertEqual(result.consistency, "non_atomic_read")
        self.assertEqual(self.count(), 1)
        self.assertEqual(len(self.requests), 5)
        payload = serialize_snapshot(result)
        for forbidden in (
            b"synthetic-management-secret",
            b"synthetic-environment-secret",
            b"organisation",
            b"api_key",
        ):
            self.assertNotIn(forbidden, payload)
            self.assertNotIn(forbidden, self.path.read_bytes())

    def test_pagination_selected_values_only_and_no_following_links(self):
        pages = {
            1: {
                "count": 2,
                "next": "https://unapproved.invalid/secret",
                "results": [self.feature(1, "unselected-private-value")],
            },
            2: {"count": 2, "next": None, "results": [self.feature(2, True)]},
        }
        result = self.service().capture(
            self.settings,
            self.scope,
            self.target.id,
            (2,),
            transport=self.transport(pages),
        )
        self.assertEqual(result.features[0].remote_value.kind, "boolean")
        self.assertNotIn(b"unselected-private-value", serialize_snapshot(result))
        self.assertTrue(all(r.url.host == "localhost" for r in self.requests))

    def test_missing_incomplete_unsupported_and_wrong_scope_states(self):
        for changes in (
            {"type": "MULTIVARIATE"},
            {"environment_feature_state": None},
            {
                "environment_feature_state": {
                    **self.feature()["environment_feature_state"],
                    "environment": 203,
                }
            },
            {
                "environment_feature_state": {
                    **self.feature()["environment_feature_state"],
                    "identity": 1,
                }
            },
            {"environment_feature_state": {"enabled": True}},
        ):
            item = {**self.feature(), **changes}
            with self.assertRaises(SnapshotDiscoveryError):
                read_snapshot_features(
                    self.settings,
                    101,
                    202,
                    (1,),
                    transport=(
                        self.transport(
                            {1: {"count": 1, "next": None, "results": [item]}}
                        )
                    ),
                )

    def test_discovery_limits_duplicates_and_missing_selection(self):
        for page in (
            {"count": 1001, "results": [], "next": None},
            {"count": 101, "results": [self.feature()] * 101, "next": None},
            {"count": 2, "results": [self.feature()] * 2, "next": None},
            {"count": 0, "results": [], "next": "more"},
            {"count": 1, "results": [self.feature(2)], "next": None},
        ):
            with self.assertRaises(SnapshotDiscoveryError):
                read_snapshot_features(
                    self.settings, 101, 202, (1,), transport=self.transport({1: page})
                )

    def test_failed_capture_never_persists_partial_data(self):
        store = SnapshotStore(self.path)
        for feature_ids, transport in (
            ((1, 2), self.transport()),
            ((1,), self.transport(status=403)),
        ):
            with self.assertRaises(SnapshotCaptureError):
                self.service(store).capture(
                    self.settings,
                    self.scope,
                    self.target.id,
                    feature_ids,
                    transport=transport,
                )
            self.assertEqual(self.count(), 0)

    def test_invalid_selection_and_target_rejected_before_http(self):
        service = self.service()
        for feature_ids in ((), (1, 1), (True,), tuple(range(1, 12))):
            with self.assertRaises(SnapshotCaptureError):
                service.capture(self.settings, self.scope, self.target.id, feature_ids)
        for scope, target in (
            (self.scope, uuid4()),
            (self.scope.model_copy(update={"instance_id": uuid4()}), self.target.id),
        ):
            with self.assertRaises(SnapshotCaptureError):
                service.capture(self.settings, scope, target, (1,))
        self.assertFalse(self.requests)
        self.assertEqual(self.count(), 0)

    def test_invalid_clock_and_inconsistent_capture_times(self):
        for clock in (
            lambda: self.now.replace(tzinfo=None),
            iter((self.now, self.now - timedelta(seconds=1))).__next__,
        ):
            with self.assertRaises(SnapshotCaptureError):
                self.service(clock=clock).capture(
                    self.settings,
                    self.scope,
                    self.target.id,
                    (1,),
                    transport=self.transport(),
                )
            self.assertEqual(self.count(), 0)

    def test_private_database_paths_and_permissions(self):
        with self.assertRaises(SnapshotStoreError):
            SnapshotStore("not-a-path")
        self.path.touch(mode=0o644)
        self.path.chmod(0o644)
        with self.assertRaisesRegex(
            SnapshotStoreError, "database_permissions_too_open"
        ):
            SnapshotStore(self.path)
