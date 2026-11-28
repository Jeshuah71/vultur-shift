"""Deterministic evidence differences without inventing unavailable values."""

import json
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from app.experiment_models import (
    Digest,
    ExperimentRecord,
    HttpEvidence,
    StateId,
    evidence_fingerprint,
)
from app.invariant_results import MAX_CHECKED_ITEMS
from app.scenario_assertions import AssertionId
from app.scenario_configuration import BooleanChange, ScenarioModel
from app.scenario_http import HttpOperation
from app.scenario_models import ScenarioDefinition
from app.scenario_steps import ConfigurationStep
from app.snapshot_models import FeatureSnapshot, SnapshotValue
from app.state_generator import ConfigurationState


class RedactedValue(ScenarioModel):
    present: bool
    kind: Literal["missing", "null", "boolean", "integer", "string"]
    fingerprint: Digest | None = None


class TypedValueDifference(ScenarioModel):
    left: RedactedValue
    right: RedactedValue
    equal: bool
    limitation: Literal["fingerprints_are_not_encryption_or_authentication"] = (
        "fingerprints_are_not_encryption_or_authentication"
    )


def _typed_summary(value: SnapshotValue | None) -> RedactedValue:
    if value is None:
        return RedactedValue(present=False, kind="missing")
    if type(value) is not SnapshotValue:
        raise ValueError("A typed snapshot value or missing sentinel is required")
    try:
        validated = SnapshotValue.model_validate(value.model_dump(warnings="error"))
    except Exception:
        raise ValueError("Invalid typed remote value") from None
    payload = json.dumps(
        validated.model_dump(),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).encode("utf-8")
    return RedactedValue(
        present=True, kind=validated.kind, fingerprint=sha256(payload).hexdigest()
    )


def typed_value_diff(
    left: SnapshotValue | None, right: SnapshotValue | None
) -> TypedValueDifference:
    """Compare exact typed values; None means missing, typed null means present.

    Type tags prevent Python's True == 1 shortcut. Returned summaries never
    expose the actual remote value. Fingerprints still permit guessing low-
    entropy values; do not treat this as encryption or credential storage.
    """

    a, b = _typed_summary(left), _typed_summary(right)
    return TypedValueDifference(left=a, right=b, equal=a == b)


class RemoteFeatureDifference(ScenarioModel):
    feature_id: int = Field(gt=0, le=(1 << 63) - 1)
    left_feature_state_id: int | None = Field(gt=0, le=(1 << 63) - 1)
    right_feature_state_id: int | None = Field(gt=0, le=(1 << 63) - 1)
    identity_match: bool
    left_enabled: bool | None
    right_enabled: bool | None
    remote_value: TypedValueDifference
    changed: bool


class RemoteConfigurationDifference(ScenarioModel):
    features: tuple[RemoteFeatureDifference, ...] = Field(max_length=20)
    limitation: Literal[
        "caller_must_bind_scope_target_and_cohort_before_comparison"
    ] = "caller_must_bind_scope_target_and_cohort_before_comparison"


