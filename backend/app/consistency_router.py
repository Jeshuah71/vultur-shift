"""Only fixed controlled multi-instance fixtures, never arbitrary destinations."""

from uuid import UUID

from fastapi import APIRouter, Query, Request

from app.consistency_models import ConsistencyReport, ConsistencyRequest
from app.consistency_service import ConsistencyService
from app.experiment_lab import ExperimentLabError
from app.experiment_manifests import IntelligenceError
from app.experiment_router import _lab, _local_write
from app.intelligence_router import _error
from app.planning_router import read_planning_request, request_schema

router = APIRouter(prefix="/api/consistency", tags=["Controlled consistency"])


@router.post(
    "/experiments",
    response_model=ConsistencyReport,
    openapi_extra=request_schema(ConsistencyRequest),
)
async def run(request: Request):
    _local_write(request)
    lab = _lab(request)
    declaration = await read_planning_request(request, ConsistencyRequest)
    try:
        return await ConsistencyService(lab).run(declaration)
    except (IntelligenceError, ExperimentLabError, ValueError) as error:
        _error(error)


@router.get("/experiments/{identifier}", response_model=ConsistencyReport)
def detail(request: Request, identifier: UUID):
    try:
        return ConsistencyService(_lab(request)).get(identifier)
    except IntelligenceError as error:
        _error(error)


@router.get("/experiments")
def history(
    request: Request,
    limit: int = Query(default=20, ge=1, le=50),
    after: UUID | None = None,
):
    try:
        return ConsistencyService(_lab(request)).list(limit=limit, after=after)
    except (IntelligenceError, ValueError) as error:
        _error(error)
