"""Read-only feature discovery using the shared Flagsmith connector."""

import httpx
from pydantic import ValidationError

from app.config import Settings
from app.integrations.feature_models import (
    FeaturePage,
    FeatureSummary,
    RemoteValueType,
    UpstreamFeaturePage,
)
from app.integrations.flagsmith import FlagsmithReadError, _get_json


def list_features(
    settings: Settings,
    project_id: int,
    environment_id: int,
    *, 
    page: int = 1,
    transport: httpx.BaseTransport | None = None,
) -> FeaturePage:
    """Read one page of features in the requested environment context."""

    if type(project_id) is not int or project_id < 1:
        raise FlagsmithReadError("invalid_project_id")

    if type(environment_id) is not int or environment_id < 1:
        raise FlagsmithReadError("invalid_environment_id")

    if type(page) is not int or page < 1:
        raise FlagsmithReadError("invalid_page")

    payload = _get_json(
        settings,
        f"/api/v1/projects/{project_id}/features/",
        params={"environment": environment_id, "page": page},
        transport=transport,
    )

    try:
        upstream = UpstreamFeaturePage.model_validate(payload)
    except ValidationError:
        raise FlagsmithReadError("unexpected_response") from None

    if len(upstream.results) > upstream.count:
        raise FlagsmithReadError("unexpected_response")

    # Exact types distinguish booleans from integers: bool subclasses int.
    value_types: dict[type, RemoteValueType] = {
        str: "string",
        int: "integer",
        bool: "boolean",
        type(None): "null",
    }

    summaries: list[FeatureSummary] = []

    for feature in upstream.results:
        if feature.project != project_id:
            raise FlagsmithReadError("unexpected_response")

        state = feature.environment_feature_state

        # This discovery call describes environment defaults, not overrides.
        if state is not None:
            if (
                state.environment != environment_id
                or state.identity is not None
                or state.feature_segment is not None
            ):
                raise FlagsmithReadError("unexpected_response")

        summaries.append(
            FeatureSummary(
                id=feature.id,
                name=feature.name,
                project=feature.project,
                state_available=state is not None,
                enabled=state.enabled if state is not None else None,
                value_type=(
                    value_types[type(state.feature_state_value)]
                    if state is not None
                    else None
                ),
            )
        )

    return FeaturePage(
        count=upstream.count,
        page=page,
        has_next=upstream.next is not None,
        results=summaries,
    )