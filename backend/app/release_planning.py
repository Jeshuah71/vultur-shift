"""Context-bound observed paths, bounded BFS candidates and fresh validation."""

from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from typing import Literal, Self
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import Field, model_validator

from app.experiment_models import (
    Digest,
    ExperimentRecord,
    StateId,
    evidence_fingerprint,
)
from app.scenario_configuration import ScenarioModel
from app.scenario_identities import EvaluationContext
from app.sequence_generator import MAX_SEQUENCE_LENGTH
from app.state_generator import BooleanStateSpace
from app.state_graph import build_state_graph

MAX_PATH_RECORDS = 64
MAX_PLAN_BYTES = 256 * 1024

ASSUMPTIONS = (
    "Evidence capture and local storage are trusted, not authenticated.",
    "Configuration equality does not imply equal hidden application history.",
)
LIMITATIONS = (
    "Observed local experiments do not establish production safety or causation.",
    "Passing an edge in one history does not make it globally safe.",
    "A synthesized path requires a fresh complete run from its verified baseline.",
    "Live Flagsmith mutation and SDK identity evaluation remain unverified.",
)
PREREQUISITES = (
    "Resolve and approve the exact disposable instance/project/environment.",
    "Rebind the trusted target and verify the same fixture, workload and cohort.",
    "Enforce F29 authorization, F30 originals, F32 intent/attempt and atomic CAS.",
)
RECOVERY = (
    "Invoke F31 after execution ownership is durably handed off.",
    "Unknown mutating outcomes require quiescence verification and explicit recovery.",
    "Configuration restoration does not repair application data.",
)


class ReleaseStep(ScenarioModel):
    source_state_id: StateId
    target_state_id: StateId
    flag_id: int = Field(gt=0, le=(1 << 63) - 1)
    previous_value: bool
    new_value: bool
    evidence_ids: tuple[UUID, ...] = Field(min_length=1, max_length=MAX_PATH_RECORDS)

    @property
    def edge_id(self) -> str:
        return f"{self.source_state_id}->{self.target_state_id}"

    @model_validator(mode="after")
    def validate_step(self) -> Self:
        if (
            self.previous_value is self.new_value
            or self.source_state_id == self.target_state_id
        ):
            raise ValueError("Release step must change a Boolean flag")
        if len(set(self.evidence_ids)) != len(self.evidence_ids) or any(
            identifier.int == 0 for identifier in self.evidence_ids
        ):
            raise ValueError("Step evidence identifiers must be unique and non-nil")
        return self


