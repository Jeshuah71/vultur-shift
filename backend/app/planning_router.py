"""Expose bounded planning algorithms without executing transitions."""

import asyncio
from typing import Annotated, Literal, TypeVar

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from app.constraint_engine import ConstraintEngine
from app.constraint_models import ConstraintSet
from app.graph_models import StateGraph
from app.pairwise_coverage import PairInteraction
from app.pairwise_generator import generate_pairwise_suite
from app.sequence_generator import (
    MAX_CANDIDATE_ORDERS,
    MAX_SEQUENCE_LENGTH,
    generate_transition_sequences,
)
from app.state_generator import (
    MAX_CASES,
    MAX_FLAGS,
    BooleanStateSpace,
    ConfigurationState,
)
from app.state_graph import MAX_EDGES, build_state_graph

router = APIRouter(
    prefix="/api/planning",
    tags=["Planning"],
)

MAX_REQUEST_BYTES = 4096
MAX_CONSTRAINED_REQUEST_BYTES = 32768
MAX_REQUEST_SECONDS = 5

# JavaScript numbers cannot represent every signed 64-bit integer
# exactly. Restrict numeric browser-facing IDs to safe integers.
MAX_BROWSER_FLAG_ID = (1 << 53) - 1

FlagId = Annotated[
    int,
    Field(ge=1, le=MAX_BROWSER_FLAG_ID),
]


