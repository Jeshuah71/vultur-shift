"""Bounded typed scalar experiments in an owned SQLite/ASGI target only.

This demonstrates typed remote-value mechanics, not Flagsmith SDK, identity,
segment or multivariate capability. Unsupported controlled capabilities remain
explicit; installed live integration is unverified and performs no writes.
"""

import asyncio
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID, uuid4

import httpx
from fastapi import FastAPI
from pydantic import Field, model_validator

from app.config import Settings
from app.controlled_safety import ControlledReadProbe
from app.experiment_lab import ControlledExperimentLab
from app.experiment_manifests import IntelligenceError
from app.experiment_models import Digest, evidence_fingerprint
from app.http_assertion_engine import HttpAssertionEngine
from app.recovery_models import MutationIntent, RecoveryExperiment
from app.recovery_state import value_digest
from app.restoration_contracts import (
    RestorationAdapterError,
    RestorationChange,
    RestorationObservation,
)
from app.restoration_service import RestorationService
from app.runner_coordination import RunnerCoordinator
from app.safety_guard import EnvironmentSafetyGuard
from app.safety_models import EnvironmentAuthorization, SafetyDecision
from app.safety_policy import ClassifiedEnvironment, InstanceBinding, SafetyPolicy
from app.scenario_configuration import ScenarioModel
from app.scenario_http import HttpOperation
from app.snapshot_models import ConfigurationSnapshot, FeatureSnapshot, SnapshotValue
from app.snapshot_serialization import serialize_snapshot, snapshot_checksum

MAX_REMOTE_CASES = 8
MAX_REMOTE_SECONDS = 30
REMOTE_FEATURES = {
    "lab_switch": (1003, 2003, "boolean", False),
    "nullable_policy": (1004, 2004, "string", "strict"),
    "credit_limit": (1001, 2001, "integer", 1000),
    "policy_label": (1002, 2002, "string", "strict"),
}


def _kinds(spec):
    return {"string", "null"} if spec[0] == 1004 else {spec[2]}


class RemoteCandidate(ScenarioModel):
    kind: Literal["integer", "string", "boolean", "null"]
    value: int | str | bool | None = Field(repr=False)

    @model_validator(mode="after")
    def validate_scalar(self):
        self.to_snapshot()
        if type(self.value) is str and len(self.value) > 128:
            raise ValueError("Controlled remote string exceeds its bound")
        return self

    def to_snapshot(self):
        return SnapshotValue(kind=self.kind, value=self.value)


class RemoteValueSummary(ScenarioModel):
    kind: Literal["integer", "string", "boolean", "null"]
    fingerprint: Digest


class RemoteCase(ScenarioModel):
    experiment_id: UUID
    feature_id: int
    feature_state_id: int
    requested: RemoteValueSummary
    observed: RemoteValueSummary | None = None
    outcome: Literal["matched", "mismatch", "unresolved"]
    recovery: Literal[
        "verified", "blocked", "manual_required", "incomplete", "not_required"
    ]
    code: Literal["completed", "authorization_denied", "remote_experiment_failed"]


class RemoteConfigReport(ScenarioModel):
    report_id: UUID
    target_id: UUID
    scope_fingerprint: Digest
    feature: Literal["credit_limit", "policy_label", "lab_switch", "nullable_policy"]
    cases: tuple[RemoteCase, ...] = Field(min_length=1, max_length=MAX_REMOTE_CASES)
    mode: Literal["controlled_typed_scalar"] = "controlled_typed_scalar"
    live_integration: Literal["unverified"] = "unverified"
    identity_segment_multivariate: Literal["unsupported_by_controlled_target"] = (
        "unsupported_by_controlled_target"
    )
    limitations: tuple[str, ...] = (
        "Echo-target typed evaluation only; no banking business claim.",
        "No live SDK, identity, segment or multivariate verification.",
    )

    @model_validator(mode="after")
    def validate_identity(self):
        spec = REMOTE_FEATURES[self.feature]
        if (
            self.report_id.int == 0
            or self.target_id.int == 0
            or len({case.experiment_id for case in self.cases}) != len(self.cases)
        ):
            raise ValueError("Invalid remote report identity")
        if any(
            (case.feature_id, case.feature_state_id) != spec[:2]
            or case.requested.kind not in _kinds(spec)
            for case in self.cases
        ):
            raise ValueError("Remote report configuration identity mismatch")
        return self


class RemoteReportDiff(ScenarioModel):
    context_match: bool
    configuration_identity_match: bool
    left_requested: RemoteValueSummary
    right_requested: RemoteValueSummary
    requested_changed: bool
    observed_changed: bool | None
    left_outcome: str
    right_outcome: str
    values: Literal["redacted_type_and_fingerprint"] = "redacted_type_and_fingerprint"