class ReleasePath(ScenarioModel):
    schema_version: Literal["release-path-v1"] = "release-path-v1"
    plan_id: UUID
    candidate_plan_id: UUID | None = None
    status: Literal[
        "observed_complete",
        "candidate",
        "unreachable",
        "unchanged",
        "validated",
        "validation_failed",
        "unresolved",
    ]
    initial_state_id: StateId
    target_state_id: StateId
    target_id: UUID | None = None
    scope_fingerprint: Digest | None = None
    context_fingerprint: Digest | None = None
    cohort: EvaluationContext | None = None
    identity_fingerprint: Digest | None = None
    steps: tuple[ReleaseStep, ...] = Field(default=(), max_length=MAX_SEQUENCE_LENGTH)
    evidence_ids: tuple[UUID, ...] = Field(default=(), max_length=MAX_PATH_RECORDS + 1)
    validation_experiment_id: UUID | None = None
    reason: Literal[
        "existing_complete_passing_history",
        "local_passing_edges_only",
        "no_observed_route",
        "no_configuration_changes",
        "complete_rerun_passed",
        "complete_rerun_failed",
        "validation_evidence_mismatch",
        "validation_incomplete",
        "baseline_setup_required",
        "workload_interleaving_requires_preservation",
    ]
    algorithm: Literal["bounded_bfs_with_complete_history_candidates"] = (
        "bounded_bfs_with_complete_history_candidates"
    )
    safety_claim: Literal["local_observation_only"] = "local_observation_only"
    assumptions: tuple[str, ...] = ASSUMPTIONS
    limitations: tuple[str, ...] = LIMITATIONS
    prerequisites: tuple[str, ...] = PREREQUISITES
    recovery_considerations: tuple[str, ...] = RECOVERY

    @model_validator(mode="after")
    def validate_path(self) -> Self:
        if self.plan_id.int == 0 or any(
            identifier.int == 0 for identifier in self.evidence_ids
        ):
            raise ValueError("Plan identities must not be nil")
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("Plan evidence must be unique")
        reasons = {
            "observed_complete": {"existing_complete_passing_history"},
            "candidate": {"local_passing_edges_only"},
            "unreachable": {"no_observed_route"},
            "unchanged": {"no_configuration_changes"},
            "validated": {"complete_rerun_passed"},
            "validation_failed": {"complete_rerun_failed"},
            "unresolved": {
                "validation_evidence_mismatch",
                "validation_incomplete",
                "baseline_setup_required",
                "workload_interleaving_requires_preservation",
            },
        }
        if self.reason not in reasons[self.status]:
            raise ValueError("Plan status and reason disagree")
        if self.evidence_ids and any(
            value is None
            for value in (
                self.target_id,
                self.scope_fingerprint,
                self.context_fingerprint,
                self.cohort,
            )
        ):
            raise ValueError("Referenced evidence requires explicit context")
        if self.target_id is not None and self.target_id.int == 0:
            raise ValueError("Target identity must not be nil")
        if (self.cohort is not None and self.cohort.kind == "identity") != (
            self.identity_fingerprint is not None
        ):
            raise ValueError("Identity context requires its definition fingerprint")
        if self.validation_experiment_id is not None and (
            self.validation_experiment_id.int == 0
            or self.validation_experiment_id not in self.evidence_ids
        ):
            raise ValueError("Validation experiment requires matching provenance")
        current = self.initial_state_id
        for step in self.steps:
            if step.source_state_id != current or not set(step.evidence_ids) <= set(
                self.evidence_ids
            ):
                raise ValueError("Plan chain or evidence is inconsistent")
            current = step.target_state_id
        if self.status not in {"unreachable"} and current != self.target_state_id:
            raise ValueError("Plan does not reach its declared target")
        if self.status == "unreachable" and self.steps:
            raise ValueError("Unreachable result cannot contain a path")
        if self.status == "unchanged" and (
            self.steps or self.initial_state_id != self.target_state_id
        ):
            raise ValueError("Unchanged result requires identical endpoints")
        if self.status == "validated" and (
            self.validation_experiment_id is None or self.candidate_plan_id is None
        ):
            raise ValueError("Validated path requires fresh execution provenance")
        if (
            self.assumptions != ASSUMPTIONS
            or self.limitations != LIMITATIONS
            or self.prerequisites != PREREQUISITES
            or self.recovery_considerations != RECOVERY
        ):
            raise ValueError("Release safety context must not be overridden")
        if len(self.model_dump_json().encode("utf-8")) > MAX_PLAN_BYTES:
            raise ValueError("Release plan exceeds byte budget")
        return self


class PathRiskIndicators(ScenarioModel):
    plan_id: UUID
    experiment_count: int = Field(ge=0, le=MAX_PATH_RECORDS + 1)
    attempted_edge_ids: tuple[str, ...]
    confirmed_edge_ids: tuple[str, ...]
    passed_edge_ids: tuple[str, ...]
    failed_edge_ids: tuple[str, ...]
    uncertain_edge_ids: tuple[str, ...]
    untested_edge_ids: tuple[str, ...]
    conflicting_edge_ids: tuple[str, ...]
    missing_checkpoint_edge_ids: tuple[str, ...]
    latency_sample_count: int = Field(ge=0, le=MAX_PATH_RECORDS * 32)
    minimum_http_duration_seconds: float | None = Field(
        default=None, ge=0, allow_inf_nan=False
    )
    maximum_http_duration_seconds: float | None = Field(
        default=None, ge=0, allow_inf_nan=False
    )
    indicators: tuple[str, ...]
    interpretation: Literal["observations_not_risk_probabilities"] = (
        "observations_not_risk_probabilities"
    )


