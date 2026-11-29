"""Bounded fault intelligence and passive release planning APIs."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.experiment_diff import ExperimentDiff, diff_experiments
from app.experiment_history import ExperimentHistoryError
from app.experiment_lab import ExperimentLabError
from app.experiment_manifests import IntelligenceError
from app.experiment_models import StateId
from app.experiment_router import _history_error, _lab, _local_write
from app.failure_fingerprints import (
    FailureFingerprint,
    FailureGroups,
    fingerprint_experiment,
    group_failures,
)
from app.fault_intelligence import (
    FaultIntelligenceService,
    MinimizationReport,
    ReplayReport,
)
from app.planning_router import read_planning_request, request_schema
from app.release_planning import PathRiskIndicators, ReleasePath
from app.release_service import ReleasePlanningService
from app.remote_config_testing import (
    RemoteCandidate,
    RemoteConfigReport,
    RemoteConfigService,
    RemoteReportDiff,
    diff_remote_reports,
)

router = APIRouter(
    prefix="/api/experiments", tags=["Fault intelligence and release plans"]
)


class EmptyRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class RecordSelection(EmptyRequest):
    experiment_ids: list[UUID] = Field(min_length=1, max_length=50)


class DiffRequest(EmptyRequest):
    left_id: UUID
    right_id: UUID


class ReductionRequest(EmptyRequest):
    max_attempts: int = Field(default=12, ge=1, le=16)
    max_seconds: int = Field(default=30, ge=1, le=60)


class PathRequest(RecordSelection):
    initial_state_id: StateId
    target_state_id: StateId


class RemoteRequest(EmptyRequest):
    feature: Literal["credit_limit", "policy_label", "lab_switch", "nullable_policy"]
    candidates: list[RemoteCandidate] = Field(min_length=1, max_length=8)


class RemoteDiffRequest(DiffRequest):
    left_case: int = Field(default=0, ge=0, le=7)
    right_case: int = Field(default=0, ge=0, le=7)


def _error(error):
    if isinstance(error, ExperimentHistoryError):
        _history_error(error)
    if isinstance(error, (IntelligenceError, ExperimentLabError)):
        code = error.code
        missing = {"intelligence_not_found"}
        invalid = {
            "invalid_intelligence_identifier",
            "invalid_reduction_budget",
            "invalid_remote_candidates",
            "invalid_release_evidence_selection",
        }
        conflict = {
            "replay_context_mismatch",
            "source_not_replayable",
            "source_has_no_reproducible_failure",
            "experiment_busy",
            "intelligence_conflict",
        }
        status = (
            404
            if code in missing
            else 422
            if code in invalid
            else 409
            if code in conflict
            else 503
        )
        raise HTTPException(status, code) from None
    if isinstance(error, ValueError):
        raise HTTPException(422, "invalid_intelligence_request") from None
    raise HTTPException(503, "intelligence_unavailable") from None


@router.get("/{experiment_id}/fingerprint", response_model=FailureFingerprint)
def fingerprint(request: Request, experiment_id: UUID):
    try:
        return fingerprint_experiment(_lab(request).history.get(experiment_id))
    except (IntelligenceError, ExperimentHistoryError, ValueError) as error:
        _error(error)


@router.post(
    "/failures/group",
    response_model=FailureGroups,
    openapi_extra=request_schema(RecordSelection),
)
async def groups(request: Request):
    _local_write(request)
    lab = _lab(request)
    declaration = await read_planning_request(request, RecordSelection)
    try:
        records = ReleasePlanningService(lab).records(declaration.experiment_ids)
        return group_failures(records)
    except (IntelligenceError, ExperimentHistoryError, ValueError) as error:
        _error(error)


@router.post(
    "/diff", response_model=ExperimentDiff, openapi_extra=request_schema(DiffRequest)
)
async def differences(request: Request):
    _local_write(request)
    lab = _lab(request)
    declaration = await read_planning_request(request, DiffRequest)
    try:
        left, right = (
            lab.history.get(declaration.left_id),
            lab.history.get(declaration.right_id),
        )
        scenarios = []
        for identifier in (declaration.left_id, declaration.right_id):
            try:
                scenarios.append(lab.intelligence.get_manifest(identifier).scenario)
            except IntelligenceError as error:
                if error.code != "intelligence_not_found":
                    raise
                scenarios.append(None)
        return diff_experiments(
            left, right, left_scenario=scenarios[0], right_scenario=scenarios[1]
        )
    except (IntelligenceError, ExperimentHistoryError, ValueError) as error:
        _error(error)


@router.post(
    "/{experiment_id}/replay",
    response_model=ReplayReport,
    openapi_extra=request_schema(EmptyRequest),
)
async def replay(request: Request, experiment_id: UUID):
    _local_write(request)
    lab = _lab(request)
    await read_planning_request(request, EmptyRequest)
    try:
        return await FaultIntelligenceService(lab).replay(experiment_id)
    except (
        IntelligenceError,
        ExperimentLabError,
        ExperimentHistoryError,
        ValueError,
    ) as error:
        _error(error)


@router.get("/replays/{identifier}", response_model=ReplayReport)
def replay_report(request: Request, identifier: UUID):
    try:
        return _lab(request).intelligence.get_artifact(
            identifier, "replay", ReplayReport
        )
    except IntelligenceError as error:
        _error(error)


@router.post(
    "/{experiment_id}/minimize",
    response_model=MinimizationReport,
    openapi_extra=request_schema(ReductionRequest),
)
async def minimize(request: Request, experiment_id: UUID):
    _local_write(request)
    lab = _lab(request)
    declaration = await read_planning_request(request, ReductionRequest)
    try:
        return await FaultIntelligenceService(lab).minimize(
            experiment_id, **declaration.model_dump()
        )
    except (
        IntelligenceError,
        ExperimentLabError,
        ExperimentHistoryError,
        ValueError,
    ) as error:
        _error(error)


@router.get("/minimizations/{identifier}", response_model=MinimizationReport)
def minimization_report(request: Request, identifier: UUID):
    try:
        return _lab(request).intelligence.get_artifact(
            identifier, "minimization", MinimizationReport
        )
    except IntelligenceError as error:
        _error(error)


@router.post(
    "/release-plans",
    response_model=ReleasePath,
    openapi_extra=request_schema(PathRequest),
)
@router.post(
    "/shortest-path",
    response_model=ReleasePath,
    openapi_extra=request_schema(PathRequest),
)
async def plan(request: Request):
    _local_write(request)
    lab = _lab(request)
    declaration = await read_planning_request(request, PathRequest)
    try:
        return ReleasePlanningService(lab).plan(
            declaration.experiment_ids,
            declaration.initial_state_id,
            declaration.target_state_id,
        )
    except (IntelligenceError, ExperimentHistoryError, ValueError) as error:
        _error(error)


@router.get("/release-plans/{identifier}", response_model=ReleasePath)
def plan_detail(request: Request, identifier: UUID):
    try:
        return ReleasePlanningService(_lab(request)).get(identifier)
    except (IntelligenceError, ExperimentHistoryError, ValueError) as error:
        _error(error)


@router.post(
    "/release-plans/{identifier}/validate",
    response_model=ReleasePath,
    openapi_extra=request_schema(EmptyRequest),
)
async def validate_plan(request: Request, identifier: UUID):
    _local_write(request)
    lab = _lab(request)
    await read_planning_request(request, EmptyRequest)
    try:
        return await ReleasePlanningService(lab).validate(identifier)
    except (
        IntelligenceError,
        ExperimentLabError,
        ExperimentHistoryError,
        ValueError,
    ) as error:
        _error(error)


@router.get("/release-plans/{identifier}/risk", response_model=PathRiskIndicators)
def risk(request: Request, identifier: UUID):
    try:
        return ReleasePlanningService(_lab(request)).risk(identifier)
    except (IntelligenceError, ExperimentHistoryError, ValueError) as error:
        _error(error)


@router.get("/release-plans/{identifier}/export")
def export(
    request: Request,
    identifier: UUID,
    format: Literal["json", "markdown"] = Query(default="json"),
):
    try:
        content = ReleasePlanningService(_lab(request)).export(identifier, format)
        extension, media = (
            ("json", "application/json")
            if format == "json"
            else ("md", "text/markdown")
        )
        return Response(
            content,
            media_type=media,
            headers={
                "Content-Disposition": (
                    f'attachment; filename="vultur-release-{identifier}.{extension}"'
                )
            },
        )
    except (IntelligenceError, ExperimentHistoryError, ValueError) as error:
        _error(error)


@router.post(
    "/remote-config",
    response_model=RemoteConfigReport,
    openapi_extra=request_schema(RemoteRequest),
)
async def remote_config(request: Request):
    _local_write(request)
    lab = _lab(request)
    declaration = await read_planning_request(request, RemoteRequest)
    try:
        return await RemoteConfigService(lab).run(
            declaration.feature, tuple(declaration.candidates)
        )
    except (
        IntelligenceError,
        ExperimentLabError,
        ExperimentHistoryError,
        ValueError,
    ) as error:
        _error(error)


@router.get("/remote-config/{identifier}", response_model=RemoteConfigReport)
def remote_report(request: Request, identifier: UUID):
    try:
        return _lab(request).intelligence.get_artifact(
            identifier, "remote_config", RemoteConfigReport
        )
    except IntelligenceError as error:
        _error(error)


@router.post(
    "/remote-config/diff",
    response_model=RemoteReportDiff,
    openapi_extra=request_schema(RemoteDiffRequest),
)
async def remote_differences(request: Request):
    _local_write(request)
    lab = _lab(request)
    declaration = await read_planning_request(request, RemoteDiffRequest)
    try:
        left = lab.intelligence.get_artifact(
            declaration.left_id, "remote_config", RemoteConfigReport
        )
        right = lab.intelligence.get_artifact(
            declaration.right_id, "remote_config", RemoteConfigReport
        )
        return diff_remote_reports(
            left,
            right,
            left_case=declaration.left_case,
            right_case=declaration.right_case,
        )
    except (IntelligenceError, ValueError) as error:
        _error(error)
