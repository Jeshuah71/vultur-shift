"""Validate invariant relationships without executing any operation."""

from app.scenario_http import HttpOperation
from app.scenario_invariants import BankConsistencyInvariant
from app.scenario_models import ScenarioDefinition


def validate_invariant_references(scenario: ScenarioDefinition) -> None:
    """Check relationships inside an already revalidated scenario."""

    operations: dict[str, HttpOperation] = {}
    positions: dict[str, int] = {}

    for position, step in enumerate(scenario.program.steps):
        if isinstance(step, HttpOperation):
            operations[step.operation_id] = step
            positions[step.operation_id] = position

    observation_path = scenario.target.registration.observation.path

    def require_operation(identifier: str) -> HttpOperation:
        operation = operations.get(identifier)
        if operation is None:
            raise ValueError("Invariant references an unknown HTTP operation")
        return operation

    def require_observation(identifier: str) -> HttpOperation:
        operation = require_operation(identifier)
        if (
            operation.method != "GET"
            or operation.path != observation_path
            or operation.purpose != "verification"
        ):
            raise ValueError(
                "Invariant observations must use the verification observation contract"
            )
        return operation

    for invariant in scenario.invariants:
        if isinstance(invariant, BankConsistencyInvariant):
            observation = require_observation(
                invariant.observation_operation_id
            )
            if observation.evaluation != invariant.evaluation:
                raise ValueError(
                    "Invariant and observation evaluation contexts must match"
                )
            continue

        # Structural validation has already selected the idempotency variant.
        # Resolve each named operation rather than trusting its identifier.
        first = require_operation(invariant.first_operation_id)
        before = require_observation(
            invariant.before_retry_observation_id
        )
        retry = require_operation(invariant.retry_operation_id)
        after = require_observation(
            invariant.after_retry_observation_id
        )

        if first.method != "POST" or retry.method != "POST":
            raise ValueError("Idempotency requests must use POST")

        # Python treats True == 1 and False == 0. JSON requests distinguish
        # these types, so include each value's type in the comparison.
        first_body = tuple(
            (field.name, type(field.value), field.value)
            for field in first.body_fields
        )
        retry_body = tuple(
            (field.name, type(field.value), field.value)
            for field in retry.body_fields
        )

        if first.path != retry.path or first_body != retry_body:
            raise ValueError("Idempotency retry must repeat the same request")

        for operation in (first, before, retry, after):
            if operation.evaluation != invariant.evaluation:
                raise ValueError(
                    "Idempotency operations must share the invariant context"
                )

        first_position = positions[first.operation_id]
        before_position = positions[before.operation_id]
        retry_position = positions[retry.operation_id]
        after_position = positions[after.operation_id]

        if not (
            first_position
            < before_position
            < retry_position
            < after_position
        ):
            raise ValueError("Idempotency operations have an invalid order")

        # To attribute a state difference to the retry, prevent unrelated
        # writes or configuration changes inside its measurement window.
        # Additional reads are allowed because they do not declare mutations.
        for step in scenario.program.steps[
            before_position + 1:after_position
        ]:
            if isinstance(step, HttpOperation):
                if step.operation_id == retry.operation_id:
                    continue
                if step.method == "GET":
                    continue
            raise ValueError(
                "Idempotency measurement window contains another mutation"
            )

    # This function checks the experiment's declared relationships.
    # It does not prove that the target implements read-only GET requests,
    # that retries are idempotent, or that any business invariant passes.
    #
    # The public validation service will revalidate the entire scenario
    # before calling this helper. Execution and authorization remain separate.
    
    