def _base_context(record: ExperimentRecord) -> tuple:
    return (
        record.target_id,
        record.scope_fingerprint,
        record.mode,
        record.cohort.model_dump_json(),
        record.identity_fingerprint,
        record.flag_ids,
        record.initial_state_id,
        record.baseline_fingerprint,
        record.workload_fingerprint,
        record.assertion_spec_fingerprint,
        record.invariant_spec_fingerprint,
    )


def _context_fingerprint(record: ExperimentRecord) -> str:
    return evidence_fingerprint(
        [
            str(value)
            for value in (
                *_base_context(record),
                tuple(
                    (item.operation_id, item.sequence) for item in record.http_results
                ),
            )
        ]
    )


def _records(records: tuple[ExperimentRecord, ...]) -> tuple[ExperimentRecord, ...]:
    if type(records) is not tuple or len(records) > MAX_PATH_RECORDS:
        raise ValueError("A bounded record tuple is required")
    selected = tuple(ExperimentRecord.model_validate(record) for record in records)
    if len({record.experiment_id for record in selected}) != len(selected):
        raise ValueError("Duplicate evidence records")
    if not selected:
        return ()
    # Prefer a complete declared workload as context anchor. A failed/uncertain
    # run can stop before later HTTP operations; its observed prefix is still
    # relevant negative evidence, never a source of affirmative passing edges.
    anchor = min(
        selected,
        key=lambda record: (
            -int(record.program_completed and record.workload_completed),
            -len(record.http_results),
            str(record.experiment_id),
        ),
    )
    layout = tuple((item.operation_id, item.sequence) for item in anchor.http_results)
    expected = _base_context(anchor)
    if any(
        not record.baseline_verified or _base_context(record) != expected
        for record in selected
    ):
        raise ValueError("Incompatible or unverified path evidence context")
    for record in selected:
        observed = tuple(
            (item.operation_id, item.sequence) for item in record.http_results
        )
        if (
            record.program_completed
            and record.workload_completed
            and observed != layout
        ) or observed != layout[: len(observed)]:
            raise ValueError("Incompatible observed workload interleaving")
    graph = build_state_graph(BooleanStateSpace(selected[0].flag_ids))
    edges = {edge.edge_id: edge for edge in graph.iter_edges()}
    for record in selected:
        if record.initial_state_id not in graph.nodes:
            raise ValueError("Unknown initial state")
        previous = record.initial_state_id
        uncertain_seen = False
        for item in record.transitions:
            canonical = edges.get(item.edge_id)
            if (
                canonical is None
                or item.source_state_id != previous
                or uncertain_seen
                or (item.flag_id, item.previous_value, item.new_value)
                != (canonical.flag_id, canonical.previous_value, canonical.new_value)
            ):
                raise ValueError("Fabricated or discontinuous transition evidence")
            previous = item.target_state_id
            uncertain_seen = item.status != "confirmed"
        if record.final_configuration_verified and (
            uncertain_seen or previous != record.final_state_id
        ):
            raise ValueError("Final configuration contradicts observed transitions")
    return (
        anchor,
        *sorted(
            (r for r in selected if r is not anchor),
            key=lambda record: str(record.experiment_id),
        ),
    )


def _positive(record: ExperimentRecord) -> bool:
    return bool(
        record.execution == "completed"
        and record.recovery == "verified"
        and record.application_reset == "verified"
        and record.baseline_verified
        and record.program_completed
        and record.workload_completed
        and record.final_configuration_verified
        and record.final_business_fingerprint
        and record.invariants
        and record.http_results
        and all(item.status == "confirmed" for item in record.transitions)
        and all(item.outcome == "passed" for item in record.invariants)
        and all(item.status == "completed" for item in record.http_results)
    )


def _step(item, evidence_ids: tuple[UUID, ...]) -> ReleaseStep:
    return ReleaseStep(
        source_state_id=item.source_state_id,
        target_state_id=item.target_state_id,
        flag_id=item.flag_id,
        previous_value=item.previous_value,
        new_value=item.new_value,
        evidence_ids=tuple(sorted(evidence_ids, key=str)),
    )


