"""Read only connection checking"""

import json
import re
import time
from dataclasses import dataclass

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.config import Settings


@dataclass(frozen=True)
class ConnectionResult:
    """Safe application result containing no credentials or upstream body"""

    connected: bool
    code: str


class FlagsmithReadError(Exception):
    """Carry a safe error code accorss the integration boundary"""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _get_json(
    settings: Settings,
    path: str,
    *,
    params: dict[str, int] | None = None,
    transport: httpx.BaseTransport | None = None,
) -> object:
    """Internal helped; its raw result must never become an API response."""

    # Restrict this helper to installed-schema discovery routes.
    allowed_path = (
        path in {"/api/v1/projects/", "/api/v1/environments/"}
        or re.fullmatch(r"/api/v1/projects/[1-9][0-9]*/features/", path) is not None
    )
    if not allowed_path:
        raise FlagsmithReadError("unsupported_path")

    key = settings.flagsmith_management_key
    if key is None:
        raise FlagsmithReadError("missing_credentials")

    url = settings.flagsmith_base_url.rstrip("/") + path

    status_errors = {
        401: "authentication_failed",
        403: "permission_denied",
        404: "endpoint_not_found",
        429: "rate_limited",
    }
    deadline = time.monotonic() + settings.http_timeout_seconds
    try:
        with httpx.Client(
            timeout=settings.http_timeout_seconds,
            follow_redirects=False,
            trust_env=False,
            transport=transport,
        ) as client:
            with client.stream(
                "GET",
                url,
                params=params,
                headers={
                    "Authorization": f"Api-Key {key.get_secret_value()}",
                    "Accept": "application/json",
                    "Accept-Encoding": "identity",
                },
            ) as response:
                if response.status_code in status_errors:
                    raise FlagsmithReadError(status_errors[response.status_code])
                if response.status_code != 200:
                    raise FlagsmithReadError("unexpected_status")
                if response.headers.get("content-encoding", "identity") != "identity":
                    raise FlagsmithReadError("unsupported_encoding")
                payload = bytearray()
                for chunk in response.iter_bytes():
                    # Bound before accumulating, including chunked responses.
                    # Deadline is cooperative; sync socket timeouts remain active.
                    if time.monotonic() > deadline:
                        raise FlagsmithReadError("timeout")
                    if len(payload) + len(chunk) > 2 * 1024 * 1024:
                        raise FlagsmithReadError("response_too_large")
                    payload.extend(chunk)
                if time.monotonic() > deadline:
                    raise FlagsmithReadError("timeout")
        try:
            return json.loads(
                payload,
                parse_constant=lambda _: (_ for _ in ()).throw(
                    ValueError("Nonfinite JSON")
                ),
            )
        except (ValueError, RecursionError):
            raise FlagsmithReadError("invalid_json") from None
    except httpx.TimeoutException:
        raise FlagsmithReadError("timeout") from None
    except httpx.RequestError:
        raise FlagsmithReadError("transport_error") from None
    except (UnicodeError, ValueError):
        raise FlagsmithReadError("invalid_request") from None


def check_connection(
    settings: Settings, *, transport: httpx.BaseTransport | None = None
) -> ConnectionResult:
    """Preview F01 behavior while reusing the shared HTTP helper."""

    try:
        payload = _get_json(
            settings,
            "/api/v1/projects/",
            transport=transport,
        )
    except FlagsmithReadError as error:
        return ConnectionResult(False, error.code)

    if not isinstance(payload, list):
        return ConnectionResult(False, "unexpected_response")

    if not all(isinstance(project, dict) for project in payload):
        return ConnectionResult(False, "unexpected_response")

    return ConnectionResult(True, "connected")


class ProjectSummary(BaseModel):
    """Only explicitly declared fields ma leave the integration layer."""

    model_config = ConfigDict(
        strict=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=2000)
    organisation: int = Field(gt=0)


def list_projects(
    settings: Settings,
    *,
    transport: httpx.BaseTransport | None = None,
) -> list[ProjectSummary]:
    """Read projects through the shared connector and return safe summaries."""

    payload = _get_json(
        settings,
        "/api/v1/projects/",
        transport=transport,
    )

    if not isinstance(payload, list):
        raise FlagsmithReadError("unexpected_response")

    try:
        # Create new validated models instead of returning upstream dictionaries.
        # Unknown fields are discarded, including any unexpected credential fields.
        return [ProjectSummary.model_validate(project) for project in payload]
    except ValidationError:
        # Validation errors can contain upstream inputs; expose only a safe code.
        raise FlagsmithReadError("unexpected_response") from None


class EnvironmentSummary(BaseModel):
    """Public environment fields; api_key is deliberately excluded."""

    model_config = ConfigDict(
        strict=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=2000)
    project: int = Field(gt=0)


class _EnvironmentPageResponse(BaseModel):
    """Internal validation model for the installed paginated response."""

    model_config = ConfigDict(
        strict=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    count: int = Field(ge=0)
    results: list[EnvironmentSummary]
    next: str | None = Field(
        default=None,
        min_length=1,
        exclude=True,
        repr=False,
    )


class EnvironmentPage(BaseModel):
    """Safe page returned to application callers."""

    count: int
    page: int
    has_next: bool
    results: list[EnvironmentSummary]


def list_environments(
    settings: Settings,
    project_id: int,
    *,
    page: int = 1,
    transport: httpx.BaseTransport | None = None,
) -> EnvironmentPage:
    """Fetch exactly one page without following upstream pagination links."""

    # bool subclasses int in Python; exact type checks reject True as an ID.
    if type(project_id) is not int or project_id < 1:
        raise FlagsmithReadError("invalid_project_id")

    if type(page) is not int or page < 1:
        raise FlagsmithReadError("invalid_page")

    payload = _get_json(
        settings,
        "/api/v1/environments/",
        params={"project": project_id, "page": page},
        transport=transport,
    )

    try:
        upstream = _EnvironmentPageResponse.model_validate(payload)
    except ValidationError:
        raise FlagsmithReadError("unexpected_response") from None

    # Reject a response that ignores the requested project boundary.
    if any(environment.project != project_id for environment in upstream.results):
        raise FlagsmithReadError("unexpected_response")

    if len(upstream.results) > upstream.count:
        raise FlagsmithReadError("unexpected_response")

    return EnvironmentPage(
        count=upstream.count,
        page=page,
        has_next=upstream.next is not None,
        results=upstream.results,
    )
