"""Bounded public experiment evidence, excluding private response documents."""

import json
from datetime import timezone
from hashlib import sha256
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, field_validator, model_validator

from app.http_operation_results import (
    RESPONSE_CODES,
    SAFETY_CODES,
    OperationCode,
    OperationStatus,
)
from app.invariant_results import InvariantEvaluationResult
from app.runner_contracts import (
    ApplicationResetOutcome,
    ExecutionOutcome,
    RecoveryOutcome,
    RunnerCode,
)
from app.scenario_assertions import AssertionId
from app.scenario_configuration import ScenarioModel
from app.scenario_identities import EnvironmentEvaluation, EvaluationContext
from app.scenario_invariants import MAX_INVARIANTS
from app.scenario_steps import MAX_HTTP_OPERATIONS, MAX_SCENARIO_STEPS
from app.sequence_generator import MAX_SEQUENCE_LENGTH
from app.state_generator import MAX_FLAG_ID, BooleanStateSpace

MAX_EXPERIMENT_BYTES = 256 * 1024
MAX_CHRONOLOGY_EVENTS = 128
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
StateId = Annotated[str, Field(pattern=r"^state-v1-[0-9a-f]{64}$")]


def evidence_fingerprint(value: object) -> str:
    """Hash canonical internal evidence; hashes are not authentication."""

    encoded = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("utf-8")
    if len(encoded) > MAX_EXPERIMENT_BYTES:
        raise ValueError("Evidence fingerprint input exceeds its budget")
    return sha256(encoded).hexdigest()


class TransitionEvidence(ScenarioModel):
    """An actual attempted directed edge, independent of mathematical plans."""

    step_id: AssertionId
    sequence: int = Field(ge=1, le=MAX_SCENARIO_STEPS)
    operation_id: UUID
    source_state_id: StateId
    target_state_id: StateId
    flag_id: int = Field(gt=0, le=MAX_FLAG_ID)
    previous_value: bool
    new_value: bool
    status: Literal["attempted", "confirmed", "uncertain"]
    observation: Literal["passed", "failed", "unknown"] = "unknown"

    @property
    def edge_id(self) -> str:
        return f"{self.source_state_id}->{self.target_state_id}"

    @model_validator(mode="after")
    def validate_transition(self) -> Self:
        if self.operation_id.int == 0:
            raise ValueError("Mutation identity must not be nil")
        if (
            self.previous_value is self.new_value
            or self.source_state_id == self.target_state_id
        ):
            raise ValueError("Transition must change one Boolean value")
        if self.status != "confirmed" and self.observation != "unknown":
            raise ValueError(
                "Unconfirmed transitions cannot claim experimental outcomes"
            )
        return self


class HttpEvidence(ScenarioModel):
    """HTTP classifications and failed IDs only; no expected/actual values."""

    operation_id: AssertionId
    sequence: int = Field(ge=1, le=MAX_SCENARIO_STEPS)
    status: OperationStatus
    code: OperationCode
    request_outcome: Literal["not_sent", "response_received", "unknown"]
    status_code: int | None = Field(default=None, ge=100, le=599)
    duration_seconds: float = Field(ge=0, allow_inf_nan=False)
    failed_assertion_ids: tuple[AssertionId, ...] = Field(default=(), max_length=32)

    @model_validator(mode="after")
    def validate_summary(self) -> Self:
        if self.code in SAFETY_CODES:
            required_status = "safety_rejected"
        elif self.code in RESPONSE_CODES:
            required_status = "invalid_response"
        else:
            required_status = {
                "completed": "completed",
                "assertions_failed": "assertion_failed",
                "request_timeout": "timeout",
                "transport_error": "transport_error",
            }[self.code]
        if self.status != required_status:
            raise ValueError("HTTP classification contradicts its code")
        if self.status == "safety_rejected":
            if self.request_outcome != "not_sent" or self.status_code is not None:
                raise ValueError("Safety rejection must precede dispatch")
        elif self.status in {"timeout", "transport_error"}:
            if self.request_outcome != "unknown":
                raise ValueError("Transport failure must retain uncertain outcome")
        elif self.request_outcome != "response_received" or self.status_code is None:
            raise ValueError("Response classification requires HTTP response evidence")
        if len(set(self.failed_assertion_ids)) != len(self.failed_assertion_ids):
            raise ValueError("Failed assertion IDs must be unique")
        if self.status == "completed" and self.failed_assertion_ids:
            raise ValueError("Completed HTTP evidence cannot contain failed assertions")
        if self.status == "assertion_failed" and not self.failed_assertion_ids:
            raise ValueError("Assertion failure requires failed IDs")
        if self.status != "assertion_failed" and self.failed_assertion_ids:
            raise ValueError("Unevaluated HTTP response cannot contain failed IDs")
        return self


class ChronologyEvent(ScenarioModel):
    """Ordered monotonic elapsed time; wall timestamps do not establish order."""

    sequence: int = Field(ge=1, le=MAX_CHRONOLOGY_EVENTS)
    kind: Literal[
        "run_started",
        "snapshot_saved",
        "journal_prepared",
        "baseline_verified",
        "transition_started",
        "transition_attempted",
        "transition_confirmed",
        "transition_uncertain",
        "http_completed",
        "http_failed",
        "invariants_evaluated",
        "execution_failed",
        "execution_cancelled",
        "recovery_requested",
        "restoration_completed",
        "run_finished",
    ]
    step_id: AssertionId | None = None
    elapsed_seconds: float = Field(ge=0, allow_inf_nan=False)


