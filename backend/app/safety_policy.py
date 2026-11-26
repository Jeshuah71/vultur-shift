"""Trusted local safety policy; never populated from experiment requests."""

from typing import Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.safety_models import EnvironmentAuthorization, EnvironmentScope

MAX_POLICY_ENVIRONMENTS = 128
MAX_POLICY_AUTHORIZATIONS = 32


class _PolicyModel(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )
    

class InstanceBinding(_PolicyModel):
    """Bind an operator-managed instance identity to its exact destination."""
    
    instance_id: UUID
    instance_url: str = Field(min_length=1, max_length=200)
    
    @field_validator("instance_url")
    @classmethod
    def validate_instance_url(cls, value: str) -> str:
        return EnvironmentScope.validate_instance_url(value)


class ClassifiedEnvironment(_PolicyModel):
    """Trusted classification by stable identifiers, never display names."""

    scope: EnvironmentScope
    role: Literal["disposable", "production", "reference", "unknown"]


class SafetyPolicy(_PolicyModel):
    """Immutable server-owned inventory and explicit target authorizations."""

    revision: UUID
    instance: InstanceBinding

    # Protect the whole control project, including any new environments.
    own_control_project_id: int = Field(gt=0, le=(1 << 63) - 1)

    # Empty collections deliberately authorize nothing: fail-closed defaults.
    environments: tuple[ClassifiedEnvironment, ...] = Field(
        default=(),
        max_length=MAX_POLICY_ENVIRONMENTS,
    )
    authorizations: tuple[EnvironmentAuthorization, ...] = Field(
        default=(),
        max_length=MAX_POLICY_AUTHORIZATIONS,
    )

    @field_validator("environments", "authorizations", mode="before")
    @classmethod
    def require_immutable_collections(cls, value: object) -> object:
        # Do not consume arbitrary iterators or retain mutable caller lists.
        if type(value) is not tuple:
            raise ValueError("Policy collections must be tuples")
        return value

    @model_validator(mode="after")
    def validate_bindings(self) -> Self:
        environment_keys: set[tuple[int, int]] = set()
        authorization_keys: set[tuple[int, int, UUID]] = set()

        for environment in self.environments:
            self._check_instance(environment.scope)

            key = (
                environment.scope.project_id,
                environment.scope.environment_id,
            )
            if key in environment_keys:
                raise ValueError("Duplicate environment classifications")
            environment_keys.add(key)

        for authorization in self.authorizations:
            self._check_instance(authorization.scope)

            key = (
                authorization.scope.project_id,
                authorization.scope.environment_id,
                authorization.target_id,
            )
            if key in authorization_keys:
                raise ValueError("Duplicate target authorizations")
            authorization_keys.add(key)

        return self

    def _check_instance(self, scope: EnvironmentScope) -> None:
        if (
            scope.instance_id != self.instance.instance_id
            or scope.instance_url != self.instance.instance_url
        ):
            raise ValueError("Policy resource belongs to another instance")

    