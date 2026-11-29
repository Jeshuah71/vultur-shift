"""Private bounded declarations and typed derived artifacts for reproducibility."""

import json
from contextlib import closing
from hashlib import sha256
from hmac import compare_digest
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.experiment_models import evidence_fingerprint
from app.safety_models import EnvironmentScope
from app.scenario_configuration import ScenarioModel
from app.scenario_models import ScenarioDefinition
from app.snapshot_store import SnapshotStore

MAX_PRIVATE_RECORDS = 1024
MAX_PRIVATE_BYTES = 256 * 1024


class IntelligenceError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class ScenarioManifest(ScenarioModel):
    experiment_id: UUID
    scope: EnvironmentScope = Field(repr=False)
    scenario: ScenarioDefinition = Field(repr=False)
    source_experiment_id: UUID | None = None
    purpose: Literal["original", "replay", "minimization", "path_validation"] = (
        "original"
    )

    @field_validator("scope")
    @classmethod
    def revalidate_scope(cls, value):
        return EnvironmentScope.model_validate(value.model_dump(warnings="error"))

    @model_validator(mode="after")
    def validate_manifest(self):
        if self.experiment_id.int == 0 or self.scope.instance_id.int == 0:
            raise ValueError("Invalid manifest identity")
        if self.source_experiment_id is not None and (
            self.source_experiment_id.int == 0
            or self.source_experiment_id == self.experiment_id
        ):
            raise ValueError("Invalid provenance")
        if (self.purpose == "original") != (self.source_experiment_id is None):
            raise ValueError("Provenance must match purpose")
        return self

    @property
    def fingerprint(self) -> str:
        # Fingerprint the declaration, not volatile run identity or provenance.
        return evidence_fingerprint(self.scenario.model_dump(mode="json"))


class IntelligenceStore:
    """Append-only checksummed private manifests and safe derived artifacts.

    Declarations contain the synthetic workload needed for replay. They are
    private local recovery data and are never returned by public history APIs.
    Only server-owned declarations enter this store; no credentials are loaded.
    Checksums do not authenticate malicious database owners.
    """

    def __init__(self, snapshots: SnapshotStore):
        if type(snapshots) is not SnapshotStore:
            raise IntelligenceError("invalid_intelligence_store")
        self.snapshots = snapshots
        with closing(snapshots._connect()) as db, db:
            for table in ("scenario_manifests_v1", "intelligence_artifacts_v1"):
                db.execute(
                    f"CREATE TABLE IF NOT EXISTS {table} (record_id TEXT PRIMARY KEY, "
                    "kind TEXT NOT NULL, payload BLOB NOT NULL, "
                    "checksum TEXT NOT NULL, "
                    "CHECK(length(payload) BETWEEN 1 AND 262144))"
                )
                for action in ("UPDATE", "DELETE"):
                    db.execute(
                        f"CREATE TRIGGER IF NOT EXISTS {table}_no_{action} "
                        f"BEFORE {action} ON {table} "
                        "BEGIN SELECT RAISE(ABORT,'immutable_intelligence'); END"
                    )
                db.execute(
                    f"CREATE TRIGGER IF NOT EXISTS {table}_no_replace "
                    f"BEFORE INSERT ON {table} WHEN EXISTS(SELECT 1 FROM {table} "
                    "WHERE record_id=NEW.record_id) "
                    "BEGIN SELECT RAISE(ABORT,'immutable_intelligence'); END"
                )

    @staticmethod
    def _payload(model: BaseModel) -> bytes:
        payload = json.dumps(
            model.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode()
        if not 1 <= len(payload) <= MAX_PRIVATE_BYTES:
            raise IntelligenceError("intelligence_record_too_large")
        return payload

    def _save(self, table, identifier, kind, model):
        if type(identifier) is not UUID or identifier.int == 0:
            raise IntelligenceError("invalid_intelligence_identifier")
        payload = self._payload(model)
        checksum = sha256(payload).hexdigest()
        try:
            with closing(self.snapshots._connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                existing = db.execute(
                    f"SELECT kind,payload,checksum FROM {table} WHERE record_id=?",
                    (str(identifier),),
                ).fetchone()
                if existing is not None:
                    if existing != (kind, payload, checksum):
                        raise IntelligenceError("intelligence_conflict")
                    return identifier
                if (
                    db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                    >= MAX_PRIVATE_RECORDS
                ):
                    raise IntelligenceError("intelligence_capacity_exceeded")
                db.execute(
                    f"INSERT INTO {table} VALUES (?,?,?,?)",
                    (str(identifier), kind, payload, checksum),
                )
        except IntelligenceError:
            raise
        except Exception:
            raise IntelligenceError("intelligence_storage_failed") from None
        return identifier

    def _get(self, table, identifier, kind, model):
        if type(identifier) is not UUID or identifier.int == 0:
            raise IntelligenceError("invalid_intelligence_identifier")
        try:
            with closing(self.snapshots._connect()) as db:
                row = db.execute(
                    "SELECT CASE WHEN typeof(kind)='text' AND length(kind)<=32 "
                    "THEN kind ELSE NULL END, CASE WHEN typeof(payload)='blob' "
                    "AND length(payload) BETWEEN 1 AND ? THEN payload ELSE NULL END, "
                    "CASE WHEN typeof(checksum)='text' AND length(checksum)=64 "
                    f"THEN checksum ELSE NULL END FROM {table} WHERE record_id=?",
                    (MAX_PRIVATE_BYTES, str(identifier)),
                ).fetchone()
            if row is None:
                raise IntelligenceError("intelligence_not_found")
            if (
                row[0] != kind
                or type(row[1]) is not bytes
                or type(row[2]) is not str
                or not compare_digest(sha256(row[1]).hexdigest(), row[2])
            ):
                raise ValueError("Invalid private record")
            result = model.model_validate_json(row[1])
            identity_field = {
                "scenario": "experiment_id",
                "replay": "replay_id",
                "minimization": "minimization_id",
                "release_plan": "plan_id",
                "remote_config": "report_id",
                "consistency": "report_id",
                "target_identity": "target_id",
            }[kind]
            if (
                getattr(result, identity_field) != identifier
                or self._payload(result) != row[1]
            ):
                raise ValueError("Noncanonical private record")
            return result
        except IntelligenceError:
            raise
        except Exception:
            raise IntelligenceError("intelligence_corrupt") from None

    def save_manifest(self, manifest: ScenarioManifest) -> UUID:
        manifest = ScenarioManifest.model_validate(manifest)
        return self._save(
            "scenario_manifests_v1", manifest.experiment_id, "scenario", manifest
        )

    def get_manifest(self, identifier: UUID) -> ScenarioManifest:
        result = self._get(
            "scenario_manifests_v1", identifier, "scenario", ScenarioManifest
        )
        if result.experiment_id != identifier:
            raise IntelligenceError("intelligence_corrupt")
        return result

    def save_artifact(self, identifier: UUID, kind: str, model: BaseModel) -> UUID:
        if kind not in {
            "replay",
            "minimization",
            "release_plan",
            "remote_config",
            "consistency",
            "target_identity",
        }:
            raise IntelligenceError("invalid_artifact_kind")
        return self._save("intelligence_artifacts_v1", identifier, kind, model)

    def get_artifact(self, identifier: UUID, kind: str, model: type[BaseModel]):
        if kind not in {
            "replay",
            "minimization",
            "release_plan",
            "remote_config",
            "consistency",
            "target_identity",
        }:
            raise IntelligenceError("invalid_artifact_kind")
        return self._get("intelligence_artifacts_v1", identifier, kind, model)