def plan_candidate(
    records: tuple[ExperimentRecord, ...], initial_state_id: str, target_state_id: str
) -> ReleasePath:
    """BFS over explicit passing edges, with observed complete-history fallback.

    Full passing history prefixes are not promoted to globally passing edges.
    Their original complete sequence may still be proposed with that history's
    provenance. No result is freshly validated merely because search found it.
    """
    selected = _records(records)
    anchor = selected[0] if selected else None
    graph = build_state_graph(BooleanStateSpace(anchor.flag_ids)) if anchor else None
    if graph is not None and (
        initial_state_id not in graph.nodes or target_state_id not in graph.nodes
    ):
        raise ValueError("Requested endpoint is outside selected configuration space")
    by_edge = defaultdict(list)
    edge_items = {}
    for record in selected:
        if _positive(record):
            for item in record.transitions:
                if item.observation == "passed":
                    by_edge[item.edge_id].append(record.experiment_id)
                    edge_items[item.edge_id] = item
    adjacency = defaultdict(list)
    for edge_id, item in edge_items.items():
        adjacency[item.source_state_id].append((item.target_state_id, edge_id))
    queue = deque([(initial_state_id, ())])
    seen = {initial_state_id}
    candidate = None
    while queue:
        current, route = queue.popleft()
        if current == target_state_id:
            candidate = route
            break
        if len(route) == MAX_SEQUENCE_LENGTH:
            continue
        for following, edge_id in sorted(adjacency[current]):
            if following not in seen:
                seen.add(following)
                queue.append((following, (*route, edge_id)))
    complete = [
        record
        for record in selected
        if _positive(record)
        and record.initial_state_id == initial_state_id
        and record.final_state_id == target_state_id
    ]
    best = (
        min(
            complete,
            key=lambda r: (
                len(r.transitions),
                tuple(t.edge_id for t in r.transitions),
                str(r.experiment_id),
            ),
        )
        if complete
        else None
    )
    if initial_state_id == target_state_id:
        steps, status, reason = (), "unchanged", "no_configuration_changes"
    elif best is not None and (
        candidate is None or len(best.transitions) <= len(candidate)
    ):
        steps = tuple(_step(item, (best.experiment_id,)) for item in best.transitions)
        status, reason = "observed_complete", "existing_complete_passing_history"
    elif candidate is not None:
        steps = tuple(
            _step(edge_items[edge_id], tuple(by_edge[edge_id])) for edge_id in candidate
        )
        status, reason = "candidate", "local_passing_edges_only"
    else:
        steps, status, reason = (), "unreachable", "no_observed_route"
    # Preserve the entire compatible evidence set, including failed/uncertain
    # histories. Step references identify affirmative provenance; plan-level
    # references also preserve the negative evidence needed by later risk queries.
    evidence_ids = tuple(sorted((record.experiment_id for record in selected), key=str))
    context_hash = _context_fingerprint(anchor) if anchor else None
    identity = evidence_fingerprint(
        {
            "context": context_hash,
            "initial": initial_state_id,
            "target": target_state_id,
            "steps": [step.model_dump(mode="json") for step in steps],
            "evidence": [str(identifier) for identifier in evidence_ids],
            "status": status,
        }
    )
    return ReleasePath(
        plan_id=uuid5(NAMESPACE_URL, "vultur-release-v1:" + identity),
        status=status,
        initial_state_id=initial_state_id,
        target_state_id=target_state_id,
        target_id=anchor.target_id if anchor else None,
        scope_fingerprint=anchor.scope_fingerprint if anchor else None,
        context_fingerprint=context_hash,
        cohort=anchor.cohort if anchor else None,
        identity_fingerprint=anchor.identity_fingerprint if anchor else None,
        steps=steps,
        evidence_ids=evidence_ids,
        reason=reason,
    )


def shortest_tested_path(
    records: tuple[ExperimentRecord, ...], initial_state_id: str, target_state_id: str
) -> ReleasePath:
    return plan_candidate(records, initial_state_id, target_state_id)


