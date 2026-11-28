"""Bounded immutable experiment history sharing the trusted recovery database."""

import json
from contextlib import closing
from hashlib import sha256
from hmac import compare_digest
from uuid import UUID

from pydantic import Field

from app.experiment_comparison import ComparisonResult, compare_experiments
from app.experiment_models import MAX_EXPERIMENT_BYTES, ExperimentRecord
from app.scenario_configuration import ScenarioModel
from app.snapshot_store import SnapshotStore

MAX_EXPERIMENTS = 1024
MAX_COMPARISONS = 1024
MAX_HISTORY_PAGE = 50


class ExperimentHistoryError(Exception):
    """A closed error vocabulary; no paths, SQL, payloads or raw exceptions."""

    def __init__(self, code: str):
        allowed = {
            "invalid_history_dependencies",
            "history_unavailable",
            "invalid_experiment_record",
            "invalid_history_selector",
            "experiment_not_found",
            "comparison_not_found",
            "history_corrupt",
            "history_conflict",
            "history_capacity_exceeded",
            "invalid_comparison_record",
        }
        self.code = code if code in allowed else "history_unavailable"
        super().__init__(self.code)


class ExperimentPage(ScenarioModel):
    records: tuple[ExperimentRecord, ...] = Field(max_length=MAX_HISTORY_PAGE)
    next_after: UUID | None = None
    ordering: str = "experiment_uuid_ascending"


def _encode(record: ExperimentRecord | ComparisonResult, *, exclude=None) -> bytes:
    payload = json.dumps(
        record.model_dump(mode="json", exclude=exclude),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).encode("utf-8")
    if not 1 <= len(payload) <= MAX_EXPERIMENT_BYTES:
        raise ValueError("History record exceeds its byte budget")
    return payload