def diff_remote_configurations(
    left: tuple[FeatureSnapshot, ...], right: tuple[FeatureSnapshot, ...]
) -> RemoteConfigurationDifference:
    """Compare bounded typed fields while retaining feature-state identity.

    This pure helper does not authorize reads or establish environment identity.
    That provenance must come from the capture/experiment record. Different
    feature-state IDs are explicitly reported, never treated as the same field.
    """

    def index(values):
        if type(values) is not tuple or len(values) > 10:
            raise ValueError("Remote comparison requires a bounded feature tuple")
        try:
            if any(type(value) is not FeatureSnapshot for value in values):
                raise ValueError("A feature snapshot is required")
            validated = tuple(
                FeatureSnapshot.model_validate(value.model_dump(warnings="error"))
                for value in values
            )
        except Exception:
            raise ValueError("Invalid remote feature evidence") from None
        if len({f.feature_id for f in validated}) != len(validated) or len(
            {f.feature_state_id for f in validated}
        ) != len(validated):
            raise ValueError("Remote comparison identifiers must be unique")
        return {feature.feature_id: feature for feature in validated}

    a, b = index(left), index(right)
    differences = []
    for identifier in sorted(set(a) | set(b)):
        first, second = a.get(identifier), b.get(identifier)
        first_id, second_id = (
            getattr(value, "feature_state_id", None) for value in (first, second)
        )
        first_enabled, second_enabled = (
            getattr(value, "enabled", None) for value in (first, second)
        )
        remote = typed_value_diff(
            getattr(first, "remote_value", None), getattr(second, "remote_value", None)
        )
        identity_match = first_id is not None and first_id == second_id
        differences.append(
            RemoteFeatureDifference(
                feature_id=identifier,
                left_feature_state_id=first_id,
                right_feature_state_id=second_id,
                identity_match=identity_match,
                left_enabled=first_enabled,
                right_enabled=second_enabled,
                remote_value=remote,
                changed=not identity_match
                or first_enabled is not second_enabled
                or not remote.equal,
            )
        )
    return RemoteConfigurationDifference(features=tuple(differences))


class BooleanDifference(ScenarioModel):
    flag_id: int = Field(gt=0, le=(1 << 63) - 1)
    left_available: bool
    right_available: bool
    left: bool | None
    right: bool | None
    changed: bool | None


class ConfigurationDifference(ScenarioModel):
    availability: Literal["compared", "partial", "unavailable"]
    left_state_id: StateId | None
    right_state_id: StateId | None
    values: tuple[BooleanDifference, ...] = Field(max_length=20)


class HttpOutcome(ScenarioModel):
    status: str = Field(max_length=32)
    code: str = Field(max_length=64)
    request_outcome: str = Field(max_length=32)
    status_code: int | None = Field(default=None, ge=100, le=599)
    failed_assertion_ids: tuple[AssertionId, ...] = Field(max_length=32)


class HttpDifference(ScenarioModel):
    operation_id: AssertionId
    left: HttpOutcome | None
    right: HttpOutcome | None


class CheckDifference(ScenarioModel):
    check_id: AssertionId
    left_outcome: str | None = Field(max_length=32)
    right_outcome: str | None = Field(max_length=32)
    left_code: str | None = Field(max_length=64)
    right_code: str | None = Field(max_length=64)
    left_checked_items: int | None = Field(ge=0, le=MAX_CHECKED_ITEMS)
    right_checked_items: int | None = Field(ge=0, le=MAX_CHECKED_ITEMS)
    left_violations: int | None = Field(ge=0, le=MAX_CHECKED_ITEMS)
    right_violations: int | None = Field(ge=0, le=MAX_CHECKED_ITEMS)


class InvariantDifference(ScenarioModel):
    invariant_id: AssertionId
    left_outcome: str | None = Field(max_length=32)
    right_outcome: str | None = Field(max_length=32)
    checks: tuple[CheckDifference, ...] = Field(max_length=64)


class MetadataDifference(ScenarioModel):
    field_name: Literal[
        "execution",
        "code",
        "recovery",
        "application_reset",
        "baseline_verified",
        "baseline_fingerprint",
        "workload_fingerprint",
        "assertion_spec_fingerprint",
        "invariant_spec_fingerprint",
        "final_business_fingerprint",
        "program_completed",
        "workload_completed",
        "final_configuration_verified",
    ]
    left: Annotated[str, Field(max_length=128)] | bool | None
    right: Annotated[str, Field(max_length=128)] | bool | None


class AssertionSummary(ScenarioModel):
    kind: Literal["status", "json_value"]
    expected: RedactedValue
    path_fingerprint: Digest | None = None