def diff_remote_reports(
    left: RemoteConfigReport,
    right: RemoteConfigReport,
    *,
    left_case: int = 0,
    right_case: int = 0,
):
    left, right = (
        RemoteConfigReport.model_validate(left),
        RemoteConfigReport.model_validate(right),
    )
    if (
        type(left_case) is not int
        or type(right_case) is not int
        or not 0 <= left_case < len(left.cases)
        or not 0 <= right_case < len(right.cases)
    ):
        raise ValueError("Invalid remote case selection")
    before, after = left.cases[left_case], right.cases[right_case]
    return RemoteReportDiff(
        context_match=(left.target_id, left.scope_fingerprint)
        == (right.target_id, right.scope_fingerprint),
        configuration_identity_match=(before.feature_id, before.feature_state_id)
        == (after.feature_id, after.feature_state_id),
        left_requested=before.requested,
        right_requested=after.requested,
        requested_changed=before.requested != after.requested,
        observed_changed=None
        if before.observed is None or after.observed is None
        else before.observed != after.observed,
        left_outcome=before.outcome,
        right_outcome=after.outcome,
    )


class ControlledRemoteAdapter:
    """Fresh reads and genuine typed CAS for one private scalar instance."""

    def __init__(self, lab, identifier, feature):
        self.lab, self.identifier, self.spec = lab, identifier, REMOTE_FEATURES[feature]
        self._scope = lab.scope.model_copy(update={"environment_id": 2})
        self._registry = lab.registry
        self._flags = {self.spec[0]: None}
        with closing(lab.snapshots._connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS controlled_remote_values_v1 "
                "(instance_id TEXT PRIMARY KEY, value BLOB NOT NULL)"
            )
            original = (
                SnapshotValue(kind=self.spec[2], value=self.spec[3])
                .model_dump_json()
                .encode()
            )
            db.execute(
                "INSERT INTO controlled_remote_values_v1 VALUES (?,?)",
                (str(identifier), original),
            )

    def _bind(self, scope, target_id):
        if (
            type(target_id) is not UUID
            or target_id != self.lab.target.id
            or scope.model_dump_json() != self._scope.model_dump_json()
            or self.lab.registry.get(target_id).registration
            != self.lab.target.registration
        ):
            raise RestorationAdapterError("adapter_unavailable")

    @staticmethod
    def _value(db, identifier):
        row = db.execute(
            "SELECT CASE WHEN typeof(value)='blob' AND length(value)<=8192 "
            "THEN value ELSE NULL END FROM controlled_remote_values_v1 "
            "WHERE instance_id=?",
            (str(identifier),),
        ).fetchone()
        if row is None or row[0] is None:
            raise RestorationAdapterError("adapter_unavailable")
        return SnapshotValue.model_validate_json(row[0])

    def read(self, scope, target_id, feature_ids):
        self._bind(scope, target_id)
        if type(feature_ids) is not tuple or feature_ids != (self.spec[0],):
            raise RestorationAdapterError("adapter_unavailable")
        with closing(self.lab.snapshots._connect()) as db:
            value = self._value(db, self.identifier)
        if value.kind not in _kinds(self.spec):
            raise RestorationAdapterError("adapter_unavailable")
        return RestorationObservation(
            scope=self._scope,
            target_id=target_id,
            observed_at=datetime.now(timezone.utc),
            features=(
                FeatureSnapshot(
                    feature_id=self.spec[0],
                    feature_state_id=self.spec[1],
                    enabled=True,
                    remote_value=value,
                ),
            ),
        )

    def compare_and_set(self, scope, target_id, change):
        self._bind(scope, target_id)
        change = RestorationChange.model_validate(change.model_dump(warnings="error"))
        if (
            change.field_name != "remote_value"
            or change.desired_original.kind not in _kinds(self.spec)
        ):
            raise RestorationAdapterError("conditional_write_unsupported")
        if (change.feature_id, change.feature_state_id) != self.spec[:2]:
            raise RestorationAdapterError("configuration_conflict")
        with closing(self.lab.snapshots._connect()) as db, db:
            # Compare, typed update and commit share one SQLite writer lock.
            db.execute("BEGIN IMMEDIATE")
            current = self._value(db, self.identifier)
            if current.model_dump_json() != change.expected_current.model_dump_json():
                raise RestorationAdapterError("configuration_conflict")
            db.execute(
                "UPDATE controlled_remote_values_v1 SET value=? WHERE instance_id=?",
                (
                    change.desired_original.model_dump_json().encode(),
                    str(self.identifier),
                ),
            )


def _summary(value):
    return RemoteValueSummary(
        kind=value.kind, fingerprint=evidence_fingerprint(value.model_dump(mode="json"))
    )


