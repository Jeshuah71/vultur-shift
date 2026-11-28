"""Verified controlled replay and bounded dependency-preserving delta reduction."""

import asyncio
import math
from time import monotonic
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from app.experiment_history import ExperimentHistoryError
from app.experiment_lab import ControlledExperimentLab, ExperimentLabError
from app.experiment_manifests import IntelligenceError
from app.experiment_models import Digest, evidence_fingerprint
from app.failure_fingerprints import fingerprint_experiment
from app.scenario_configuration import ScenarioModel
from app.scenario_http import HttpOperation
from app.scenario_validation import validate_scenario

MAX_REDUCTION_ATTEMPTS = 16
MAX_REDUCTION_SECONDS = 60
MAX_CANDIDATE_CHECKS = 64


def declaration_signatures(scenario):
    operations = [
        step for step in scenario.program.steps if isinstance(step, HttpOperation)
    ]
    return (
        evidence_fingerprint(
            [
                op.model_dump(
                    mode="json", include={"method", "path", "body_fields", "evaluation"}
                )
                for op in operations
            ]
        ),
        evidence_fingerprint(
            [op.expectations.model_dump(mode="json") for op in operations]
        ),
        evidence_fingerprint(
            [rule.model_dump(mode="json") for rule in scenario.invariants]
        ),
    )


class ReplayReport(ScenarioModel):
    replay_id: UUID
    source_experiment_id: UUID
    replay_experiment_id: UUID
    status: Literal["reproduced", "not_reproduced", "unresolved", "matched_success"]
    original_fingerprint: Digest | None
    replay_fingerprint: Digest | None
    baseline_match: bool
    configuration_match: bool
    workload_match: bool
    recovery_verified: bool
    mode: Literal["controlled"] = "controlled"


class ReductionAttempt(ScenarioModel):
    candidate_fingerprint: Digest
    retained_step_count: int = Field(ge=0, le=42)
    experiment_id: UUID | None = None
    outcome: Literal["reproduced", "non_reproduced", "unresolved", "invalid"]

    @model_validator(mode="after")
    def valid_execution_size(self):
        if self.retained_step_count == 0 and self.outcome != "invalid":
            raise ValueError("Empty candidates cannot execute")
        return self


class MinimizationReport(ScenarioModel):
    minimization_id: UUID
    source_experiment_id: UUID
    best_experiment_id: UUID
    status: Literal["reproduced", "non_reproduced", "unresolved"]
    failure_fingerprint: Digest
    original_step_count: int = Field(ge=1, le=42)
    reduced_step_count: int = Field(ge=1, le=42)
    retained_step_ids: tuple[str, ...] = Field(max_length=42)
    attempts: tuple[ReductionAttempt, ...] = Field(max_length=MAX_CANDIDATE_CHECKS)
    execution_attempts: int = Field(ge=0, le=MAX_REDUCTION_ATTEMPTS)
    elapsed_seconds: float = Field(ge=0, allow_inf_nan=False)
    budget_exhausted: bool
    minimality: Literal["observed_reduction_not_global_minimum"] = (
        "observed_reduction_not_global_minimum"
    )


def _step_id(step):
    return step.operation_id if isinstance(step, HttpOperation) else step.step_id