class AssertionDifference(ScenarioModel):
    scope: Literal["baseline", "program"]
    operation_id: AssertionId
    assertion_id: AssertionId
    left: AssertionSummary | None
    right: AssertionSummary | None


class ExperimentDiff(ScenarioModel):
    left_id: UUID
    right_id: UUID
    context_match: bool
    initial: ConfigurationDifference
    final: ConfigurationDifference
    transition_order_changed: bool
    left_transition_order: tuple[BooleanChange, ...] = Field(max_length=10)
    right_transition_order: tuple[BooleanChange, ...] = Field(max_length=10)
    http_differences: tuple[HttpDifference, ...] = Field(max_length=64)
    assertion_definitions_available: bool
    assertion_differences: tuple[AssertionDifference, ...] = Field(max_length=256)
    invariant_differences: tuple[InvariantDifference, ...] = Field(max_length=32)
    metadata_differences: tuple[MetadataDifference, ...] = Field(max_length=14)
    limitations: tuple[str, ...] = (
        "Differences are observations, not identical-root-cause or safety claims.",
        "Raw responses were not persisted; response content uses fingerprints only.",
        "Boolean values require declarations or a complete verified transition chain.",
        "Remote values require typed evidence; Boolean records do not invent them.",
    )


def _bound_scenario(
    record: ExperimentRecord, declaration: ScenarioDefinition
) -> ScenarioDefinition:
    scenario = ScenarioDefinition.model_validate(declaration)
    workload = [
        step for step in scenario.program.steps if isinstance(step, HttpOperation)
    ]
    if (
        scenario.scenario_id != record.scenario_id
        or scenario.target.target_id != record.target_id
        or scenario.baseline.configuration.to_state().state_id
        != record.initial_state_id
        or tuple(a.flag_id for a in scenario.baseline.configuration.assignments)
        != record.flag_ids
        or evidence_fingerprint(
            [
                s.model_dump(
                    mode="json", include={"method", "path", "body_fields", "evaluation"}
                )
                for s in workload
            ]
        )
        != record.workload_fingerprint
        or evidence_fingerprint(
            [s.expectations.model_dump(mode="json") for s in workload]
        )
        != record.assertion_spec_fingerprint
        or evidence_fingerprint(
            [i.model_dump(mode="json") for i in scenario.invariants]
        )
        != record.invariant_spec_fingerprint
    ):
        raise ValueError("Scenario declaration does not match recorded evidence")
    for transition in record.transitions:
        if transition.sequence > len(scenario.program.steps):
            raise ValueError("Transition is outside the declaration")
        step = scenario.program.steps[transition.sequence - 1]
        if (
            not isinstance(step, ConfigurationStep)
            or step.step_id != transition.step_id
            or (step.change.flag_id, step.change.previous_value, step.change.new_value)
            != (transition.flag_id, transition.previous_value, transition.new_value)
        ):
            raise ValueError("Transition declaration does not match recorded evidence")
    for result in record.http_results:
        if result.sequence > len(scenario.program.steps):
            raise ValueError("HTTP evidence is outside the declaration")
        step = scenario.program.steps[result.sequence - 1]
        if (
            not isinstance(step, HttpOperation)
            or step.operation_id != result.operation_id
        ):
            raise ValueError("HTTP declaration does not match recorded evidence")
    return scenario


