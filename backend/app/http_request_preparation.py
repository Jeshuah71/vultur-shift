"""Prepare bounded requests from trusted targets without sending them."""

import json
from dataclasses import dataclass, field
from uuid import UUID

from pydantic import ValidationError

from app.http_operation_results import SAFETY_CODES, OperationCode
from app.scenario_baseline import ScenarioTarget
from app.scenario_http import MAX_BODY_BYTES, HttpOperation
from app.scenario_identities import EnvironmentEvaluation
from app.scenario_validation import BANK_WORKLOAD_OPERATIONS
from app.target_registry import TargetRegistry, TargetRegistryError
from app.targets import TargetRegistration

# Only these approved origins may become connection destinations.
# Map localhost to a numeric loopback address so DNS cannot redirect it.
_CONNECTION_ORIGINS = {
    "http://127.0.0.1:8003": "http://127.0.0.1:8003",
    "http://localhost:8003": "http://127.0.0.1:8003",
}


class HttpPreparationError(Exception):
    """Carry a fixed safety code without rejected inputs or credentials."""

    def __init__(self, code: OperationCode) -> None:
        self.code = code if code in SAFETY_CODES else "invalid_operation"
        super().__init__(self.code)


@dataclass(frozen=True, slots=True)
class PreparedHttpOperation:
    """Internal request data, not an authorization or reusable safety token."""

    operation: HttpOperation = field(repr=False)
    target_id: UUID
    url: str
    body: bytes = field(repr=False)


def prepare_http_operation(
    operation: HttpOperation,
    target: ScenarioTarget,
    registry: TargetRegistry,
) -> PreparedHttpOperation:
    """Revalidate declarations and resolve the current registered target."""

    try:
        validated_operation = HttpOperation.model_validate(operation)
    except (ValidationError, ValueError, TypeError):
        raise HttpPreparationError("invalid_operation") from None

    try:
        validated_target = ScenarioTarget.model_validate(target)
    except (ValidationError, ValueError, TypeError):
        raise HttpPreparationError("invalid_target") from None

    if type(registry) is not TargetRegistry:
        raise HttpPreparationError("invalid_target")

    try:
        registered = registry.get(validated_target.target_id)
    except TargetRegistryError:
        raise HttpPreparationError("target_not_registered") from None

    try:
        registration = TargetRegistration.model_validate(
            registered.registration.model_dump(warnings="error")
        )
    except (ValidationError, ValueError, TypeError):
        raise HttpPreparationError("invalid_target") from None

    if registration != validated_target.registration:
        raise HttpPreparationError("target_mismatch")

    connection_origin = _CONNECTION_ORIGINS.get(registration.base_url)
    if connection_origin is None:
        raise HttpPreparationError("unsafe_destination")

    # Identity declarations exist in F13, but initial target execution must
    # remain environment-only until cohort-isolated application state exists.
    if not isinstance(validated_operation.evaluation, EnvironmentEvaluation):
        raise HttpPreparationError("unsupported_context")

    if registration.reset.path == registration.observation.path:
        raise HttpPreparationError("invalid_target")

    path = validated_operation.path
    if path in {registration.reset.path, "/flags"}:
        raise HttpPreparationError("unsupported_operation")

    route = (validated_operation.method, path)
    observation_route = ("GET", registration.observation.path)
    if route != observation_route and route not in BANK_WORKLOAD_OPERATIONS:
        raise HttpPreparationError("unsupported_operation")

    # Never use urljoin with untrusted input: an absolute or network-path
    # reference can replace the destination. F13 already restricts this
    # path to plain segments; concatenate it onto our fixed safe origin.
    url = connection_origin + path

    body = b""
    if validated_operation.method == "POST":
        body = json.dumps(
            validated_operation.body_object(),
            ensure_ascii=True,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")

    if len(body) > MAX_BODY_BYTES:
        raise HttpPreparationError("invalid_operation")

    return PreparedHttpOperation(
        operation=validated_operation,
        target_id=registered.id,
        url=url,
        body=body,
    )


# SSRF means tricking a server into requesting an unintended destination.
# Registry binding, fixed numeric origins and restricted paths work together
# to prevent destination replacement in this initial local Bank integration.
#
# The future HTTP client must additionally disable environment proxies and
# redirects, supply fixed headers, and enforce streaming/time limits.
# It must prepare each operation at use time rather than trust old results.
#
# This function performs no DNS lookup, request, reset or configuration write.
# It does not replace F29-F32 checks required by future experiment execution.

