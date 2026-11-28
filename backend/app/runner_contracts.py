"""Internal controlled-runner contracts; no execution or authorization."""

from typing import Literal, Protocol, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from app.http_operation_results import HttpOperationResult
from app.invariant_results import InvariantEvaluationResult
from app.restoration_contracts import RestorationAdapter
from app.safety_models import EnvironmentScope
from app.scenario_assertions import AssertionId
from app.scenario_baseline import ScenarioBaseline, ScenarioTarget
from app.scenario_configuration import BooleanChange, ScenarioModel
from app.scenario_identities import EnvironmentEvaluation
from app.scenario_invariants import MAX_INVARIANTS
from app.scenario_models import ScenarioDefinition
from app.scenario_steps import MAX_HTTP_OPERATIONS
from app.state_generator import MAX_FLAG_ID

RunnerCode = Literal[
    "completed",
    "invalid_scenario",
    "unsupported_context",
    "target_untrusted",
    "authorization_denied",
    "runner_busy",
    "resource_limit",
    "snapshot_failed",
    "journal_failed",
    "baseline_failed",
    "configuration_conflict",
    "conditional_write_unsupported",
    "observation_failed",
    "http_failed",
    "invariant_failed",
    "outcome_unknown",
    "cancelled",
    "internal_error",
]

ExecutionOutcome = Literal[
    "completed",
    "failed",
    "blocked",
    "unknown",
    "cancelled",
]

RecoveryOutcome = Literal[
    "not_required",
    "pending",
    "verified",
    "blocked",
    "manual_required",
    "incomplete",
]

ApplicationResetOutcome = Literal[
    "not_performed",
    "verified",
    "failed",
    "unknown",
]


class RunnerContext(ScenarioModel):
    """Bind an internal execution request to its exact scenario and scope."""

    experiment_id: UUID
    scope: EnvironmentScope = Field(repr=False)
    scenario: ScenarioDefinition = Field(repr=False)

    @field_validator("experiment_id")
    @classmethod
    def require_experiment_id(cls, value: UUID) -> UUID:
        if value.int == 0:
            raise ValueError("Experiment identifier must not be nil")
        return value

    @field_validator("scope")
    @classmethod
    def revalidate_scope(cls, value: EnvironmentScope) -> EnvironmentScope:
        # Older models do not necessarily revalidate existing instances.
        # Reconstruct the nested model rather than trusting model_copy().
        scope = EnvironmentScope.model_validate(value.model_dump())
        if scope.instance_id.int == 0:
            raise ValueError("Instance identifier must not be nil")
        return scope

    @model_validator(mode="after")
    def require_supported_context(self) -> Self:
        if not self.scenario.baseline.configuration.assignments:
            raise ValueError("Controlled execution requires selected flags")

        contexts = [
            rule.evaluation for rule in self.scenario.invariants
        ]
        for step in self.scenario.program.steps:
            context = getattr(step, "evaluation", None)
            if context is not None:
                contexts.append(context)

        if any(
            not isinstance(context, EnvironmentEvaluation)
            for context in contexts
        ):
            raise ValueError("Controlled runner supports environment context only")
        return self

    # A valid context is data, not permission. The runner must still perform
    # full F13 validation against the current registry and fresh F29 checks.


class RunnerChange(ScenarioModel):
    """Reuse the declared Boolean change and bind its upstream state ID."""

    change: BooleanChange
    feature_state_id: int = Field(gt=0, le=MAX_FLAG_ID)

    # BooleanChange already rejects coercion and no-op transitions.
    # The adapter must verify BOTH identifiers against its trusted mapping.


class ResetAcknowledgment(ScenarioModel):
    """Describe dispatch evidence, not verified application reset."""

    outcome: Literal["acknowledged", "rejected", "unknown"]

    # An acknowledgment is not proof that the baseline is correct.
    # Only a subsequent independent observation can establish verification.
    # Unknown includes a reset that took effect before its response was lost.