class StateSpaceRequest(BaseModel):
    """Declare which Boolean flags should be explored."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
    )

    flag_ids: list[FlagId] = Field(max_length=MAX_FLAGS)

    max_cases: int = Field(
        default=MAX_CASES,
        ge=1,
        le=MAX_CASES,
    )


class GraphRequest(StateSpaceRequest):
    """Generate a bounded graph with optional constraints."""

    max_nodes: int = Field(
        default=MAX_CASES,
        ge=0,
        le=MAX_CASES,
    )

    max_edges: int = Field(
        default=MAX_EDGES,
        ge=0,
        le=MAX_EDGES,
    )

    constraints: ConstraintSet = Field(
        default_factory=ConstraintSet,
    )


class StateResponse(BaseModel):
    """Public representation of a canonical configuration."""

    state_id: str
    assignments: tuple[tuple[int, bool], ...]


class StateSpaceResponse(BaseModel):
    flag_ids: tuple[int, ...]
    state_count: int
    states: list[StateResponse]


class EdgeResponse(BaseModel):
    """A possible directed transition, not an experimental result."""

    edge_id: str
    source_id: str
    target_id: str
    flag_id: int
    previous_value: bool
    new_value: bool
    status: Literal["possible"] = "possible"


class GraphResponse(BaseModel):
    flag_ids: tuple[int, ...]
    node_count: int
    edge_count: int
    nodes: list[StateResponse]
    edges: list[EdgeResponse]
    

class PairwiseRequest(StateSpaceRequest):
    """Generate a pairwise suite from a bounded Boolean space."""

    max_selected_states: int = Field(
        default=MAX_CASES,
        ge=0,
        le=MAX_CASES,
    )

    constraints: ConstraintSet = Field(
        default_factory=ConstraintSet,
    )


class PairwiseCoverageResponse(BaseModel):
    """Independent mathematical coverage, not execution coverage."""

    exhaustive_state_count: int
    feasible_state_count: int
    selected_state_count: int

    total_required_pairs: int
    total_covered_pairs: int

    required_pairs: list[PairInteraction]
    covered_pairs: list[PairInteraction]
    uncovered_pairs: list[PairInteraction]

    coverage_percentage: float | None
    reduction_percentage: float
    feasible_reduction_percentage: float | None


class PairwiseResponse(BaseModel):
    """A generated suite of candidate configurations."""

    flag_ids: tuple[int, ...]

    selected_states: list[StateResponse]

    coverage: PairwiseCoverageResponse

    algorithm: Literal["deterministic_greedy_set_cover"]

    optimality: Literal["not_proven"]


class ConstraintRequest(StateSpaceRequest):
    """Evaluate declarative rules against a Boolean state space."""

    constraints: ConstraintSet = Field(
        default_factory=ConstraintSet,
    )


class StateValidationResponse(BaseModel):
    """A configuration and its declared constraint evaluations."""

    state: StateResponse

    is_valid: bool

    satisfied_constraints: tuple[str, ...]

    violated_constraints: tuple[str, ...]


class ConstraintResponse(BaseModel):
    """Mathematical feasibility results, not execution evidence."""

    flag_ids: tuple[int, ...]

    total_state_count: int
    feasible_state_count: int
    rejected_state_count: int

    feasible_pair_count: int
    impossible_pair_count: int

    feasible_state_ids: list[str]

    feasible_pairs: list[PairInteraction]
    impossible_pairs: list[PairInteraction]

    evaluations: list[StateValidationResponse]
    

class SequenceRequest(GraphRequest):
    """Generate candidate paths between two canonical configurations."""

    initial_state_id: str = Field(
        min_length=73,
        max_length=73,
        pattern=r"^state-v1-[0-9a-f]{64}$",
    )

    target_state_id: str = Field(
        min_length=73,
        max_length=73,
        pattern=r"^state-v1-[0-9a-f]{64}$",
    )

    max_sequence_length: int = Field(
        default=MAX_SEQUENCE_LENGTH,
        ge=0,
        le=MAX_SEQUENCE_LENGTH,
    )

    max_candidate_orders: int = Field(
        default=MAX_CANDIDATE_ORDERS,
        ge=1,
        le=MAX_CANDIDATE_ORDERS,
    )


class CandidateSequenceResponse(BaseModel):
    """An ordered configuration path that has not been executed."""

    sequence_id: str

    initial_state_id: str
    target_state_id: str

    transition_count: int

    state_ids: tuple[str, ...]

    transitions: list[EdgeResponse]

    status: Literal["candidate"] = "candidate"


class SequenceResponse(BaseModel):
    """Bounded transition sequence generation results."""

    flag_ids: tuple[int, ...]

    initial_state_id: str
    target_state_id: str

    candidate_order_count: int
    blocked_order_count: int
    sequence_count: int

    status: Literal[
        "generated",
        "unchanged",
        "no_monotonic_path",
    ]

    sequences: list[CandidateSequenceResponse]
    

RequestModel = TypeVar("RequestModel", bound=BaseModel)


async def read_planning_request(
    request: Request,
    model: type[RequestModel],
    *,
    max_bytes: int = MAX_REQUEST_BYTES,
) -> RequestModel:
    """Bound request size before parsing untrusted JSON."""

    content_type = request.headers.get("content-type", "")
    media_type = content_type.split(";", 1)[0].strip().lower()

    if media_type != "application/json":
        raise HTTPException(
            status_code=415,
            detail="json_required",
        )

    body = bytearray()

    # Streaming avoids buffering an unrestricted request body.
    try:
        async with asyncio.timeout(MAX_REQUEST_SECONDS):
            async for chunk in request.stream():
                if len(body) + len(chunk) > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail="request_too_large",
                    )

                body.extend(chunk)

    except TimeoutError:
        raise HTTPException(
            status_code=408,
            detail="request_timeout",
        ) from None

    except ClientDisconnect:
        raise HTTPException(
            status_code=400,
            detail="request_disconnected",
        ) from None

    try:
        return model.model_validate_json(bytes(body))

    except ValidationError:
        # Do not expose rejected input in error responses.
        raise HTTPException(
            status_code=422,
            detail="invalid_request",
        ) from None


def serialize_state(
    state: ConfigurationState,
) -> StateResponse:
    """Convert an internal domain object into an API response."""

    return StateResponse(
        state_id=state.state_id,
        assignments=state.assignments,
    )


def generate_states(
    declaration: StateSpaceRequest,
) -> StateSpaceResponse:
    """Reuse F05 instead of duplicating state generation logic."""

    space = BooleanStateSpace(
        flag_ids=tuple(declaration.flag_ids),
        max_cases=declaration.max_cases,
    )

    return StateSpaceResponse(
        flag_ids=space.flag_ids,
        state_count=space.state_count,
        states=[
            serialize_state(state)
            for state in space
        ],
    )


def build_planning_graph(
    declaration: GraphRequest,
) -> StateGraph:
    """Construct the authoritative graph for planning operations."""

    space = BooleanStateSpace(
        flag_ids=tuple(declaration.flag_ids),
        max_cases=declaration.max_cases,
    )

    included_state_ids = None

    # Apply only explicitly declared constraints.
    if declaration.constraints.rules:
        constraint_result = ConstraintEngine(
            space,
            declaration.constraints,
        ).filter_states()

        included_state_ids = (
            constraint_result.feasible_state_ids
        )

    return build_state_graph(
        space,
        included_state_ids=included_state_ids,
        max_nodes=declaration.max_nodes,
        max_edges=declaration.max_edges,
    )
    

def generate_graph(
    declaration: GraphRequest,
) -> GraphResponse:
    """Reuse the canonical planning graph."""

    graph = build_planning_graph(declaration)

    nodes = [
        serialize_state(state)
        for state in graph.nodes.values()
    ]

    edges = [
        EdgeResponse(
            edge_id=edge.edge_id,
            source_id=edge.source_id,
            target_id=edge.target_id,
            flag_id=edge.flag_id,
            previous_value=edge.previous_value,
            new_value=edge.new_value,
            status=edge.status,
        )
        for edge in graph.iter_edges()
    ]

    return GraphResponse(
        flag_ids=graph.flag_ids,
        node_count=graph.node_count,
        edge_count=graph.edge_count,
        nodes=nodes,
        edges=edges,
    )
    
    
def generate_pairwise(
    declaration: PairwiseRequest,
) -> PairwiseResponse:
    """Generate and independently verify feasible pair interactions."""

    # Step 1: Construct the canonical Boolean configuration space.
    space = BooleanStateSpace(
        flag_ids=tuple(declaration.flag_ids),
        max_cases=declaration.max_cases,
    )

    # None represents the unrestricted state space.
    included_state_ids = None

    # Step 2: Apply declared constraints when present.
    if declaration.constraints.rules:
        constraint_engine = ConstraintEngine(
            space,
            declaration.constraints,
        )

        constraint_result = constraint_engine.filter_states()

        included_state_ids = (
            constraint_result.feasible_state_ids
        )

    # Step 3: Generate a smaller suite using greedy set cover.
    result = generate_pairwise_suite(
        space,
        included_state_ids=included_state_ids,
        max_selected_states=declaration.max_selected_states,
    )

    coverage = result.coverage

    # Step 4: Serialize the independently verified coverage.
    coverage_response = PairwiseCoverageResponse(
        exhaustive_state_count=coverage.exhaustive_state_count,
        feasible_state_count=coverage.feasible_state_count,
        selected_state_count=coverage.selected_state_count,
        total_required_pairs=coverage.total_required_pairs,
        total_covered_pairs=coverage.total_covered_pairs,
        required_pairs=sorted(coverage.required_pairs),
        covered_pairs=sorted(coverage.covered_pairs),
        uncovered_pairs=list(coverage.uncovered_pairs),
        coverage_percentage=coverage.coverage_percentage,
        reduction_percentage=coverage.reduction_percentage,
        feasible_reduction_percentage=(
            coverage.feasible_reduction_percentage
        ),
    )

    # Step 5: Return candidate configurations and mathematical coverage.
    return PairwiseResponse(
        flag_ids=space.flag_ids,
        selected_states=[
            serialize_state(state)
            for state in result.selected_states
        ],
        coverage=coverage_response,
        algorithm=result.algorithm,
        optimality=result.optimality,
    )
    
    
def evaluate_constraints(
    declaration: ConstraintRequest,
) -> ConstraintResponse:
    """Evaluate all configurations against declared rules."""

    # Step 1: Construct the canonical configuration space.
    space = BooleanStateSpace(
        flag_ids=tuple(declaration.flag_ids),
        max_cases=declaration.max_cases,
    )

    # Step 2: Initialize the existing F08 engine.
    engine = ConstraintEngine(
        space,
        declaration.constraints,
    )

    # Step 3: Evaluate every configuration.
    result = engine.filter_states()

    # Step 4: Preserve both feasible and rejected configurations.
    evaluations = [
        StateValidationResponse(
            state=serialize_state(row.state),
            is_valid=row.is_valid,
            satisfied_constraints=row.satisfied_constraints,
            violated_constraints=row.violated_constraints,
        )
        for row in result.evaluations
    ]

    # Step 5: Return deterministic, JSON-compatible results.
    return ConstraintResponse(
        flag_ids=space.flag_ids,
        total_state_count=result.total_state_count,
        feasible_state_count=result.feasible_state_count,
        rejected_state_count=result.rejected_state_count,
        feasible_pair_count=result.feasible_pair_count,
        impossible_pair_count=result.impossible_pair_count,
        feasible_state_ids=sorted(result.feasible_state_ids),
        feasible_pairs=sorted(result.feasible_pairs),
        impossible_pairs=sorted(result.impossible_pairs),
        evaluations=evaluations,
    )
    
    
def generate_sequences(
    declaration: SequenceRequest,
) -> SequenceResponse:
    """Generate bounded candidate orders from the canonical graph."""

    # Step 1: Reconstruct the graph using authoritative algorithms.
    graph = build_planning_graph(declaration)

    # Step 2: Generate possible monotonic transition sequences.
    result = generate_transition_sequences(
        graph,
        initial_state_id=declaration.initial_state_id,
        target_state_id=declaration.target_state_id,
        max_sequence_length=declaration.max_sequence_length,
        max_candidate_orders=declaration.max_candidate_orders,
    )

    # Step 3: Convert internal domain objects into API responses.
    sequences = [
        CandidateSequenceResponse(
            sequence_id=sequence.sequence_id,
            initial_state_id=sequence.initial_state_id,
            target_state_id=sequence.target_state_id,
            transition_count=sequence.transition_count,
            state_ids=sequence.state_ids,
            transitions=[
                EdgeResponse(
                    edge_id=edge.edge_id,
                    source_id=edge.source_id,
                    target_id=edge.target_id,
                    flag_id=edge.flag_id,
                    previous_value=edge.previous_value,
                    new_value=edge.new_value,
                    status=edge.status,
                )
                for edge in sequence.transitions
            ],
            status=sequence.status,
        )
        for sequence in result.sequences
    ]

    # Step 4: Preserve generated and blocked order counts.
    return SequenceResponse(
        flag_ids=graph.flag_ids,
        initial_state_id=declaration.initial_state_id,
        target_state_id=declaration.target_state_id,
        candidate_order_count=result.candidate_order_count,
        blocked_order_count=result.blocked_order_count,
        sequence_count=result.sequence_count,
        status=result.status,
        sequences=sequences,
    )
        

def request_schema(model: type[BaseModel]) -> dict:
    """Document manually streamed request bodies in OpenAPI."""

    schema = model.model_json_schema()
    definitions = schema.pop("$defs", {})

    def expand(value):
        # Inline the local definitions used by our nonrecursive models.
        if isinstance(value, list):
            return [expand(item) for item in value]

        if isinstance(value, dict):
            reference = value.get("$ref")

            if reference is not None:
                name = reference.removeprefix("#/$defs/")

                return {
                    **expand(definitions[name]),
                    **{
                        key: expand(item)
                        for key, item in value.items()
                        if key != "$ref"
                    },
                }

            return {
                key: expand(item)
                for key, item in value.items()
            }

        return value

    return {
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": expand(schema),
                }
            },
        }
    }

@router.post(
    "/states",
    response_model=StateSpaceResponse,
    openapi_extra=request_schema(StateSpaceRequest),
)
async def states(request: Request) -> StateSpaceResponse:
    declaration = await read_planning_request(
        request,
        StateSpaceRequest,
    )

    try:
        # Run synchronous planning outside the async event loop.
        return await run_in_threadpool(
            generate_states,
            declaration,
        )

    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="invalid_planning_request",
        ) from None


@router.post(
    "/graph",
    response_model=GraphResponse,
    openapi_extra=request_schema(GraphRequest),
)
async def graph(request: Request) -> GraphResponse:
    declaration = await read_planning_request(
        request,
        GraphRequest,
        max_bytes=MAX_CONSTRAINED_REQUEST_BYTES,
    )

    try:
        return await run_in_threadpool(
            generate_graph,
            declaration,
        )

    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="invalid_planning_request",
        ) from None


@router.post(
    "/pairwise",
    response_model=PairwiseResponse,
    openapi_extra=request_schema(PairwiseRequest),
)
async def pairwise(request: Request) -> PairwiseResponse:
    """Generate a bounded pairwise configuration suite."""

    declaration = await read_planning_request(
        request,
        PairwiseRequest,
        max_bytes=MAX_CONSTRAINED_REQUEST_BYTES,
    )

    try:
        return await run_in_threadpool(
            generate_pairwise,
            declaration,
        )

    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="invalid_planning_request",
        ) from None


@router.post(
    "/constraints",
    response_model=ConstraintResponse,
    openapi_extra=request_schema(ConstraintRequest),
)
async def constraints(
    request: Request,
) -> ConstraintResponse:
    """Evaluate bounded Boolean configuration constraints."""

    declaration = await read_planning_request(
        request,
        ConstraintRequest,
        max_bytes=MAX_CONSTRAINED_REQUEST_BYTES,
    )

    try:
        return await run_in_threadpool(
            evaluate_constraints,
            declaration,
        )

    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="invalid_planning_request",
        ) from None
        

@router.post(
    "/sequences",
    response_model=SequenceResponse,
    openapi_extra=request_schema(SequenceRequest),
)
async def sequences(
    request: Request,
) -> SequenceResponse:
    """Generate candidate transition sequences without executing them."""

    declaration = await read_planning_request(
        request,
        SequenceRequest,
        max_bytes=MAX_CONSTRAINED_REQUEST_BYTES,
    )

    try:
        return await run_in_threadpool(
            generate_sequences,
            declaration,
        )

    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="invalid_planning_request",
        ) from None
# Architecture:
# F05/F06 own the algorithms and domain representations.
# This router owns HTTP validation and response serialization.
# React owns visualization, not authoritative state generation.
#
# Planning does not establish authorization, observed behavior,
# transition safety or experimental coverage.