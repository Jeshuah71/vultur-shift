"""Private declaration integrity, bounds and immutable provenance."""

import json
import unittest
from contextlib import closing
from hashlib import sha256
from unittest.mock import patch
from uuid import UUID, uuid4

import test_sequence_runner as runner_tests
from pydantic import ValidationError
from test_experiment_evidence import example_record

from app.experiment_manifests import (
    IntelligenceError,
    IntelligenceStore,
    ScenarioManifest,
)


class IntelligenceStorageTests(unittest.TestCase):
    def setUp(self):
        self.fixture = runner_tests.SequenceRunnerTests()
        self.fixture.addCleanup = self.addCleanup
        self.fixture.setUp()
        self.lab = self.fixture.lab
        self.manifest = ScenarioManifest(
            experiment_id=uuid4(), scope=self.lab.scope, scenario=self.lab.scenarios[0]
        )

    def test_private_manifest_roundtrip_and_idempotency(self):
        self.lab.intelligence.save_manifest(self.manifest)
        self.lab.intelligence.save_manifest(self.manifest)
        self.assertEqual(
            IntelligenceStore(self.lab.snapshots).get_manifest(
                self.manifest.experiment_id
            ),
            self.manifest,
        )
        with self.assertRaises(IntelligenceError):
            self.lab.intelligence.save_manifest(
                self.manifest.model_copy(update={"scenario": self.lab.scenarios[1]})
            )

    def test_accepted_legacy_history_remains_readable_without_rewriting(self):
        record = example_record()
        payload = json.dumps(
            record.model_dump(
                mode="json",
                exclude={"declaration_fingerprint", "source_experiment_id", "purpose"},
            ),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode()
        with closing(self.lab.snapshots._connect()) as db, db:
            db.execute(
                "INSERT INTO experiment_results_v1 VALUES (?,?,?)",
                (str(record.experiment_id), payload, sha256(payload).hexdigest()),
            )
        loaded = self.lab.history.get(record.experiment_id)
        self.assertIsNone(loaded.declaration_fingerprint)
        self.assertEqual(loaded.purpose, "original")
        self.assertEqual(self.lab.history.save(loaded), loaded.experiment_id)
        with closing(self.lab.snapshots._connect()) as db:
            preserved = db.execute(
                "SELECT payload FROM experiment_results_v1 WHERE record_id=?",
                (str(record.experiment_id),),
            ).fetchone()[0]
        self.assertEqual(preserved, payload)

    def test_rejects_nil_ids_and_invalid_provenance(self):
        for update in (
            {"experiment_id": UUID(int=0)},
            {"purpose": "replay"},
            {"source_experiment_id": self.manifest.experiment_id},
        ):
            with self.assertRaises(ValidationError):
                ScenarioManifest.model_validate(self.manifest.model_copy(update=update))

    def test_capacity_error_has_no_partial_record(self):
        with patch("app.experiment_manifests.MAX_PRIVATE_RECORDS", 0):
            with self.assertRaises(IntelligenceError) as caught:
                self.lab.intelligence.save_manifest(self.manifest)
        self.assertEqual(caught.exception.code, "intelligence_capacity_exceeded")
        with self.assertRaises(IntelligenceError):
            self.lab.intelligence.get_manifest(self.manifest.experiment_id)

    def test_misbound_payload_and_corruption_fail_closed(self):
        other = uuid4()
        self.lab.intelligence._save(
            "scenario_manifests_v1", other, "scenario", self.manifest
        )
        with self.assertRaises(IntelligenceError):
            self.lab.intelligence.get_manifest(other)
        self.lab.intelligence.save_manifest(self.manifest)
        with closing(self.lab.snapshots._connect()) as db, db:
            db.execute("DROP TRIGGER scenario_manifests_v1_no_UPDATE")
            db.execute(
                "UPDATE scenario_manifests_v1 SET checksum=? WHERE record_id=?",
                ("f" * 64, str(self.manifest.experiment_id)),
            )
        with self.assertRaises(IntelligenceError) as caught:
            self.lab.intelligence.get_manifest(self.manifest.experiment_id)
        self.assertEqual(caught.exception.code, "intelligence_corrupt")


if __name__ == "__main__":
    unittest.main()