class ControlledConfigurationAdapter(RestorationAdapter, Protocol):
    """Provide forward writes and the existing unchanged F31 contract."""

    def apply_change(
        self,
        scope: EnvironmentScope,
        target_id: UUID,
        change: RunnerChange,
    ) -> None:
        """Atomically compare previous_value and assign new_value.

        The identifier checks, expected-value comparison, update and any
        writer-initialization side effect must share one atomic boundary.

        Raise RestorationAdapterError("configuration_conflict") on mismatch,
        or "conditional_write_unsupported" if atomicity cannot be supplied.
        Other uncertain failures use "outcome_unknown".

        A successful return is acknowledgment only. Independently read the
        control state AND application-effective flags before confirmation.
        """
        ...

    # Inherited read()/compare_and_set() remain the exact F31 interface.
    # GET followed by PATCH/POST does not implement atomic compare-and-set.
    # Every method must enforce trusted scope/target binding.
    #
    # The runner owns authorization, locking, snapshot persistence and
    # write-ahead journaling; dependency injection must not bypass them.


class ControlledApplicationAdapter(Protocol):
    """Declare the isolated application's explicit reset boundary."""

    async def reset(
        self,
        target: ScenarioTarget,
        baseline: ScenarioBaseline,
    ) -> ResetAcknowledgment:
        """Reset only the trusted isolated target, using bounded operations.

        Revalidate current registry binding before dispatch. Do not accept
        arbitrary URLs, redirects, proxies or executable reset instructions.

        Bank reset also resets mock flags. The runner must establish durable
        protection for those configuration effects BEFORE calling this method.
        Do not automatically retry an uncertain reset.
        """
        ...


class RunnerResult(ScenarioModel):
    """Internal bounded summary with independent execution/recovery outcomes."""

    experiment_id: UUID
    target_id: UUID
    scenario_id: AssertionId

    execution: ExecutionOutcome
    code: RunnerCode

    recovery: RecoveryOutcome
    application_reset: ApplicationResetOutcome = "not_performed"

    operations: tuple[HttpOperationResult, ...] = Field(
        default=(),
        max_length=MAX_HTTP_OPERATIONS,
        repr=False,
    )
    invariants: tuple[InvariantEvaluationResult, ...] = Field(
        default=(),
        max_length=MAX_INVARIANTS,
        repr=False,
    )

    mode: Literal["controlled"] = "controlled"
    live_integration: Literal["unverified"] = "unverified"

    @field_validator("experiment_id", "target_id")
    @classmethod
    def require_non_nil_id(cls, value: UUID) -> UUID:
        if value.int == 0:
            raise ValueError("Result identifier must not be nil")
        return value

    @field_validator("operations", "invariants", mode="before")
    @classmethod
    def bound_results(cls, value: object, info) -> tuple[object, ...]:
        limit = (
            MAX_HTTP_OPERATIONS
            if info.field_name == "operations"
            else MAX_INVARIANTS
        )
        if type(value) not in (list, tuple) or len(value) > limit:
            raise ValueError("Result collection exceeds its contract")
        return tuple(value)

    @model_validator(mode="after")
    def validate_summary(self) -> Self:
        paired_codes = {
            "completed": "completed",
            "unknown": "outcome_unknown",
            "cancelled": "cancelled",
        }
        required = paired_codes.get(self.execution)
        if required is not None and self.code != required:
            raise ValueError("Execution outcome and code disagree")
        if required is None and self.code in paired_codes.values():
            raise ValueError("Failure outcome requires a failure code")

        operation_ids = tuple(
            operation.operation_id for operation in self.operations
        )
        if (
            any(identifier is None for identifier in operation_ids)
            or len(set(operation_ids)) != len(operation_ids)
        ):
            raise ValueError("Operation results require unique identifiers")
        if any(
            operation.target_id != self.target_id
            for operation in self.operations
        ):
            raise ValueError("Operation target does not match the run")

        invariant_ids = tuple(
            result.invariant_id for result in self.invariants
        )
        if len(set(invariant_ids)) != len(invariant_ids):
            raise ValueError("Invariant results require unique identifiers")

        if self.execution == "completed":
            if self.application_reset != "verified":
                raise ValueError("Completed execution requires verified baseline")
            if any(
                result.status != "completed" for result in self.operations
            ) or any(
                result.outcome != "passed" for result in self.invariants
            ):
                raise ValueError("Completed execution contains failed checks")
        return self


# This summary is internal: inherited F14 assertions retain expected values.
# repr=False hides fields in representations, NOT in model_dump().
# A future public reporting adapter must apply an explicit presentation policy.
#
# Recovery may be verified even when execution failed, and execution may
# complete while recovery remains incomplete. Never combine these outcomes.
# Restored configuration does not imply repaired application data.
#
# The service must check completeness against the actual scenario; this model
# cannot prove that every declared operation ran or every invariant was checked.
# Private decoded evidence stays in InvariantOperationEvidence, not this model.