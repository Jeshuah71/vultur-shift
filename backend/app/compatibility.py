"""Read-only compatibility evidence using existing application services."""

from collections.abc import Callable
from uuid import UUID

import httpx
from pydantic import ValidationError

from app.compatibility_models import (
    CapabilityName,
    CapabilityResult,
    CompatibilityReport,
    IntegrationBoundaries,
    ReasonCode,
)
from app.config import Settings
from app.integrations.feature_discovery import list_features
from app.integrations.flagsmith import (
    FlagsmithReadError,
    check_connection,
    list_environments,
    list_projects,
)
from app.target_registry import TargetRegistry, TargetRegistryError


def _failed_result(capability: CapabilityName, code: str) -> CapabilityResult:
    # Validate the code against the report's allowlist. Never return arbitrary
    # exception messages, even if a future integration produces one.
    try:
        return CapabilityResult(
            capability=capability,
            status="failed",
            reason=code,
        )
    except ValidationError:
        return CapabilityResult(
            capability=capability,
            status="failed",
            reason="unexpected_response",
        )


def check_compatibility(
    settings: Settings,
    registry: TargetRegistry,
    project_id: int,
    environment_id: int,
    *,
    target_id: UUID | None = None,
    transport: httpx.BaseTransport | None = None,
) -> CompatibilityReport:
    """Check the selected context without writes or target execution."""

    # Validate selectors before sending any request.
    CompatibilityReport(
        project_id=project_id,
        environment_id=environment_id,
        target_id=target_id,
    )

    connection = check_connection(settings, transport=transport)
    reads = [
        CapabilityResult(
            capability="connection",
            status="verified",
            reason="read_succeeded",
        )
        if connection.connected
        else _failed_result("connection", connection.code)
    ]

    # Callables delay each request until its prerequisite has been verified.
    # Each discovery call reads page 1 only; absence there is not proof that
    # a project/environment/feature is unsupported.
    probes: tuple[tuple[CapabilityName, Callable[[], bool], ReasonCode], ...] = (
        (
            "projects_read",
            lambda: any(
                project.id == project_id
                for project in list_projects(settings, transport=transport)
            ),
            "selection_not_observed",
        ),
        (
            "environments_read",
            lambda: any(
                environment.id == environment_id
                for environment in list_environments(
                    settings, project_id, transport=transport
                ).results
            ),
            "selection_not_observed",
        ),
        (
            "feature_states_read",
            lambda: any(
                feature.state_available
                for feature in list_features(
                    settings, project_id, environment_id, transport=transport
                ).results
            ),
            "no_available_feature_state",
        ),
    )

    for capability, operation, absent_reason in probes:
        if reads[-1].status != "verified":
            reads.append(
                CapabilityResult(
                    capability=capability,
                    status="untested",
                    reason="prerequisite_not_verified",
                )
            )
            continue

        try:
            observed = operation()
        except FlagsmithReadError as error:
            reads.append(_failed_result(capability, error.code))
        else:
            reads.append(
                CapabilityResult(
                    capability=capability,
                    status="verified" if observed else "untested",
                    reason="read_succeeded" if observed else absent_reason,
                )
            )

    target_result = CapabilityResult(
        capability="target_registration",
        status="untested",
        reason="target_not_selected",
    )

    if target_id is not None:
        try:
            registry.get(target_id)
        except TargetRegistryError:
            target_result = _failed_result("target_registration", "target_not_found")
        else:
            target_result = CapabilityResult(
                capability="target_registration",
                status="verified",
                reason="declaration_registered",
            )

    verified_reads = sum(result.status == "verified" for result in reads)
    if verified_reads == len(reads):
        read_status = "verified"
    elif verified_reads:
        read_status = "partial"
    else:
        read_status = "failed"

    unprobed: tuple[CapabilityName, ...] = (
        "configuration_write",
        "target_observation",
        "target_reset",
    )
    remaining = [
        CapabilityResult(
            capability=capability,
            status="untested",
            reason="not_probed_read_only",
        )
        for capability in unprobed
    ]

    return CompatibilityReport(
        project_id=project_id,
        environment_id=environment_id,
        target_id=target_id,
        read_status=read_status,
        integration=IntegrationBoundaries(authenticated_discovery=read_status),
        capabilities=tuple(reads + [target_result] + remaining),
    )
