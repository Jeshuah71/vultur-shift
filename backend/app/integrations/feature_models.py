"""Validated upstream feature data and safe public discovery results."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RemoteValueType = Literal["string", "integer", "boolean", "null"]

class _UpstreamModel(BaseModel):
    """Shared validation policy for data received from Flagsmith."""
    
    model_config = ConfigDict(
        strict=True,
        extra="ignore",
        hide_input_in_errors=True,
    )
    
    
class UpstreamFeatureState(_UpstreamModel):
    enabled: bool
    environment: int | None
    identity: int | None = None
    feature_segment: int | None = None

    # Remote configuration can contain sensitive strings.
    # Keep the value available for internal type inspection only.
    feature_state_value: str | int | bool | None = Field(
        exclude=True,
        repr=False,
    )


class UpstreamFeature(_UpstreamModel):
    id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=2000)
    project: int = Field(gt=0)

    # None means that environment state is unavailable, not disabled.
    environment_feature_state: UpstreamFeatureState | None


class UpstreamFeaturePage(_UpstreamModel):
    count: int = Field(ge=0)
    results: list[UpstreamFeature]
    next: str | None = Field(
        default=None,
        min_length=1,
        exclude=True,
        repr=False,
    )


class FeatureSummary(BaseModel):
    """Explicit public projection: no raw remote values or upstream objects."""

    id: int
    name: str
    project: int
    state_available: bool
    enabled: bool | None
    value_type: RemoteValueType | None


class FeaturePage(BaseModel):
    count: int
    page: int
    has_next: bool
    results: list[FeatureSummary]