def _states(record: ExperimentRecord, declaration: ScenarioDefinition | None):
    """Derive only configurations whose canonical fingerprints verify exactly."""

    values: dict[int, bool] = {}
    if declaration is not None:
        scenario = _bound_scenario(record, declaration)
        if record.baseline_verified:
            values = dict(scenario.baseline.configuration.to_state().assignments)
    else:
        # A hash is not reversible. First transition values can reconstruct a
        # baseline only when every selected flag is represented and the entire
        # initial configuration fingerprint matches the actual recorded state.
        for transition in record.transitions:
            values.setdefault(transition.flag_id, transition.previous_value)
    if set(values) != set(record.flag_ids):
        return None, None
    ordered = dict(sorted(values.items()))
    if (
        not record.baseline_verified
        or ConfigurationState(tuple(ordered.items())).state_id
        != record.initial_state_id
    ):
        return None, None
    initial = ordered.copy()
    for transition in record.transitions:
        if transition.status != "confirmed" or (
            ConfigurationState(tuple(ordered.items())).state_id
            != transition.source_state_id
            or ordered[transition.flag_id] is not transition.previous_value
        ):
            return initial, None
        ordered[transition.flag_id] = transition.new_value
        if (
            ConfigurationState(tuple(ordered.items())).state_id
            != transition.target_state_id
        ):
            return initial, None
    final = (
        ordered
        if record.final_configuration_verified
        and (
            ConfigurationState(tuple(ordered.items())).state_id == record.final_state_id
        )
        else None
    )
    return initial, final


def _configuration(left_id, right_id, left, right, flag_ids):
    availability = (
        "compared"
        if left is not None and right is not None
        else ("partial" if left is not None or right is not None else "unavailable")
    )
    return ConfigurationDifference(
        availability=availability,
        left_state_id=left_id,
        right_state_id=right_id,
        values=tuple(
            BooleanDifference(
                flag_id=flag,
                left_available=left is not None and flag in left,
                right_available=right is not None and flag in right,
                left=left.get(flag) if left is not None else None,
                right=right.get(flag) if right is not None else None,
                changed=(left[flag] is not right[flag])
                if left is not None
                and right is not None
                and flag in left
                and flag in right
                else None,
            )
            for flag in flag_ids
        ),
    )


def _http_summary(item: HttpEvidence | None) -> HttpOutcome | None:
    if item is None:
        return None
    return HttpOutcome(
        status=item.status,
        code=item.code,
        request_outcome=item.request_outcome,
        status_code=item.status_code,
        failed_assertion_ids=tuple(sorted(item.failed_assertion_ids)),
    )


def _assertion_definitions(scenario: ScenarioDefinition):
    """Represent expected values and JSON paths by typed fingerprints only."""

    definitions = {}
    operations = [
        ("baseline", "baseline-observe", scenario.baseline.observation_expectations)
    ]
    operations.extend(
        ("program", step.operation_id, step.expectations)
        for step in scenario.program.steps
        if isinstance(step, HttpOperation)
    )
    kinds = {str: "string", int: "integer", bool: "boolean", type(None): "null"}
    for scope, identifier, expectations in operations:
        for assertion in expectations.assertions:
            expected = SnapshotValue(
                kind=kinds[type(assertion.expected)], value=assertion.expected
            )
            definitions[(scope, identifier, assertion.assertion_id)] = AssertionSummary(
                kind=assertion.kind,
                expected=_typed_summary(expected),
                path_fingerprint=evidence_fingerprint(list(assertion.path))
                if assertion.kind == "json_value"
                else None,
            )
    return definitions


