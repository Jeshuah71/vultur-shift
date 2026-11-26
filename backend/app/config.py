from collections.abc import Mapping
from math import isfinite
from typing import Self
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)


class Settings(BaseModel):
    """Backend-only settings; never return this model from an API route."""

    model_config = ConfigDict(
        extra="forbid",
        hide_input_in_errors=True,
    )

    flagsmith_base_url: str = "http://localhost:8000"
    flagsmith_management_key: SecretStr | None = Field(
        default=None, exclude=True, repr=False
    )
    http_timeout_seconds: float = 5.0

    @field_validator("flagsmith_management_key")
    @classmethod
    def validate_management_key(
        cls, value: SecretStr | None
    ) -> SecretStr | None:
        # A missing key permits local startup; connecting will require one
        if value is None:
            return None
        
        raw_value = value.get_secret_value()
        if not raw_value.strip() or "\r" in raw_value or "\n" in raw_value:
            raise ValueError("Management key must be nonempty and single-line")
        
        return value
    
    @model_validator(mode="after")
    def validate_local_configuration(self) -> Self:
        url = self.flagsmith_base_url
        
        
        #urlsplit can discard some control characters. Reject them before
        # parsing so validation check the destination exactly as supplied
        if any(
            character.isspace()
            or ord(character) < 32
            or ord(character) == 127
            for character in url
        ): 
            raise ValueError("Flagsmith URL must not contain whitespace or controls")
        
        try:
            parsed_url = urlsplit(url)
            hostname = parsed_url.hostname
            
            # Accssing .port validates its syntax upper bound
            port = parsed_url.port
        except ValueError:
            raise ValueError("Flagsmith URL is malformed") from None
        
        if parsed_url.scheme not in {"http", "https"}:
            raise ValueError("Flagsmith URL must use HTTP or HTTPS")
        
        # Exact membership prevents accepting names such as localhost.example
        if hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("Flagsmith URL must use an allowed loopback host")
        
        if parsed_url.username is not None or parsed_url.password is not None:
            raise ValueError("Flagsmith URL must not contain credentials")
        
        # Inspect delimiters too: an empty query or fragment is still rejected.
        if "?" in url or "#" in url:
            raise ValueError("Flagsmith URL must not contain a query or fragment")

        if parsed_url.path not in {"", "/"}:
            raise ValueError("Flagsmith URL must reference the instance root")

        # urlsplit represents both an absent port and an empty port as None.
        if parsed_url.netloc.endswith(":"):
            raise ValueError("Flagsmith URL must not contain an empty port")

        if port is not None and not 1 <= port <= 65535:
            raise ValueError("Flagsmith port must be between 1 and 65535")

        if (
            not isfinite(self.http_timeout_seconds)
            or not 0 < self.http_timeout_seconds <= 30
        ):
            raise ValueError("HTTP timeout must be finite and within (0, 30] seconds")

        return self
    
def load_settings(environ: Mapping[str, str]) -> Settings:
    
    """
    Map explicitly supplied environment values into validated settings. 
    """
    environment_fields = {
        "FLAGSMITH_BASE_URL": "flagsmith_base_url",
        "FLAGSMITH_MANAGEMENT_KEY": "flagsmith_management_key",
        "VULTUR_HTTP_TIMEOUT_SECONDS": "http_timeout_seconds",
    }

    # Omit absent variables so Pydantic applies the model defaults.
    # An allowlist also keeps unrelated environment values out of validation.
    values = {
        field_name: environ[environment_name]
        for environment_name, field_name in environment_fields.items()
        if environment_name in environ
    }

    return Settings.model_validate(values)
