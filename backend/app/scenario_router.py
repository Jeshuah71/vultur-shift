"""Declare/validate against F13; execution remains fixed-fixture-only."""

from fastapi import APIRouter, HTTPException, Request

from app.experiment_history import ExperimentHistoryError
from app.experiment_lab import ExperimentLabError
from app.experiment_models import ExperimentRecord
from app.experiment_router import _lab, _local_write
from app.intelligence_router import _error
from app.planning_router import read_planning_request, request_schema
from app.scenario_models import ScenarioDefinition
from app.scenario_validation import validate_scenario

router = APIRouter(prefix="/api/scenarios", tags=["Scenario declarations"])


@router.get("/templates/{scenario_id}", response_model=ScenarioDefinition)
def template(request: Request, scenario_id: str):
    for scenario in _lab(request).scenarios:
        if scenario.scenario_id == scenario_id:
            return scenario
    raise HTTPException(404, "unknown_scenario")


@router.post("/validate", openapi_extra=request_schema(ScenarioDefinition))
async def validate(request: Request):
    _local_write(request)
    declaration = await read_planning_request(
        request, ScenarioDefinition, max_bytes=65536
    )
    try:
        result = validate_scenario(declaration, request.app.state.target_registry)
        return {
            "scenario_id": result.scenario.scenario_id,
            "valid": True,
            "authorized": False,
            "experimentally_safe": False,
        }
    except ValueError:
        raise HTTPException(422, "invalid_scenario") from None


@router.post(
    "/run",
    response_model=ExperimentRecord,
    openapi_extra=request_schema(ScenarioDefinition),
)
async def run(request: Request):
    _local_write(request)
    lab = _lab(request)
    declaration = await read_planning_request(
        request, ScenarioDefinition, max_bytes=65536
    )
    # A valid user YAML document is not execution authorization. Only exact
    # server-owned fixtures can select the already-authorized controlled runner.
    for scenario in lab.scenarios:
        if scenario == declaration:
            try:
                return await lab.run(scenario.scenario_id)
            except (ExperimentLabError, ExperimentHistoryError) as error:
                _error(error)
    raise HTTPException(422, "unsupported_execution_declaration")
