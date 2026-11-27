"""Target and baseline declarations; no registration, reset or observation."""

from typing import Literal, Self
from uuid import UUID

from pydantic import field_validator, model_validator

from app.scenario_assertions import AssertionId, ResponseExpectations
from app.scenario_configuration import ScenarioConfiguration, ScenarioModel
from app.targets import TargetRegistration


class ScenarioTarget(ScenarioModel):
    """Bind a scenario to an existing target and its expected contracts."""

    target_id: UUID
    registration: TargetRegistration

    @field_validator("target_id")
    @classmethod
    def reject_nil_target(cls, value: UUID) -> UUID:
        if value.int == 0:
            raise ValueError("Target identifier must not be the nil UUID")
        return value

    @field_validator("registration")
    @classmethod
    def revalidate_registration(
        cls,
        value: TargetRegistration,
    ) -> TargetRegistration:
        # Existing target models do not always revalidate model instances.
        # Convert nested models back to plain data and validate again.
        # This preserves the existing loopback allowlist and path rules.
        return TargetRegistration.model_validate(value.model_dump())

    # This is an expected binding, not a new trusted registration.
    # The later validation service must look up target_id in the actual
    # registry and require an exact match with this declaration.
    #
    # A request cannot authorize itself by supplying a matching-looking UUID.
    # Persistent registration and incarnation checks remain separate work.


class ScenarioBaseline(ScenarioModel):
    """Declare a repeatable application and configuration starting point."""

    fixture_id: AssertionId
    configuration: ScenarioConfiguration

    # Reset and observation methods/paths come from ScenarioTarget's
    # existing registration contracts. They are not arbitrary new URLs.
    reset: Literal["required"] = "required"

    observation_expectations: ResponseExpectations

    @model_validator(mode="after")
    def require_baseline_evidence(self) -> Self:
        if not self.observation_expectations.assertions:
            raise ValueError("Baseline observation requires assertions")
        return self

    # A fixture ID names the intended baseline; it does not prove reset
    # happened. The future runner must reset and verify observations.
    #
    # Baseline configuration is the scenario's desired starting state.
    # F30 snapshots instead preserve the actual original configuration
    # before experiment writes, so F31 can restore it afterward.
    #
    # Application reset and configuration restoration are different actions.
    # In mock mode, Bank reset also resets mock flags. A live adapter must
    # establish and verify its configuration baseline explicitly.
    #
    # Baseline verification uses environment defaults initially. Identity
    # evaluation remains explicit on operations and invariants.