class RemoteConfigService:
    def __init__(self, lab: ControlledExperimentLab):
        self.lab = lab

    async def run(self, feature: str, candidates: tuple[RemoteCandidate, ...]):
        if (
            feature not in REMOTE_FEATURES
            or type(candidates) is not tuple
            or not 1 <= len(candidates) <= MAX_REMOTE_CASES
        ):
            raise IntelligenceError("invalid_remote_candidates")
        candidates = tuple(
            RemoteCandidate.model_validate(candidate) for candidate in candidates
        )
        if any(
            candidate.kind not in _kinds(REMOTE_FEATURES[feature])
            for candidate in candidates
        ) or len({c.model_dump_json() for c in candidates}) != len(candidates):
            raise IntelligenceError("invalid_remote_candidates")
        if not self.lab._busy.acquire(blocking=False):
            raise IntelligenceError("experiment_busy")
        try:
            cases = []
            try:
                async with asyncio.timeout(MAX_REMOTE_SECONDS):
                    for candidate in candidates:
                        case = await self._case(feature, candidate)
                        cases.append(case)
                        if case.recovery != "verified":
                            break
            except TimeoutError:
                raise IntelligenceError("remote_deadline_exceeded") from None
            report = RemoteConfigReport(
                report_id=uuid4(),
                feature=feature,
                cases=tuple(cases),
                target_id=self.lab.target.id,
                scope_fingerprint=evidence_fingerprint(
                    self.lab.scope.model_copy(update={"environment_id": 2}).model_dump(
                        mode="json"
                    )
                ),
            )
            self.lab.intelligence.save_artifact(
                report.report_id, "remote_config", report
            )
            return report
        finally:
            self.lab._busy.release()

    async def _case(self, feature, candidate, *, observer=None):
        identifier = uuid4()
        self.lab.reserve_instance(identifier)
        adapter = ControlledRemoteAdapter(self.lab, identifier, feature)
        scope, target, selected = adapter._scope, self.lab.target.id, (adapter.spec[0],)
        now, revision = datetime.now(timezone.utc), uuid4()
        policy = SafetyPolicy(
            revision=revision,
            instance=InstanceBinding(
                instance_id=scope.instance_id, instance_url=scope.instance_url
            ),
            own_control_project_id=999,
            environments=(ClassifiedEnvironment(scope=scope, role="disposable"),),
            authorizations=(
                EnvironmentAuthorization(
                    scope=scope,
                    target_id=target,
                    policy_revision=revision,
                    issued_at=now,
                    expires_at=now + timedelta(minutes=15),
                ),
            ),
        )
        guard = EnvironmentSafetyGuard(
            policy,
            self.lab.registry,
            evidence_mode="controlled",
            compatibility_probe=ControlledReadProbe(adapter),
        )
        settings = Settings(flagsmith_base_url=scope.instance_url)
        coordinator = RunnerCoordinator(
            self.lab.snapshots, self.lab.journal, self.lab.registry
        )
        recovery, outcome, code, actual = (
            "not_required",
            "unresolved",
            "remote_experiment_failed",
            None,
        )
        may_exist = False

        def authorize():
            decision = guard.check(settings, scope, target)
            if type(decision) is not SafetyDecision or not decision.allowed:
                raise IntelligenceError("authorization_denied")

        def append(kind, **fields):
            history = self.lab.journal.get(
                identifier, expected_scope=scope, expected_target_id=target
            )
            self.lab.journal.append(
                identifier,
                uuid4(),
                kind,
                expected_scope=scope,
                expected_target_id=target,
                expected_last_position=history.view.last_position,
                **fields,
            )

        @contextmanager
        def execution():
            with coordinator._exclusive():
                try:
                    yield
                finally:
                    if may_exist:
                        history = self.lab.journal.get(
                            identifier, expected_scope=scope, expected_target_id=target
                        )
                        if history.view.lifecycle in {"prepared", "running"}:
                            append("recovery_requested")

        application = FastAPI()

        @application.get("/observe")
        def observe():
            value = adapter.read(scope, target, selected).features[0].remote_value
            return {
                "configuration": {
                    "feature_id": adapter.spec[0],
                    "feature_state_id": adapter.spec[1],
                    "kind": value.kind,
                    "value": value.value,
                }
            }

        try:
            with execution():
                authorize()
                started = datetime.now(timezone.utc)
                observed = RestorationObservation.model_validate(
                    adapter.read(scope, target, selected).model_dump(warnings="error")
                )
                completed = datetime.now(timezone.utc)
                if (
                    observed.scope != scope
                    or observed.target_id != target
                    or not started <= observed.observed_at <= completed
                    or tuple(f.feature_id for f in observed.features) != selected
                ):
                    raise IntelligenceError("invalid_remote_observation")
                snapshot = ConfigurationSnapshot(
                    snapshot_id=uuid4(),
                    scope=scope,
                    target_id=target,
                    capture_started_at=started,
                    capture_completed_at=completed,
                    features=observed.features,
                )
                self.lab.snapshots.save(snapshot)
                persisted = self.lab.snapshots.get(
                    snapshot.snapshot_id,
                    expected_scope=scope,
                    expected_target_id=target,
                )
                if serialize_snapshot(snapshot) != serialize_snapshot(persisted):
                    raise IntelligenceError("remote_snapshot_readback_failed")
                snapshot = persisted
                header = RecoveryExperiment(
                    experiment_id=identifier,
                    scope=scope,
                    target_id=target,
                    snapshot_id=snapshot.snapshot_id,
                    snapshot_checksum=snapshot_checksum(serialize_snapshot(snapshot)),
                    created_at=datetime.now(timezone.utc),
                )
                may_exist = True
                self.lab.journal.create(header, uuid4())
                before, desired = (
                    snapshot.features[0].remote_value,
                    candidate.to_snapshot(),
                )
                if observer is not None:
                    # Only trusted internal observers are injected here. Prime
                    # real caches before mutation; declarations grant no access.
                    await observer.prime(adapter)
                if before.model_dump_json() != desired.model_dump_json():
                    operation = uuid4()
                    intent = MutationIntent(
                        operation_id=operation,
                        feature_id=adapter.spec[0],
                        feature_state_id=adapter.spec[1],
                        field_name="remote_value",
                        expected_before_digest=value_digest(before),
                        intended_after_digest=value_digest(desired),
                    )
                    append("mutation_intended", intent=intent)
                    append("mutation_attempted", operation_id=operation)
                    authorize()
                    adapter.compare_and_set(
                        scope,
                        target,
                        RestorationChange(
                            feature_id=adapter.spec[0],
                            feature_state_id=adapter.spec[1],
                            field_name="remote_value",
                            expected_current=before,
                            desired_original=desired,
                        ),
                    )
                if observer is not None:
                    observer.acknowledged()
                    await observer.measure()
                # Separate fresh control read and actual ASGI/HTTP JSON evaluation.
                actual = adapter.read(scope, target, selected).features[0].remote_value
                engine = HttpAssertionEngine(
                    self.lab.registry, transport=httpx.ASGITransport(app=application)
                )
                request = HttpOperation(
                    operation_id="remote-observe",
                    method="GET",
                    path="/observe",
                    expectations={
                        "assertions": [
                            {
                                "kind": "status",
                                "assertion_id": "status",
                                "expected": 200,
                            },
                            {
                                "kind": "json_value",
                                "assertion_id": "feature-id",
                                "path": ("configuration", "feature_id"),
                                "expected": adapter.spec[0],
                            },
                            {
                                "kind": "json_value",
                                "assertion_id": "state-id",
                                "path": ("configuration", "feature_state_id"),
                                "expected": adapter.spec[1],
                            },
                            {
                                "kind": "json_value",
                                "assertion_id": "kind",
                                "path": ("configuration", "kind"),
                                "expected": desired.kind,
                            },
                            {
                                "kind": "json_value",
                                "assertion_id": "value",
                                "path": ("configuration", "value"),
                                "expected": desired.value,
                            },
                        ]
                    },
                )
                result = await engine.execute(
                    request, self.lab.scenarios[0].target, require_json=True
                )
                matched = (
                    actual.model_dump_json() == desired.model_dump_json()
                    and result.result.status == "completed"
                )
                if before.model_dump_json() != desired.model_dump_json():
                    append(
                        "mutation_confirmed" if matched else "mutation_unknown",
                        operation_id=operation,
                        **(
                            {"observed_digest": value_digest(actual)}
                            if matched
                            else {"reason": "outcome_unknown"}
                        ),
                    )
                outcome, code = (
                    ("matched", "completed")
                    if matched
                    else ("mismatch", "remote_experiment_failed")
                )
        except IntelligenceError as error:
            code = (
                "authorization_denied"
                if error.code == "authorization_denied"
                else "remote_experiment_failed"
            )
        except Exception:
            pass
        finally:
            # No lock nesting: F31 acquires its own sidecar after this context.
            if may_exist:
                restoration = RestorationService(
                    self.lab.snapshots,
                    self.lab.journal,
                    self.lab.registry,
                    guard,
                    adapter,
                )
                recovery = restoration.restore(
                    settings, identifier, scope=scope, target_id=target
                ).status
            if observer is not None:
                observer.recovered(recovery)
        return RemoteCase(
            experiment_id=identifier,
            feature_id=adapter.spec[0],
            feature_state_id=adapter.spec[1],
            requested=_summary(candidate.to_snapshot()),
            observed=_summary(actual) if actual else None,
            outcome=outcome,
            recovery=recovery,
            code=code,
        )
