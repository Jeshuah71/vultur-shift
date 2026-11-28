"""Stable structured failure signatures; never infer identical root causes."""

import json
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.experiment_models import Digest, ExperimentRecord, evidence_fingerprint
from app.scenario_assertions import AssertionId
from app.scenario_configuration import ScenarioModel

MAX_FAILURE_TOKENS = 2048
MAX_GROUP_RECORDS = 1024
MAX_SIGNATURE_BYTES = 512 * 1024
FailureCategory = Literal["none", "failure", "uncertain", "unevaluable", "mixed"]


class FailureToken(ScenarioModel):
    """Only closed classifications and stable declaration IDs enter a signature."""

    kind: Literal[
        "http_assertion",
        "http_error",
        "invariant_violation",
        "invariant_unevaluable",
        "transition_uncertain",
        "execution_error",
        "recovery_error",
    ]
    error_class: str = Field(
        min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$"
    )
    operation_id: AssertionId | None = None
    assertion_id: AssertionId | None = None
    invariant_id: AssertionId | None = None
    check_id: AssertionId | None = None


class FailureFingerprint(ScenarioModel):
    fingerprint: Digest | None
    category: FailureCategory
    tokens: tuple[FailureToken, ...] = Field(max_length=MAX_FAILURE_TOKENS)
    interpretation: Literal["same_signature_not_identical_root_cause"] = (
        "same_signature_not_identical_root_cause"
    )


class FailureGroup(ScenarioModel):
    fingerprint: Digest
    context_fingerprint: Digest
    category: FailureCategory
    experiment_ids: tuple[UUID, ...] = Field(min_length=1, max_length=MAX_GROUP_RECORDS)


class FailureGroups(ScenarioModel):
    groups: tuple[FailureGroup, ...] = Field(max_length=MAX_GROUP_RECORDS)
    without_failure_ids: tuple[UUID, ...] = Field(max_length=MAX_GROUP_RECORDS)
    interpretation: Literal["same_signature_not_identical_root_cause"] = (
        "same_signature_not_identical_root_cause"
    )


def fingerprint_experiment(record: ExperimentRecord) -> FailureFingerprint:
    """Normalize failure evidence independently of IDs, clocks and duration.

    Declared operation/assertion/check IDs identify WHAT failed. Random mutation
    UUIDs identify individual attempts and must not prevent replay grouping.
    No actual response value, request body, configuration value or timestamp is
    included. Unevaluable evidence never becomes a genuine invariant violation.
    """

    record = ExperimentRecord.model_validate(record)
    tokens: list[FailureToken] = []
    categories: set[str] = set()
    for result in record.http_results:
        if result.status == "assertion_failed":
            categories.add("failure")
            tokens.extend(
                FailureToken(
                    kind="http_assertion",
                    error_class=f"assertion_failed:http_{result.status_code}",
                    operation_id=result.operation_id,
                    assertion_id=identifier,
                )
                for identifier in result.failed_assertion_ids
            )
        elif result.status != "completed":
            categories.add(
                "uncertain" if result.request_outcome == "unknown" else "failure"
            )
            tokens.append(
                FailureToken(
                    kind="http_error",
                    error_class=result.code,
                    operation_id=result.operation_id,
                )
            )
    for invariant in record.invariants:
        for check in invariant.checks:
            if check.outcome == "passed":
                continue
            violated = check.outcome == "violated"
            categories.add("failure" if violated else "unevaluable")
            tokens.append(
                FailureToken(
                    kind="invariant_violation" if violated else "invariant_unevaluable",
                    error_class=check.code,
                    invariant_id=invariant.invariant_id,
                    check_id=check.check_id,
                )
            )
    for transition in record.transitions:
        if transition.status != "confirmed":
            categories.add("uncertain")
            tokens.append(
                FailureToken(
                    kind="transition_uncertain",
                    error_class=transition.status,
                    operation_id=transition.step_id,
                )
            )
    if record.execution != "completed":
        uncertain = record.execution in {"unknown", "cancelled"}
        only_unevaluable = (
            record.code == "invariant_failed"
            and any(
                check.outcome == "unevaluable"
                for rule in record.invariants
                for check in rule.checks
            )
            and not any(
                check.outcome == "violated"
                for rule in record.invariants
                for check in rule.checks
            )
        )
        categories.add(
            "uncertain"
            if uncertain
            else "unevaluable"
            if only_unevaluable
            else "failure"
        )
        tokens.append(FailureToken(kind="execution_error", error_class=record.code))
    if record.recovery not in {"verified", "not_required"}:
        categories.add("uncertain")
        tokens.append(FailureToken(kind="recovery_error", error_class=record.recovery))

    # Set semantics remove duplicate labels; sorting makes input collection
    # order irrelevant. Canonical JSON preserves a versioned signature format.
    definitions = {token.model_dump_json(): token for token in tokens}
    normalized = tuple(definitions[key] for key in sorted(definitions))
    if len(normalized) > MAX_FAILURE_TOKENS:
        raise ValueError("Failure token budget exceeded")
    if not normalized:
        return FailureFingerprint(fingerprint=None, category="none", tokens=())
    category = next(iter(categories)) if len(categories) == 1 else "mixed"
    payload = json.dumps(
        {
            "version": "failure-v1",
            "tokens": [token.model_dump(mode="json") for token in normalized],
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    if len(payload) > MAX_SIGNATURE_BYTES:
        raise ValueError("Failure signature byte budget exceeded")
    return FailureFingerprint(
        fingerprint=sha256(payload).hexdigest(), category=category, tokens=normalized
    )


def group_failures(records: tuple[ExperimentRecord, ...]) -> FailureGroups:
    """Group recurring signatures without merging different target/cohort scopes."""

    if type(records) is not tuple or len(records) > MAX_GROUP_RECORDS:
        raise ValueError("Failure grouping requires a bounded record tuple")
    selected = tuple(ExperimentRecord.model_validate(record) for record in records)
    if len({record.experiment_id for record in selected}) != len(selected):
        raise ValueError("Experiment identifiers must be unique")
    grouped: dict[tuple[str, str], tuple[FailureCategory, list[UUID]]] = {}
    absent = []
    for record in selected:
        failure = fingerprint_experiment(record)
        if failure.fingerprint is None:
            absent.append(record.experiment_id)
            continue
        context = evidence_fingerprint(
            {
                "scope": record.scope_fingerprint,
                "target": str(record.target_id),
                "mode": record.mode,
                "cohort": record.cohort.model_dump(mode="json"),
                "identity": record.identity_fingerprint,
            }
        )
        key = (context, failure.fingerprint)
        if key not in grouped:
            grouped[key] = (failure.category, [])
        grouped[key][1].append(record.experiment_id)
    return FailureGroups(
        groups=tuple(
            FailureGroup(
                context_fingerprint=context,
                fingerprint=fingerprint,
                category=grouped[(context, fingerprint)][0],
                experiment_ids=tuple(
                    sorted(grouped[(context, fingerprint)][1], key=str)
                ),
            )
            for context, fingerprint in sorted(grouped)
        ),
        without_failure_ids=tuple(sorted(absent, key=str)),
    )