def diff_experiments(
    left: ExperimentRecord,
    right: ExperimentRecord,
    left_scenario: ScenarioDefinition | None = None,
    right_scenario: ScenarioDefinition | None = None,
) -> ExperimentDiff:
    """Compare actual evidence deterministically, separately from comparability."""

    left, right = (
        ExperimentRecord.model_validate(left),
        ExperimentRecord.model_validate(right),
    )
    left_initial, left_final = _states(left, left_scenario)
    right_initial, right_final = _states(right, right_scenario)
    flags = tuple(sorted(set(left.flag_ids) | set(right.flag_ids)))
    orders = tuple(
        tuple(
            BooleanChange(
                flag_id=t.flag_id,
                previous_value=t.previous_value,
                new_value=t.new_value,
            )
            for t in record.transitions
        )
        for record in (left, right)
    )
    http_maps = [
        {h.operation_id: h for h in record.http_results} for record in (left, right)
    ]
    http = []
    for identifier in sorted(set(http_maps[0]) | set(http_maps[1])):
        a, b = (_http_summary(mapping.get(identifier)) for mapping in http_maps)
        if a != b:
            http.append(HttpDifference(operation_id=identifier, left=a, right=b))
    assertion_differences = []
    if left_scenario is not None and right_scenario is not None:
        # _states() already bound each declaration to its actual record.
        definitions = [
            _assertion_definitions(ScenarioDefinition.model_validate(scenario))
            for scenario in (left_scenario, right_scenario)
        ]
        for key in sorted(set(definitions[0]) | set(definitions[1])):
            a, b = (mapping.get(key) for mapping in definitions)
            if a != b:
                assertion_differences.append(
                    AssertionDifference(
                        scope=key[0],
                        operation_id=key[1],
                        assertion_id=key[2],
                        left=a,
                        right=b,
                    )
                )
    invariant_maps = [
        {i.invariant_id: i for i in record.invariants} for record in (left, right)
    ]
    invariant_differences = []
    for identifier in sorted(set(invariant_maps[0]) | set(invariant_maps[1])):
        a, b = (mapping.get(identifier) for mapping in invariant_maps)
        checks = [
            {c.check_id: c for c in result.checks} if result is not None else {}
            for result in (a, b)
        ]
        changed = []
        for check_id in sorted(set(checks[0]) | set(checks[1])):
            ca, cb = (mapping.get(check_id) for mapping in checks)
            if tuple(
                getattr(ca, name, None)
                for name in ("outcome", "code", "checked_items", "violations")
            ) != tuple(
                getattr(cb, name, None)
                for name in ("outcome", "code", "checked_items", "violations")
            ):
                changed.append(
                    CheckDifference(
                        check_id=check_id,
                        left_outcome=getattr(ca, "outcome", None),
                        right_outcome=getattr(cb, "outcome", None),
                        left_code=getattr(ca, "code", None),
                        right_code=getattr(cb, "code", None),
                        left_checked_items=getattr(ca, "checked_items", None),
                        right_checked_items=getattr(cb, "checked_items", None),
                        left_violations=getattr(ca, "violations", None),
                        right_violations=getattr(cb, "violations", None),
                    )
                )
        if changed or getattr(a, "outcome", None) != getattr(b, "outcome", None):
            invariant_differences.append(
                InvariantDifference(
                    invariant_id=identifier,
                    left_outcome=getattr(a, "outcome", None),
                    right_outcome=getattr(b, "outcome", None),
                    checks=tuple(changed),
                )
            )
    metadata = tuple(
        MetadataDifference(
            field_name=name, left=getattr(left, name), right=getattr(right, name)
        )
        for name in MetadataDifference.model_fields["field_name"].annotation.__args__
        if getattr(left, name) != getattr(right, name)
    )
    context_match = (
        left.scope_fingerprint,
        left.target_id,
        left.mode,
        left.cohort,
        left.identity_fingerprint,
    ) == (
        right.scope_fingerprint,
        right.target_id,
        right.mode,
        right.cohort,
        right.identity_fingerprint,
    )
    return ExperimentDiff(
        left_id=left.experiment_id,
        right_id=right.experiment_id,
        context_match=context_match,
        initial=_configuration(
            left.initial_state_id,
            right.initial_state_id,
            left_initial,
            right_initial,
            flags,
        ),
        final=_configuration(
            left.final_state_id, right.final_state_id, left_final, right_final, flags
        ),
        transition_order_changed=orders[0] != orders[1],
        left_transition_order=orders[0],
        right_transition_order=orders[1],
        http_differences=tuple(http),
        assertion_definitions_available=left_scenario is not None
        and right_scenario is not None,
        assertion_differences=tuple(assertion_differences),
        invariant_differences=tuple(invariant_differences),
        metadata_differences=metadata,
    )
