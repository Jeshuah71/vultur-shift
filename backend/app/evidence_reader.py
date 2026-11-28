"""Read-only SQLite projection for MCP. No lab, schema creation or rebinding."""

import os
import sqlite3
import stat
from contextlib import closing
from pathlib import Path
from uuid import UUID

from app.experiment_history import ExperimentHistoryStore
from app.experiment_manifests import IntelligenceError, IntelligenceStore
from app.experiment_models import ExperimentRecord, evidence_fingerprint
from app.failure_fingerprints import fingerprint_experiment
from app.fault_intelligence import declaration_signatures
from app.release_gate import GatePolicy, evaluate_gate
from app.release_planning import ReleasePath, assess_path_risk


class _ReadOnlyDatabase:
    def __init__(self, path: Path):
        metadata = path.lstat()
        if (
            not stat.S_ISREG(metadata.st_mode)
            or stat.S_ISLNK(metadata.st_mode)
            or metadata.st_uid != os.getuid()
            or metadata.st_mode & 0o077
        ):
            raise ValueError("invalid_evidence_database")
        self.uri = path.absolute().as_uri() + "?mode=ro"

    def _connect(self):
        db = sqlite3.connect(self.uri, uri=True, timeout=1)
        db.execute("PRAGMA query_only=ON")
        return db


class EvidenceReader:
    """Tool arguments select IDs only; database path is trusted startup config."""

    def __init__(self, path: Path):
        self.database = _ReadOnlyDatabase(path)
        # Reuse canonical checksum/legacy decoding without calling constructors
        # that create tables. No write method is exposed by this facade.
        self.artifacts = object.__new__(IntelligenceStore)
        self.artifacts.snapshots = self.database

    def list_experiments(self, *, limit=20, after=None):
        if type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("invalid_page")
        if after is not None and (type(after) is not UUID or after.int == 0):
            raise ValueError("invalid_cursor")
        with closing(self.database._connect()) as db:
            rows = db.execute(
                "SELECT record_id FROM experiment_results_v1 WHERE record_id>? "
                "ORDER BY record_id LIMIT ?",
                (str(after) if after else "", limit + 1),
            ).fetchall()
        selected = [UUID(r[0]) for r in rows[:limit]]
        records = [self.get_experiment_results(identifier) for identifier in selected]
        return {
            "records": records,
            "next_after": str(selected[-1]) if len(rows) > limit else None,
        }

    def _record(self, identifier):
        if type(identifier) is not UUID or identifier.int == 0:
            raise ValueError("invalid_experiment_identifier")
        with closing(self.database._connect()) as db:
            row = ExperimentHistoryStore._row(db, "experiment_results_v1", identifier)
        if row is None:
            raise ValueError("experiment_not_found")
        return ExperimentHistoryStore._decode(row, ExperimentRecord, identifier)

    def get_experiment_results(self, identifier):
        return self._record(identifier).model_dump(mode="json")

    def get_failed_transitions(self, identifier):
        record = self._record(identifier)
        # Unknown transitions are separately retained, never called failures.
        return {
            "experiment_id": str(identifier),
            "provenance": {
                "source_experiment_id": str(record.source_experiment_id)
                if record.source_experiment_id
                else None,
                "purpose": record.purpose,
            },
            "failed": [
                t.model_dump(mode="json")
                for t in record.transitions
                if t.observation == "failed"
            ],
            "uncertain": [
                t.model_dump(mode="json")
                for t in record.transitions
                if t.status != "confirmed" or t.observation == "unknown"
            ],
            "execution": record.execution,
            "recovery": record.recovery,
        }

    def get_failure_details(self, identifier):
        record = self._record(identifier)
        return {
            "experiment_id": str(identifier),
            "source_experiment_id": str(record.source_experiment_id)
            if record.source_experiment_id
            else None,
            "purpose": record.purpose,
            "failure": fingerprint_experiment(record).model_dump(mode="json"),
            "execution": record.execution,
            "recovery": record.recovery,
            "invariants": [i.model_dump(mode="json") for i in record.invariants],
        }

    def get_validated_paths(self, *, limit=20, after=None):
        if type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("invalid_page")
        if after is not None and (type(after) is not UUID or after.int == 0):
            raise ValueError("invalid_cursor")
        with closing(self.database._connect()) as db:
            rows = db.execute(
                "SELECT record_id FROM intelligence_artifacts_v1 "
                "WHERE kind='release_plan' AND record_id>? ORDER BY record_id LIMIT ?",
                (str(after) if after else "", limit + 1),
            ).fetchall()
        paths = []
        # Paginate scanned records, not only matches: sparse pages remain bounded.
        for row in rows[:limit]:
            identifier = UUID(row[0])
            plan = self.artifacts.get_artifact(identifier, "release_plan", ReleasePath)
            if plan.status == "validated":
                records = tuple(self._record(i) for i in plan.evidence_ids)
                assess_path_risk(plan, records)
                child = next(
                    (
                        r
                        for r in records
                        if r.experiment_id == plan.validation_experiment_id
                    ),
                    None,
                )
                if (
                    child is None
                    or evaluate_gate(
                        child, GatePolicy(min_confirmed_transitions=0)
                    ).exit_code
                    != 0
                    or len(child.transitions) != len(plan.steps)
                    or child.final_state_id != plan.target_state_id
                    or child.purpose != "path_validation"
                    or child.source_experiment_id
                    not in {
                        r.experiment_id
                        for r in records
                        if r.experiment_id != child.experiment_id
                    }
                ):
                    raise IntelligenceError("intelligence_corrupt")
                manifest = self.artifacts.get_manifest(child.experiment_id)
                if (
                    manifest.purpose != child.purpose
                    or manifest.source_experiment_id != child.source_experiment_id
                    or manifest.fingerprint != child.declaration_fingerprint
                    or manifest.scenario.target.target_id != child.target_id
                    or evidence_fingerprint(manifest.scope.model_dump(mode="json"))
                    != child.scope_fingerprint
                    or declaration_signatures(manifest.scenario)
                    != (
                        child.workload_fingerprint,
                        child.assertion_spec_fingerprint,
                        child.invariant_spec_fingerprint,
                    )
                ):
                    raise IntelligenceError("intelligence_corrupt")
                paths.append(plan.model_dump(mode="json"))
        return {
            "paths": paths,
            "next_after": rows[limit - 1][0] if len(rows) > limit else None,
        }