async def revalidate_path(
    path: ReleasePath,
    records: tuple[ExperimentRecord, ...],
    execute: Callable[[ReleasePath], Awaitable[ExperimentRecord]],
) -> ReleasePath:
    """Execute a whole path through a trusted callback, never arbitrary code.

    The API must select the callback itself. Metadata validates consistency,
    not whether an untrusted caller fabricated an execution or its provenance.
    """
    path = ReleasePath.model_validate(path)
    selected = _records(records)
    expected = plan_candidate(selected, path.initial_state_id, path.target_state_id)
    if path.model_dump_json() != expected.model_dump_json() or not callable(execute):
        raise ValueError("Plan does not match supplied evidence")
    if not selected or path.status == "unreachable":
        return path
    if any(
        record.program_completed
        and any(
            operation.sequence
            <= max((step.sequence for step in record.transitions), default=0)
            for operation in record.http_results
        )
        for record in selected
    ):
        # A suffix-workload rerun cannot validate an originally interleaved
        # experiment. Reordering requests can change pending/settled semantics.
        # Refuse before invoking execution rather than silently change history.
        return ReleasePath.model_validate(
            path.model_copy(
                update={
                    "plan_id": uuid5(
                        path.plan_id, "interleaving-requires-preservation"
                    ),
                    "candidate_plan_id": path.plan_id,
                    "status": "unresolved",
                    "reason": "workload_interleaving_requires_preservation",
                }
            )
        )
    if path.initial_state_id != selected[0].initial_state_id:
        return path.model_copy(
            update={
                "plan_id": uuid5(path.plan_id, "baseline-setup-required"),
                "candidate_plan_id": path.plan_id,
                "status": "unresolved",
                "reason": "baseline_setup_required",
            }
        )
    try:
        record = ExperimentRecord.model_validate(await execute(path))
    except Exception:
        return path.model_copy(
            update={
                "plan_id": uuid5(path.plan_id, "validation-incomplete"),
                "candidate_plan_id": path.plan_id,
                "status": "unresolved",
                "reason": "validation_incomplete",
            }
        )
    observed_steps = tuple(
        (
            item.source_state_id,
            item.target_state_id,
            item.flag_id,
            item.previous_value,
            item.new_value,
        )
        for item in record.transitions
    )
    expected_steps = tuple(
        (
            item.source_state_id,
            item.target_state_id,
            item.flag_id,
            item.previous_value,
            item.new_value,
        )
        for item in path.steps
    )
    matching = bool(
        _base_context(record) == _base_context(selected[0])
        and record.experiment_id not in {r.experiment_id for r in selected}
        and observed_steps == expected_steps
        and record.final_state_id == path.target_state_id
        and all(item.sequence > len(path.steps) for item in record.http_results)
    )
    status, reason = "unresolved", "validation_evidence_mismatch"
    if matching and _positive(record):
        status, reason = "validated", "complete_rerun_passed"
    elif (
        matching
        and record.program_completed
        and record.workload_completed
        and record.final_configuration_verified
        and record.recovery == "verified"
        and all(item.outcome != "unevaluable" for item in record.invariants)
        and all(
            item.request_outcome == "response_received" for item in record.http_results
        )
        and (
            any(item.outcome == "violated" for item in record.invariants)
            or any(item.status == "assertion_failed" for item in record.http_results)
        )
    ):
        status, reason = "validation_failed", "complete_rerun_failed"
    elif matching:
        reason = "validation_incomplete"
    return ReleasePath.model_validate(
        path.model_copy(
            update={
                "plan_id": uuid5(path.plan_id, str(record.experiment_id)),
                "candidate_plan_id": path.plan_id,
                "status": status,
                "reason": reason,
                "validation_experiment_id": record.experiment_id,
                "evidence_ids": tuple(
                    sorted(set(path.evidence_ids) | {record.experiment_id}, key=str)
                ),
            }
        )
    )