class FaultIntelligenceService:
    def __init__(self, lab: ControlledExperimentLab):
        if type(lab) is not ControlledExperimentLab:
            raise IntelligenceError("invalid_controlled_lab")
        self.lab = lab

    def verify_child(self, child, scenario, parent_id, purpose, expected_id=None):
        persisted = self.lab.history.get(child.experiment_id)
        manifest = self.lab.intelligence.get_manifest(child.experiment_id)
        expected = evidence_fingerprint(scenario.model_dump(mode="json"))
        if (
            child.experiment_id == parent_id
            or (expected_id is not None and child.experiment_id != expected_id)
            or child.model_dump_json() != persisted.model_dump_json()
            or child.source_experiment_id != parent_id
            or child.purpose != purpose
            or manifest.source_experiment_id != parent_id
            or manifest.purpose != purpose
            or manifest.scope != self.lab.scope
            or manifest.fingerprint != expected
            or child.declaration_fingerprint != expected
        ):
            raise IntelligenceError("derived_execution_evidence_mismatch")
        return persisted

    def source(self, identifier: UUID):
        record = self.lab.history.get(identifier)
        manifest = self.lab.intelligence.get_manifest(identifier)
        if (
            record.declaration_fingerprint != manifest.fingerprint
            or record.source_experiment_id != manifest.source_experiment_id
            or record.purpose != manifest.purpose
            or record.scope_fingerprint
            != evidence_fingerprint(manifest.scope.model_dump(mode="json"))
            or manifest.scope != self.lab.scope
            or record.target_id != self.lab.target.id
            or record.scenario_id != manifest.scenario.scenario_id
            or record.initial_state_id
            != manifest.scenario.baseline.configuration.to_state().state_id
            or manifest.scenario.baseline.fixture_id != "bank-v1"
            or record.cohort.kind != "environment"
            or declaration_signatures(manifest.scenario)
            != (
                record.workload_fingerprint,
                record.assertion_spec_fingerprint,
                record.invariant_spec_fingerprint,
            )
        ):
            raise IntelligenceError("replay_context_mismatch")
        validate_scenario(manifest.scenario, self.lab.registry)
        # Do not implicitly retry uncertain external effects or dirty reservations.
        if not record.baseline_verified or record.recovery != "verified":
            raise IntelligenceError("source_not_replayable")
        return record, manifest

    async def replay(self, identifier: UUID) -> ReplayReport:
        source, manifest = self.source(identifier)
        child = await self.lab.run_declaration(
            manifest.scenario, source_experiment_id=identifier, purpose="replay"
        )
        child = self.verify_child(child, manifest.scenario, identifier, "replay")
        original, current = (
            fingerprint_experiment(source),
            fingerprint_experiment(child),
        )
        baseline = (
            child.baseline_verified
            and child.baseline_fingerprint == source.baseline_fingerprint
        )
        configuration = (
            child.initial_state_id == source.initial_state_id
            and child.final_configuration_verified
            and child.final_state_id == source.final_state_id
        )
        workload = (
            child.workload_completed
            and child.program_completed
            and declaration_signatures(manifest.scenario)
            == (
                child.workload_fingerprint,
                child.assertion_spec_fingerprint,
                child.invariant_spec_fingerprint,
            )
        )
        comparable = (
            baseline and configuration and workload and child.recovery == "verified"
        )
        if (
            not comparable
            or original.category in {"uncertain", "unevaluable", "mixed"}
            or current.category in {"uncertain", "unevaluable", "mixed"}
        ):
            status = "unresolved"
        elif original.fingerprint is None and current.fingerprint is None:
            status = "matched_success"
        elif original.fingerprint == current.fingerprint:
            status = "reproduced"
        else:
            status = "not_reproduced"
        report = ReplayReport(
            replay_id=uuid4(),
            source_experiment_id=identifier,
            replay_experiment_id=child.experiment_id,
            status=status,
            original_fingerprint=original.fingerprint,
            replay_fingerprint=current.fingerprint,
            baseline_match=baseline,
            configuration_match=configuration,
            workload_match=workload,
            recovery_verified=child.recovery == "verified",
        )
        self.lab.intelligence.save_artifact(report.replay_id, "replay", report)
        return report

    async def minimize(
        self, identifier: UUID, *, max_attempts: int = 12, max_seconds: int = 30
    ) -> MinimizationReport:
        if (
            type(max_attempts) is not int
            or not 1 <= max_attempts <= MAX_REDUCTION_ATTEMPTS
            or type(max_seconds) is not int
            or not 1 <= max_seconds <= MAX_REDUCTION_SECONDS
        ):
            raise IntelligenceError("invalid_reduction_budget")
        source, manifest = self.source(identifier)
        signature = fingerprint_experiment(source)
        if signature.category != "failure" or signature.fingerprint is None:
            raise IntelligenceError("source_has_no_reproducible_failure")
        # Invariant references are hard dependencies. Other removals are checked
        # by the same F13 semantic validator before any candidate executes.
        required = set()
        for rule in manifest.scenario.invariants:
            for name in (
                "observation_operation_id",
                "first_operation_id",
                "before_retry_observation_id",
                "retry_operation_id",
                "after_retry_observation_id",
            ):
                value = getattr(rule, name, None)
                if value is not None:
                    required.add(value)
        # Unreferenced setup/workload operations may also be removed. A genuine
        # reduction must reproduce the SAME normalized failure, not merely fail
        # differently. F13 dependencies and fresh reset are rechecked each time.
        best = manifest.scenario
        best_id, attempts, executions = identifier, [], 0
        started, granularity, exhausted, unresolved = monotonic(), 2, False, False
        while True:
            removable = [
                step for step in best.program.steps if _step_id(step) not in required
            ]
            if not removable:
                break
            width = max(1, math.ceil(len(removable) / granularity))
            reduced = False
            for offset in range(0, len(removable), width):
                remaining = max_seconds - (monotonic() - started)
                if (
                    executions >= max_attempts
                    or len(attempts) >= MAX_CANDIDATE_CHECKS
                    or remaining <= 0
                ):
                    exhausted = True
                    break
                excluded = {
                    _step_id(step) for step in removable[offset : offset + width]
                }
                steps = tuple(
                    step
                    for step in best.program.steps
                    if _step_id(step) not in excluded
                )
                candidate = best.model_copy(
                    update={"program": best.program.model_copy(update={"steps": steps})}
                )
                fingerprint = evidence_fingerprint(candidate.model_dump(mode="json"))
                try:
                    candidate = validate_scenario(candidate, self.lab.registry).scenario
                except Exception:
                    attempts.append(
                        ReductionAttempt(
                            candidate_fingerprint=fingerprint,
                            retained_step_count=len(steps),
                            outcome="invalid",
                        )
                    )
                    continue
                child_id = uuid4()
                executions += 1
                try:
                    async with asyncio.timeout(remaining):
                        child = await self.lab.run_declaration(
                            candidate,
                            source_experiment_id=identifier,
                            purpose="minimization",
                            experiment_id=child_id,
                        )
                        child = self.verify_child(
                            child, candidate, identifier, "minimization", child_id
                        )
                except TimeoutError:
                    attempts.append(
                        ReductionAttempt(
                            candidate_fingerprint=fingerprint,
                            retained_step_count=len(steps),
                            experiment_id=child_id,
                            outcome="unresolved",
                        )
                    )
                    exhausted, unresolved = True, True
                    break
                except (ExperimentLabError, ExperimentHistoryError, IntelligenceError):
                    attempts.append(
                        ReductionAttempt(
                            candidate_fingerprint=fingerprint,
                            retained_step_count=len(steps),
                            outcome="unresolved",
                        )
                    )
                    exhausted, unresolved = True, True
                    break
                baseline_match = (
                    child.baseline_verified
                    and child.baseline_fingerprint == source.baseline_fingerprint
                )
                same_failure = (
                    fingerprint_experiment(child).fingerprint == signature.fingerprint
                )
                if (
                    child.recovery != "verified"
                    or not baseline_match
                    or not child.program_completed
                    or not child.workload_completed
                ):
                    outcome = "unresolved"
                    unresolved = True
                else:
                    outcome = "reproduced" if same_failure else "non_reproduced"
                attempts.append(
                    ReductionAttempt(
                        candidate_fingerprint=fingerprint,
                        retained_step_count=len(steps),
                        experiment_id=child_id,
                        outcome=outcome,
                    )
                )
                if unresolved:
                    break
                if outcome == "reproduced":
                    best, best_id, reduced = candidate, child_id, True
                    granularity = max(2, granularity - 1)
                    break
            if exhausted or unresolved:
                break
            if reduced:
                continue
            if granularity >= len(removable):
                break
            granularity = min(len(removable), granularity * 2)
        report = MinimizationReport(
            minimization_id=uuid4(),
            source_experiment_id=identifier,
            best_experiment_id=best_id,
            status=(
                "unresolved"
                if unresolved or (exhausted and best_id == identifier)
                else "reproduced"
                if best_id != identifier
                else "non_reproduced"
            ),
            failure_fingerprint=signature.fingerprint,
            original_step_count=len(manifest.scenario.program.steps),
            reduced_step_count=len(best.program.steps),
            retained_step_ids=tuple(_step_id(s) for s in best.program.steps),
            attempts=tuple(attempts),
            execution_attempts=executions,
            elapsed_seconds=monotonic() - started,
            budget_exhausted=exhausted,
        )
        self.lab.intelligence.save_artifact(
            report.minimization_id, "minimization", report
        )
        return report
