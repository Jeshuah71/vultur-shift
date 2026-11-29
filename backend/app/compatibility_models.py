"""Safe compatibility evidence; no credentials or upstream bodies."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

CapabilityStatus = Literal["verified", "unsupported", "untested", "failed"]

CapabilityName = Literal[
    "connection",
    "projects_read",
    "environments_read",
    "feature_states_read",
    "configuration_write",
    "target_registration",
    "target_observation",
    "target_reset",
]

# An explicit vocabulary prevents raw exception text or upstream responses
# from accidentally becoming public compatibility evidence.
ReasonCode = Literal[
    "read_succeeded",
    "declaration_registered",
    "not_probed_read_only",
    "prerequisite_not_verified",
    "selection_not_observed",
    "no_available_feature_state",
    "target_not_selected",
    "target_not_found",
    "explicitly_unsupported",
    "missing_credentials",
    "authentication_failed",
    "permission_denied",
    "endpoint_not_found",
    "timeout",
    "transport_error",
    "rate_limited",
    "invalid_request",
    "invalid_json",
    "unexpected_status",
    "unexpected_response",
    "unsupported_path",
    "response_too_large",
    "unsupported_encoding",
]


class _CompatibilityModel(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )


class CapabilityResult(_CompatibilityModel):
    capability: CapabilityName
    status: CapabilityStatus
    reason: ReasonCode


class VersionResult(_CompatibilityModel):
    # OpenAPI's "v1" identifies the API, not the Flagsmith application release.
    # Until a discovery contract is verified, no version may be asserted here.
    value: None = None
    status: Literal["untested"] = "untested"
    reason: Literal["no_verified_version_contract"] = "no_verified_version_contract"


class IntegrationBoundaries(_CompatibilityModel):
    """Discovery success is not evidence of authorization or atomic mutation.

    These boundaries describe the selected live context. Separately recorded
    offline SDK tests and controlled labs must not upgrade its live readiness.
    """

    authenticated_discovery: Literal["verified", "partial", "failed", "untested"] = (
        "untested"
    )
    controlled_execution: Literal["separate_opt_in_laboratory"] = (
        "separate_opt_in_laboratory"
    )
    typed_configuration: Literal["boolean_integer_string_null_controlled_only"] = (
        "boolean_integer_string_null_controlled_only"
    )
    sdk_read_only: Literal["unverified_for_selected_environment"] = (
        "unverified_for_selected_environment"
    )
    identity_evaluation: Literal["unverified_for_selected_environment"] = (
        "unverified_for_selected_environment"
    )
    segment_evaluation: Literal["unverified_for_selected_environment"] = (
        "unverified_for_selected_environment"
    )
    multivariate_evaluation: Literal["unverified_for_selected_environment"] = (
        "unverified_for_selected_environment"
    )
    atomic_write: Literal["no_verified_contract"] = "no_verified_contract"
    trusted_target_identity: Literal["not_established_by_registration"] = (
        "not_established_by_registration"
    )
    restart_rebinding: Literal["not_automatically_authorized"] = (
        "not_automatically_authorized"
    )
    live_restoration: Literal["unverified"] = "unverified"
    ready_for_live_execution: Literal[False] = False


class CompatibilityReport(_CompatibilityModel):
    scope: Literal["read_only_discovery"] = "read_only_discovery"

    project_id: int = Field(gt=0)
    environment_id: int = Field(gt=0)
    target_id: UUID | None = None

    # This summarizes read probes only, never permission to modify anything.
    read_status: Literal["verified", "partial", "failed", "untested"] = "untested"

    version: VersionResult = Field(default_factory=VersionResult)

    integration: IntegrationBoundaries = Field(default_factory=IntegrationBoundaries)

    # A tuple keeps the collection immutable alongside the frozen models.
    capabilities: tuple[CapabilityResult, ...] = ()
