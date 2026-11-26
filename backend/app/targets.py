from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# The server controls this allowlist. Registration requests cannot expand it 
ALLOWED_TARGET_ORIGINS: frozenset[str] = frozenset({
    "http://127.0.0.1:8003",
    "http://localhost:8003",
})

class _EndpointContract(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )
    
    # Plain relative paths prevent replacing the origin or adding query data.
    # Dots, percent escapes, fragments and repeated slashes are excluded
    path: str = Field(
        min_length=2,
        max_length=200,
        pattern=r"^/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*$",
    )
    

class ResetContract(_EndpointContract):
    """Describe a reset operation without executing or authorizing it."""
    
    method: Literal["POST"] = "POST"
    
    
class ObservationContract(_EndpointContract):
    """Describe the read-only observation operation."""
    
    method: Literal["GET"] = "GET"
    

class TargetRegistration(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )
    
    name: str = Field(min_length=1, max_length=100)
    base_url: str
    reset: ResetContract
    observation: ObservationContract

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("Target name must not be blank")
        return name

    @field_validator("base_url")
    @classmethod
    def validate_target_origin(cls, value: str) -> str:
        # Accept one optional trailing slash, then store a consistent origin.
        origin = value.removesuffix("/")
        if origin not in ALLOWED_TARGET_ORIGINS:
            raise ValueError("Target origin is not approved")
        return origin