class ExperimentRecord(ScenarioModel):
    """Immutable safe evidence for persistence, comparison and coverage."""

    schema_version: Literal["experiment-v1"] = "experiment-v1"
    experiment_id: UUID
    declaration_fingerprint: Digest | None = None
    source_experiment_id: UUID | None = None
    purpose: Literal["original", "replay", "minimization", "path_validation"] = (
        "original"
    )
    scenario_id: AssertionId
    target_id: UUID
    scope_fingerprint: Digest
    mode: Literal["controlled"] = "controlled"
    cohort: EvaluationContext = Field(default_factory=EnvironmentEvaluation)
    identity_fingerprint: Digest | None = None
    live_integration: Literal["unverified"] = "unverified"
    started_at: AwareDatetime
    completed_at: AwareDatetime
    flag_ids: tuple[int, ...] = Field(min_length=1, max_length=10)
    initial_state_id: StateId
    final_state_id: StateId | None = None
    baseline_verified: bool = False
    baseline_fingerprint: Digest | None = None
    workload_fingerprint: Digest
    assertion_spec_fingerprint: Digest
    invariant_spec_fingerprint: Digest
    workload_completed: bool = False
    program_completed: bool = False
    final_configuration_verified: bool = False
    final_business_fingerprint: Digest | None = None
    execution: ExecutionOutcome
    code: RunnerCode
    recovery: RecoveryOutcome
    application_reset: ApplicationResetOutcome = "not_performed"
    transitions: tuple[TransitionEvidence, ...] = Field(
        default=(), max_length=MAX_SEQUENCE_LENGTH
    )
    http_results: tuple[HttpEvidence, ...] = Field(
        default=(), max_length=MAX_HTTP_OPERATIONS
    )
    invariants: tuple[InvariantEvaluationResult, ...] = Field(
        default=(), max_length=MAX_INVARIANTS
    )
    chronology: tuple[ChronologyEvent, ...] = Field(
        default=(), max_length=MAX_CHRONOLOGY_EVENTS
    )

    @field_validator("started_at", "completed_at")
    @classmethod
    def utc(cls, value):
        return value.astimezone(timezone.utc)

    @field_validator("flag_ids")
    @classmethod
    def canonical_flags(cls, value):
        return BooleanStateSpace(value).flag_ids

    @model_validator(mode="after")
    def validate_record(self) -> Self:
        paired = {
            "completed": "completed",
            "unknown": "outcome_unknown",
            "cancelled": "cancelled",
        }
        if self.execution in paired and self.code != paired[self.execution]:
            raise ValueError("Experiment outcome and code disagree")
        if self.execution not in paired and self.code in paired.values():
            raise ValueError("Failed experiment requires a failure code")
        if (self.purpose == "original") != (self.source_experiment_id is None):
            raise ValueError("Invalid experiment provenance")
        if self.source_experiment_id is not None and (
            self.source_experiment_id.int == 0
            or self.source_experiment_id == self.experiment_id
        ):
            raise ValueError("Invalid experiment provenance")
        if (self.cohort.kind == "identity") != (self.identity_fingerprint is not None):
            raise ValueError(
                "Identity context requires its captured definition fingerprint"
            )
        if self.experiment_id.int == 0 or self.target_id.int == 0:
            raise ValueError("Experiment identities must not be nil")
        if self.completed_at < self.started_at:
            raise ValueError("Experiment timestamps are reversed")
        if self.baseline_verified != (self.baseline_fingerprint is not None):
            raise ValueError("Verified baseline requires its fingerprint")
        if self.final_configuration_verified and self.final_state_id is None:
            raise ValueError("Verified final configuration requires its state ID")
        ids = [item.step_id for item in self.transitions] + [
            item.operation_id for item in self.http_results
        ]
        positions = [item.sequence for item in self.transitions] + [
            item.sequence for item in self.http_results
        ]
        if len(set(ids)) != len(ids) or len(set(positions)) != len(positions):
            raise ValueError("Program evidence references must be unique")
        if len({item.operation_id for item in self.transitions}) != len(
            self.transitions
        ):
            raise ValueError("Mutation identities must be unique")
        if len({item.invariant_id for item in self.invariants}) != len(self.invariants):
            raise ValueError("Invariant identities must be unique")
        if any(item.evaluation != self.cohort for item in self.invariants):
            raise ValueError("Invariant evidence belongs to another cohort")
        if any(item.flag_id not in self.flag_ids for item in self.transitions):
            raise ValueError("Transition references an unselected flag")
        if tuple(item.sequence for item in self.transitions) != tuple(
            sorted(item.sequence for item in self.transitions)
        ):
            raise ValueError("Transition chronology must preserve program order")
        if tuple(item.sequence for item in self.chronology) != tuple(
            range(1, len(self.chronology) + 1)
        ):
            raise ValueError("Chronology positions must be contiguous")
        if any(
            a.elapsed_seconds > b.elapsed_seconds
            for a, b in zip(self.chronology, self.chronology[1:])
        ):
            raise ValueError("Elapsed chronology must be monotonic")
        if self.execution == "completed" and (
            self.code != "completed"
            or self.application_reset != "verified"
            or not self.baseline_verified
            or not self.program_completed
            or not self.workload_completed
            or not self.final_configuration_verified
            or self.final_business_fingerprint is None
            or not self.http_results
            or any(item.status != "confirmed" for item in self.transitions)
            or any(item.status != "completed" for item in self.http_results)
            or any(item.outcome != "passed" for item in self.invariants)
        ):
            raise ValueError("Completed execution contradicts its evidence")
        if len(self.model_dump_json().encode("utf-8")) > MAX_EXPERIMENT_BYTES:
            raise ValueError("Experiment evidence exceeds its byte budget")
        return self