class ExperimentHistoryStore:
    def __init__(self, snapshots: SnapshotStore):
        if type(snapshots) is not SnapshotStore:
            raise ExperimentHistoryError("invalid_history_dependencies")
        self._snapshots = snapshots
        try:
            with closing(snapshots._connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                for table in ("experiment_results_v1", "experiment_comparisons_v1"):
                    # Names are fixed application constants, never caller input.
                    db.execute(
                        f"CREATE TABLE IF NOT EXISTS {table} ("
                        "record_id TEXT PRIMARY KEY NOT NULL, payload BLOB NOT NULL, "
                        "checksum TEXT NOT NULL, CHECK(typeof(payload)='blob' AND "
                        "length(payload) BETWEEN 1 AND 262144), "
                        "CHECK(length(checksum)=64))"
                    )
                    for action in ("UPDATE", "DELETE"):
                        db.execute(
                            f"CREATE TRIGGER IF NOT EXISTS {table}_no_{action.lower()} "
                            f"BEFORE {action} ON {table} "
                            "BEGIN SELECT RAISE(ABORT, 'immutable_history'); END"
                        )
                    db.execute(
                        f"CREATE TRIGGER IF NOT EXISTS {table}_no_replace "
                        f"BEFORE INSERT ON {table} WHEN EXISTS(SELECT 1 FROM {table} "
                        "WHERE record_id=NEW.record_id) "
                        "BEGIN SELECT RAISE(ABORT, 'immutable_history'); END"
                    )
        except Exception:
            raise ExperimentHistoryError("history_unavailable") from None

    @staticmethod
    def _identifier(identifier: UUID):
        if type(identifier) is not UUID or identifier.int == 0:
            raise ExperimentHistoryError("invalid_history_selector")

    @staticmethod
    def _row(db, table, identifier):
        return db.execute(
            "SELECT CASE WHEN typeof(payload)='blob' "
            "AND length(payload) BETWEEN 1 AND ? THEN payload ELSE NULL END, "
            "CASE WHEN typeof(checksum)='text' AND length(checksum)=64 "
            f"THEN checksum ELSE NULL END FROM {table} WHERE record_id=?",
            (MAX_EXPERIMENT_BYTES, str(identifier)),
        ).fetchone()

    @staticmethod
    def _decode(row, model, identifier):
        try:
            if row is None or type(row[0]) is not bytes or type(row[1]) is not str:
                raise ValueError("Missing bounded content")
            if not compare_digest(sha256(row[0]).hexdigest(), row[1]):
                raise ValueError("Checksum mismatch")
            record = model.model_validate_json(row[0])
            key = (
                record.experiment_id
                if model is ExperimentRecord
                else record.comparison_id
            )
            # The accepted pre-replay v1 format lacked these optional fields.
            # Preserve its canonical bytes and defaults; never rewrite history
            # or treat a missing private declaration as permission to replay.
            missing = set()
            if model is ExperimentRecord:
                supplied = json.loads(row[0])
                missing = {
                    "declaration_fingerprint",
                    "source_experiment_id",
                    "purpose",
                } - set(supplied)
            if key != identifier or _encode(record, exclude=missing) != row[0]:
                raise ValueError("Noncanonical or misbound record")
            return record
        except Exception:
            raise ExperimentHistoryError("history_corrupt") from None

    def _save(self, record, table, identifier, capacity, *, validate_comparison=False):
        payload = _encode(record)
        try:
            with closing(self._snapshots._connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                if validate_comparison:
                    left = self._decode(
                        self._row(db, "experiment_results_v1", record.left_id),
                        ExperimentRecord,
                        record.left_id,
                    )
                    right = self._decode(
                        self._row(db, "experiment_results_v1", record.right_id),
                        ExperimentRecord,
                        record.right_id,
                    )
                    if _encode(compare_experiments(left, right)) != payload:
                        raise ExperimentHistoryError("invalid_comparison_record")
                existing = self._row(db, table, identifier)
                if existing is not None:
                    if existing != (payload, sha256(payload).hexdigest()):
                        model = (
                            ExperimentRecord
                            if table == "experiment_results_v1"
                            else ComparisonResult
                        )
                        prior = self._decode(existing, model, identifier)
                        if _encode(prior) != payload:
                            raise ExperimentHistoryError("history_conflict")
                    return identifier
                if (
                    db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                    >= capacity
                ):
                    raise ExperimentHistoryError("history_capacity_exceeded")
                db.execute(
                    f"INSERT INTO {table} VALUES (?,?,?)",
                    (str(identifier), payload, sha256(payload).hexdigest()),
                )
        except ExperimentHistoryError:
            raise
        except Exception:
            raise ExperimentHistoryError("history_unavailable") from None
        return identifier

    def save(self, record: ExperimentRecord) -> UUID:
        try:
            validated = ExperimentRecord.model_validate(record)
            _encode(validated)
        except Exception:
            raise ExperimentHistoryError("invalid_experiment_record") from None
        return self._save(
            validated, "experiment_results_v1", validated.experiment_id, MAX_EXPERIMENTS
        )

    def get(self, experiment_id: UUID) -> ExperimentRecord:
        self._identifier(experiment_id)
        try:
            with closing(self._snapshots._connect()) as db:
                row = self._row(db, "experiment_results_v1", experiment_id)
            if row is None:
                raise ExperimentHistoryError("experiment_not_found")
            return self._decode(row, ExperimentRecord, experiment_id)
        except ExperimentHistoryError:
            raise
        except Exception:
            raise ExperimentHistoryError("history_unavailable") from None

    def list(self, *, limit: int = 20, after: UUID | None = None) -> ExperimentPage:
        if type(limit) is not int or not 1 <= limit <= MAX_HISTORY_PAGE:
            raise ExperimentHistoryError("invalid_history_selector")
        if after is not None:
            self._identifier(after)
        try:
            with closing(self._snapshots._connect()) as db, db:
                db.execute("BEGIN")
                identifiers = db.execute(
                    "SELECT record_id FROM experiment_results_v1 WHERE record_id>? "
                    "ORDER BY record_id LIMIT ?",
                    (str(after) if after else "", limit + 1),
                ).fetchall()
                selected = tuple(UUID(row[0]) for row in identifiers[:limit])
                records = tuple(
                    self._decode(
                        self._row(db, "experiment_results_v1", identifier),
                        ExperimentRecord,
                        identifier,
                    )
                    for identifier in selected
                )
            return ExperimentPage(
                records=records,
                next_after=selected[-1] if len(identifiers) > limit else None,
            )
        except ExperimentHistoryError:
            raise
        except Exception:
            raise ExperimentHistoryError("history_unavailable") from None

    def save_comparison(self, result: ComparisonResult) -> UUID:
        try:
            validated = ComparisonResult.model_validate(result)
            self._identifier(validated.comparison_id)
        except Exception:
            raise ExperimentHistoryError("invalid_comparison_record") from None
        return self._save(
            validated,
            "experiment_comparisons_v1",
            validated.comparison_id,
            MAX_COMPARISONS,
            validate_comparison=True,
        )

    def get_comparison(self, comparison_id: UUID) -> ComparisonResult:
        self._identifier(comparison_id)
        try:
            with closing(self._snapshots._connect()) as db, db:
                db.execute("BEGIN")
                row = self._row(db, "experiment_comparisons_v1", comparison_id)
                if row is None:
                    raise ExperimentHistoryError("comparison_not_found")
                result = self._decode(row, ComparisonResult, comparison_id)
                left = self._decode(
                    self._row(db, "experiment_results_v1", result.left_id),
                    ExperimentRecord,
                    result.left_id,
                )
                right = self._decode(
                    self._row(db, "experiment_results_v1", result.right_id),
                    ExperimentRecord,
                    result.right_id,
                )
                if _encode(compare_experiments(left, right)) != _encode(result):
                    raise ExperimentHistoryError("history_corrupt")
                return result
        except ExperimentHistoryError:
            raise
        except Exception:
            raise ExperimentHistoryError("history_unavailable") from None


# Checksums and SQL guards protect application integrity, not malicious database
# owners. Records contain safe summaries and one-way fingerprints, not raw bodies,
# expected assertion values, credentials, headers or recovery snapshot values.
