"""Bounded local controlled-fixture execution and read-only evidence APIs."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from app.experiment_comparison import ComparisonResult, compare_experiments
from app.experiment_history import ExperimentHistoryError, ExperimentPage
from app.experiment_lab import SCENARIOS, ControlledExperimentLab, ExperimentLabError
from app.experiment_models import ExperimentRecord
from app.planning_router import read_planning_request, request_schema
from app.state_generator import BooleanStateSpace
from app.state_graph import build_state_graph
from app.transition_coverage import TransitionCoverage, summarize_transition_coverage

router = APIRouter(prefix="/api/experiments", tags=["Controlled experiments"])
LOCAL_HOSTS = {"127.0.0.1:8002", "localhost:8002"}
LOCAL_ORIGINS = {
    "http://127.0.0.1:8002",
    "http://localhost:8002",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
}


class RunRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    scenario_id: Literal["bank-schema-first", "bank-engine-first"]


class CompareRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    left_id: UUID
    right_id: UUID


class CoverageRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    experiment_ids: list[UUID] = Field(min_length=1, max_length=50)


def _lab(request: Request) -> ControlledExperimentLab:
    lab = getattr(request.app.state, "experiment_lab", None)
    if (
        type(lab) is not ControlledExperimentLab
        or lab.registry is not request.app.state.target_registry
    ):
        raise HTTPException(503, "controlled_lab_not_configured")
    return lab


def _local_write(request: Request) -> None:
    hosts = request.headers.getlist("host")
    origins = request.headers.getlist("origin")
    if (
        len(hosts) != 1
        or hosts[0] not in LOCAL_HOSTS
        or len(origins) > 1
        or (origins and origins[0] not in LOCAL_ORIGINS)
        or request.headers.get("sec-fetch-site") == "cross-site"
    ):
        raise HTTPException(403, "unapproved_origin")


def _history_error(error: ExperimentHistoryError):
    status = (
        422
        if error.code == "invalid_history_selector"
        else (
            404
            if error.code in {"experiment_not_found", "comparison_not_found"}
            else 503
        )
    )
    raise HTTPException(status, error.code) from None


@router.get("/capabilities")
def capabilities(request: Request):
    return {
        "mode": "controlled",
        "live_integration": "unverified",
        "live_writes": False,
        "enabled": type(getattr(request.app.state, "experiment_lab", None))
        is ControlledExperimentLab,
        "scenario_ids": SCENARIOS,
    }


@router.post(
    "", response_model=ExperimentRecord, openapi_extra=request_schema(RunRequest)
)
async def run(request: Request):
    _local_write(request)
    lab = _lab(request)
    declaration = await read_planning_request(request, RunRequest)
    try:
        return await lab.run(declaration.scenario_id)
    except ExperimentLabError as error:
        raise HTTPException(
            409 if error.code == "experiment_busy" else 503, error.code
        ) from None
    except ExperimentHistoryError as error:
        _history_error(error)


@router.get("", response_model=ExperimentPage)
def history(
    request: Request,
    limit: int = Query(default=20, ge=1, le=50),
    after: UUID | None = None,
):
    try:
        return _lab(request).history.list(limit=limit, after=after)
    except ExperimentHistoryError as error:
        _history_error(error)


@router.post(
    "/compare",
    response_model=ComparisonResult,
    openapi_extra=request_schema(CompareRequest),
)
async def compare(request: Request):
    _local_write(request)
    lab = _lab(request)
    declaration = await read_planning_request(request, CompareRequest)
    try:
        result = compare_experiments(
            lab.history.get(declaration.left_id), lab.history.get(declaration.right_id)
        )
        lab.history.save_comparison(result)
        return result
    except ExperimentHistoryError as error:
        _history_error(error)


@router.post(
    "/coverage",
    response_model=TransitionCoverage,
    openapi_extra=request_schema(CoverageRequest),
)
async def coverage(request: Request):
    _local_write(request)
    lab = _lab(request)
    declaration = await read_planning_request(request, CoverageRequest)
    if len(set(declaration.experiment_ids)) != len(declaration.experiment_ids):
        raise HTTPException(422, "duplicate_experiment_ids")
    try:
        records = tuple(
            lab.history.get(identifier) for identifier in declaration.experiment_ids
        )
        graph = build_state_graph(BooleanStateSpace(records[0].flag_ids))
        return summarize_transition_coverage(graph, records)
    except ExperimentHistoryError as error:
        _history_error(error)
    except ValueError:
        raise HTTPException(422, "incomparable_coverage_context") from None


@router.get("/comparisons/{comparison_id}", response_model=ComparisonResult)
def comparison(request: Request, comparison_id: UUID):
    try:
        return _lab(request).history.get_comparison(comparison_id)
    except ExperimentHistoryError as error:
        _history_error(error)


@router.get("/{experiment_id}", response_model=ExperimentRecord)
def detail(request: Request, experiment_id: UUID):
    try:
        return _lab(request).history.get(experiment_id)
    except ExperimentHistoryError as error:
        _history_error(error)