def assess_path_risk(
    path: ReleasePath, records: tuple[ExperimentRecord, ...]
) -> PathRiskIndicators:
    path = ReleasePath.model_validate(path)
    if type(records) is not tuple or len(records) > MAX_PATH_RECORDS + 1:
        raise ValueError("A bounded risk record tuple is required")
    raw = tuple(ExperimentRecord.model_validate(record) for record in records)
    if len({record.experiment_id for record in raw}) != len(raw):
        raise ValueError("Duplicate risk evidence records")
    children = tuple(
        record
        for record in raw
        if record.experiment_id == path.validation_experiment_id
    )
    originals = tuple(
        record
        for record in raw
        if record.experiment_id != path.validation_experiment_id
    )
    selected = _records(originals)
    if selected and path.context_fingerprint != _context_fingerprint(selected[0]):
        raise ValueError("Risk evidence context differs from plan")
    if children:
        child = _records(children)[0]
        expected = tuple(
            (
                item.source_state_id,
                item.target_state_id,
                item.flag_id,
                item.previous_value,
                item.new_value,
            )
            for item in path.steps
        )
        observed = tuple(
            (
                item.source_state_id,
                item.target_state_id,
                item.flag_id,
                item.previous_value,
                item.new_value,
            )
            for item in child.transitions
        )
        if (
            not selected
            or _base_context(child) != _base_context(selected[0])
            or observed != expected[: len(observed)]
            or len(observed) > len(expected)
            or (
                child.final_configuration_verified
                and child.final_state_id != path.target_state_id
            )
            or any(item.sequence <= len(path.steps) for item in child.http_results)
        ):
            raise ValueError(
                "Validation risk evidence does not match planned execution"
            )
        # A shorter complete rerun shifts HTTP slots. It is evaluated against
        # the exact planned prefix and base context, not mixed into the original
        # edge graph as if its old workload positions had been observed.
        selected = (*selected, child)
    planned = {step.edge_id for step in path.steps}
    attempted, confirmed, passed, failed, uncertain = set(), set(), set(), set(), set()
    for record in selected:
        for item in record.transitions:
            if item.edge_id not in planned:
                continue
            attempted.add(item.edge_id)
            if item.status != "confirmed":
                uncertain.add(item.edge_id)
                continue
            confirmed.add(item.edge_id)
            if _positive(record) and item.observation == "passed":
                passed.add(item.edge_id)
            if item.observation == "failed" and (
                any(i.outcome == "violated" for i in record.invariants)
                or any(h.status == "assertion_failed" for h in record.http_results)
            ):
                failed.add(item.edge_id)
    untested, conflicts, missing = (
        planned - attempted,
        passed & failed,
        confirmed - passed - failed,
    )
    indicators = ["limited_local_evidence"]
    for condition, indicator in (
        (bool(conflicts), "conflicting_history_observations"),
        (bool(uncertain), "uncertain_attempts"),
        (bool(untested), "untested_edges"),
        (bool(missing), "missing_business_checkpoints"),
        (path.status != "validated", "no_fresh_complete_path_validation"),
        (
            path.validation_experiment_id is not None and not children,
            "validation_evidence_missing",
        ),
    ):
        if condition:
            indicators.append(indicator)
    durations = [
        item.duration_seconds for record in selected for item in record.http_results
    ]
    return PathRiskIndicators(
        plan_id=path.plan_id,
        experiment_count=len(selected),
        attempted_edge_ids=tuple(sorted(attempted)),
        confirmed_edge_ids=tuple(sorted(confirmed)),
        passed_edge_ids=tuple(sorted(passed)),
        failed_edge_ids=tuple(sorted(failed)),
        uncertain_edge_ids=tuple(sorted(uncertain)),
        untested_edge_ids=tuple(sorted(untested)),
        conflicting_edge_ids=tuple(sorted(conflicts)),
        missing_checkpoint_edge_ids=tuple(sorted(missing)),
        latency_sample_count=len(durations),
        minimum_http_duration_seconds=min(durations) if durations else None,
        maximum_http_duration_seconds=max(durations) if durations else None,
        indicators=tuple(indicators),
    )
