"""Internal environment authorization contracts; never contain creadentials."""

from datetime import timedelta, timezone
from typing import Literal, Self
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.config import Settings

MAX_AUTHORIZATION_LIFETIME = timedelta(minutes=15)

SafetyReason = Literal[
    "scope_authorized",
    "invalid_request",
    "missing_authorization",
    "target_not_registered",
    "target_mismatch",
    "instance_mismatch",
    "scope_not_allowlisted",
    "protected_project",
    "protected_environment",
    "stale_authorization",
    "expired_authorization",
    "invalid_compatibility",
]


class _SafetyModel(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )
    

class EnvironmentScope(_SafetyModel):
    """Identify the exact resource independently of its display name."""

    # This UUID is an operator-managed local instance identity, not an
    # invented Flagsmith field. Replacing the instance requires a new UUID.
    instance_id: UUID
    instance_url: str = Field(min_length=1, max_length=200)

    project_id: int = Field(gt=0, le=(1 << 63) - 1)
    environment_id: int = Field(gt=0, le=(1 << 63) - 1)

    @field_validator("instance_url")
    @classmethod
    def validate_instance_url(cls, value: str) -> str:
        # Reuse F01's loopback-only destination validation without loading
        # process environment variables or supplying any credentials.
        validated = Settings(flagsmith_base_url=value)
        return validated.flagsmith_base_url.removesuffix("/")


class EnvironmentAuthorization(_SafetyModel):
    """A server-owned grant binding one registered target to one scope."""

    scope: EnvironmentScope
    target_id: UUID

    # Policy revisions let the guard reject grants issued under an older
    # allowlist. Clients must not choose the active server policy revision.
    policy_revision: UUID

    issued_at: AwareDatetime
    expires_at: AwareDatetime

    @model_validator(mode="after")
    def validate_lifetime(self) -> Self:
        # UTC measures actual elapsed time across daylight-saving changes.
        issued = self.issued_at.astimezone(timezone.utc)
        expires = self.expires_at.astimezone(timezone.utc)
        lifetime = expires - issued

        if not timedelta(0) < lifetime <= MAX_AUTHORIZATION_LIFETIME:
            raise ValueError("Authorization lifetime is outside allowed limits")
        return self


class SafetyDecision(_SafetyModel):
    """A redacted scope decision, never an execution token."""

    reason: SafetyReason

    @property
    def allowed(self) -> bool:
        # Fail closed: only one explicit reason permits the selected scope.
        return self.reason == "scope_authorized"
    
