"""Pure fail-closed local release gates; this module never deploys or writes."""

from typing import Literal
from uuid import UUID

from pydantic import Field

from app.experiment_models import ExperimentRecord
from app.scenario_configuration import ScenarioModel


class GatePolicy(ScenarioModel):
    schema_version: Literal["gate-v1"] = "gate-v1"
    min_confirmed_transitions: int = Field(default=1, ge=0, le=16)
    min_http_results: int = Field(default=1, ge=1, le=32)
    min_invariant_checks: int = Field(default=1, ge=1, le=128)
    require_live_verification: bool = False


class GateResult(ScenarioModel):
    experiment_id: UUID
    decision: Literal["passed", "failed", "uncertain", "unverified"]
    exit_code: Literal[0, 1, 3, 4]
    reasons: tuple[str, ...]
    mode: Literal["controlled", "live"]
    deployment_authorized: Literal[False] = False


def evaluate_gate(record: ExperimentRecord, policy: GatePolicy = GatePolicy()):
    record, policy = (
        ExperimentRecord.model_validate(record),
        GatePolicy.model_validate(policy),
    )
    reasons, failed, uncertain = [], False, False
    if record.execution in {"unknown", "cancelled", "blocked"}:
        reasons.append("execution_incomplete")
        uncertain = True
    elif record.execution != "completed":
        reasons.append("execution_failed")
        failed = True
    if not record.baseline_verified:
        reasons.append("baseline_unverified")
        uncertain = True
    if not (
        record.program_completed
        and record.workload_completed
        and record.final_configuration_verified
    ):
        reasons.append("execution_evidence_incomplete")
        uncertain = True
    if record.recovery != "verified":
        reasons.append("recovery_unverified")
        uncertain = True
    if record.application_reset != "verified":
        reasons.append("reset_unverified")
        uncertain = True
    if len(record.transitions) < policy.min_confirmed_transitions or any(
        t.status != "confirmed" for t in record.transitions
    ):
        reasons.append("transition_evidence_incomplete")
        uncertain = True
    if len(record.http_results) < policy.min_http_results:
        reasons.append("http_evidence_missing")
        uncertain = True
    for result in record.http_results:
        if result.request_outcome == "unknown":
            uncertain = True
            reasons.append("http_outcome_unknown")
        elif result.status != "completed":
            failed = True
            reasons.append("http_check_failed")
    checks = [c for invariant in record.invariants for c in invariant.checks]
    if len(checks) < policy.min_invariant_checks:
        reasons.append("invariant_evidence_missing")
        uncertain = True
    if any(c.outcome == "unevaluable" for c in checks):
        uncertain = True
        reasons.append("invariant_unevaluable")
    if any(c.outcome == "violated" for c in checks):
        failed = True
        reasons.append("invariant_violated")
    if failed:
        decision, code = "failed", 1
    elif uncertain:
        decision, code = "uncertain", 3
    elif policy.require_live_verification and record.mode != "live":
        reasons.append("live_integration_unverified")
        decision, code = "unverified", 4
    else:
        decision, code = "passed", 0
    return GateResult(
        experiment_id=record.experiment_id,
        decision=decision,
        exit_code=code,
        reasons=tuple(sorted(set(reasons))),
        mode=record.mode,
    )
