"""Local application entry point; importing this module performs no network I/O."""

import os
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.compatibility import check_compatibility
from app.compatibility_models import CompatibilityReport
from app.config import Settings, load_settings
from app.consistency_router import router as consistency_router
from app.evidence_router import router as evidence_router
from app.experiment_router import router as experiment_router
from app.integrations.feature_discovery import list_features
from app.integrations.feature_models import FeaturePage
from app.integrations.flagsmith import (
    ConnectionResult,
    EnvironmentPage,
    FlagsmithReadError,
    ProjectSummary,
    check_connection,
    list_environments,
    list_projects,
)
from app.intelligence_router import router as intelligence_router
from app.planning_router import router as planning_router
from app.scenario_router import router as scenario_router
from app.target_registry import (
    RegisteredTarget,
    TargetRegistry,
    TargetRegistryError,
)
from app.targets import TargetRegistration

app = FastAPI(title="Vultur Shift")
app.include_router(planning_router)
app.include_router(experiment_router)
app.include_router(intelligence_router)
app.include_router(consistency_router)
app.include_router(scenario_router)
app.include_router(evidence_router)

# Each application process owns its registry; restarting clears registrations
app.state.target_registry = TargetRegistry()


def get_settings() -> Settings:
    """Load configuration only when a route requires it."""
    try:
        return load_settings(os.environ)
    except ValidationError:
        raise HTTPException(
            status_code=503,
            detail="invalid_configuration",
        ) from None


@app.exception_handler(FlagsmithReadError)
async def flagsmith_read_error(
    _request: Request,
    error: FlagsmithReadError,
) -> JSONResponse:
    """Translate integration errors without exposing upstream responses."""

    status_codes = {
        "missing_credentials": 503,
        "timeout": 504,
        "rate_limited": 503,
        "invalid_project_id": 400,
        "invalid_environment_id": 400,
        "invalid_page": 400,
    }

    # Other upstream failures become Bad Gateway, not authentication
    # challenges for the user of our own application.
    return JSONResponse(
        status_code=status_codes.get(error.code, 502),
        content={"detail": error.code},
    )


@app.get("/health")
def health() -> dict[str, str]:
    """Report process liveness, not Flagsmith connectivity or readiness."""
    return {"status": "ok"}


@app.get("/api/connection")
def connection(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ConnectionResult:
    """Report an authenticated, read-only Flagsmith connection check."""
    return check_connection(settings)


@app.get("/api/projects")
def projects(
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[ProjectSummary]:
    return list_projects(settings)


@app.get("/api/environments")
def environments(
    settings: Annotated[Settings, Depends(get_settings)],
    project_id: Annotated[int, Query(gt=0)],
    page: Annotated[int, Query(gt=0)] = 1,
) -> EnvironmentPage:
    return list_environments(
        settings,
        project_id,
        page=page,
    )


@app.get("/api/features")
def features(
    settings: Annotated[Settings, Depends(get_settings)],
    project_id: Annotated[int, Query(gt=0)],
    environment_id: Annotated[int, Query(gt=0)],
    page: Annotated[int, Query(gt=0)] = 1,
) -> FeaturePage:
    return list_features(
        settings,
        project_id,
        environment_id,
        page=page,
    )


def get_target_registry(request: Request) -> TargetRegistry:
    """Independent of Flagsmith settings and management credentials."""
    return request.app.state.target_registry


def require_registration_request(request: Request) -> None:
    """Guard local metadata writes against cross-origin browser submissions."""

    allowed_origins = {
        "http://127.0.0.1:8002",
        "http://localhost:8002",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    }

    origin = request.headers.get("origin")
    if origin is not None and origin not in allowed_origins:
        raise HTTPException(status_code=403, detail="unapproved_origin")

    content_type = request.headers.get("content-type", "")
    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise HTTPException(status_code=415, detail="json_required")


@app.exception_handler(TargetRegistryError)
async def target_registry_error(
    _request: Request,
    error: TargetRegistryError,
) -> JSONResponse:
    responses = {
        "target_not_found": (404, "target_not_found"),
        "target_conflict": (409, "target_conflict"),
    }
    status_code, detail = responses.get(error.code, (500, "registry_error"))
    return JSONResponse(
        status_code=status_code,
        content={"detail": detail},
    )


@app.post(
    "/api/targets",
    dependencies=[Depends(require_registration_request)],
)
def register_target(
    registration: TargetRegistration,
    registry: Annotated[TargetRegistry, Depends(get_target_registry)],
) -> RegisteredTarget:
    # This stores a declaration only. It performs no target or Flagsmith calls.
    return registry.register(registration)


@app.get("/api/targets")
def targets(
    registry: Annotated[TargetRegistry, Depends(get_target_registry)],
) -> list[RegisteredTarget]:
    return registry.list_targets()


@app.get("/api/targets/{target_id}")
def target(
    target_id: UUID,
    registry: Annotated[TargetRegistry, Depends(get_target_registry)],
) -> RegisteredTarget:
    return registry.get(target_id)


@app.exception_handler(RequestValidationError)
async def request_validation_error(
    _request: Request,
    _error: RequestValidationError,
) -> JSONResponse:
    # Default validation details can contain submitted secrets
    # Return a fixed message instead of serializing the rejected input
    return JSONResponse(
        status_code=422,
        content={"detail": "invalid_request"},
    )


@app.get("/api/compatibility")
def compatibility(
    settings: Annotated[Settings, Depends(get_settings)],
    registry: Annotated[TargetRegistry, Depends(get_target_registry)],
    project_id: Annotated[int, Query(gt=0)],
    environment_id: Annotated[int, Query(gt=0)],
    target_id: Annotated[UUID | None, Query()] = None,
) -> CompatibilityReport:
    """Report read evidence separately from registration and write permissions."""
    return check_compatibility(
        settings,
        registry,
        project_id,
        environment_id,
        target_id=target_id,
    )
