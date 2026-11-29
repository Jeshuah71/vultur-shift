"""Pure projections of official SDK flag-result contracts, without network I/O.

No SDK installation/client construction, keys, remote identity upserts or live
verification occur here. A trusted integration supplies the result object.
"""

from typing import Literal, Protocol
from uuid import UUID

from pydantic import Field, TypeAdapter

from app.experiment_models import Digest, evidence_fingerprint
from app.scenario_configuration import ScenarioModel
from app.scenario_identities import (
    EnvironmentEvaluation,
    EvaluationContext,
    IdentityEvaluation,
)
from app.snapshot_models import SnapshotValue


class SdkFlagSet(Protocol):
    def is_feature_enabled(self, feature_name: str) -> bool: ...
    def get_feature_value(self, feature_name: str) -> object: ...


class SdkFeatureBinding(ScenarioModel):
    feature_id: int = Field(gt=0, le=(1 << 53) - 1)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")


class SdkObservedFeature(ScenarioModel):
    feature_id: int
    enabled: bool
    kind: Literal["string", "integer", "boolean", "null"]
    value_fingerprint: Digest


class SdkObservation(ScenarioModel):
    target_id: UUID
    scope_fingerprint: Digest
    context: EvaluationContext = Field(default_factory=EnvironmentEvaluation)
    definition_fingerprint: Digest
    cohort_fingerprint: Digest | None = None
    features: tuple[SdkObservedFeature, ...] = Field(min_length=1, max_length=10)
    configuration_fingerprint: Digest
    source: Literal["injected_sdk_result_contract"] = "injected_sdk_result_contract"
    sdk_live_verified: Literal[False] = False
    segment_membership: Literal["not_provided_by_flag_result"] = (
        "not_provided_by_flag_result"
    )
    multivariate_allocation: Literal["effective_value_only_not_allocation_proof"] = (
        "effective_value_only_not_allocation_proof"
    )


def capture_sdk_observation(
    flags: SdkFlagSet,
    bindings: tuple[SdkFeatureBinding, ...],
    *,
    definition_fingerprint: str,
    target_id: UUID,
    scope_fingerprint: str,
    context=None,
    cohort_fingerprint=None,
) -> SdkObservation:
    if type(bindings) is not tuple or not 1 <= len(bindings) <= 10:
        raise ValueError("invalid_sdk_bindings")
    bindings = tuple(SdkFeatureBinding.model_validate(b) for b in bindings)
    if len({b.feature_id for b in bindings}) != len(bindings) or (
        len({b.name for b in bindings}) != len(bindings)
    ):
        raise ValueError("duplicate_sdk_bindings")
    if context is not None and type(context) not in (
        EnvironmentEvaluation,
        IdentityEvaluation,
    ):
        raise ValueError("invalid_sdk_context")
    context = TypeAdapter(EvaluationContext).validate_python(
        EnvironmentEvaluation() if context is None else context
    )
    if type(target_id) is not UUID or target_id.int == 0:
        raise ValueError("invalid_sdk_target")
    if (context.kind == "identity") != (cohort_fingerprint is not None):
        raise ValueError("identity_requires_definition_fingerprint")
    observed = []
    kinds = {str: "string", int: "integer", bool: "boolean", type(None): "null"}
    try:
        for binding in sorted(bindings, key=lambda b: b.feature_id):
            enabled = flags.is_feature_enabled(binding.name)
            value = flags.get_feature_value(binding.name)
            if type(enabled) is not bool or type(value) not in kinds:
                raise ValueError()
            typed = SnapshotValue(kind=kinds[type(value)], value=value)
            observed.append(
                SdkObservedFeature(
                    feature_id=binding.feature_id,
                    enabled=enabled,
                    kind=typed.kind,
                    value_fingerprint=evidence_fingerprint(
                        typed.model_dump(mode="json")
                    ),
                )
            )
    except Exception:
        # Never expose upstream keys, personal identifiers or raw SDK values.
        raise ValueError("invalid_or_unavailable_sdk_result") from None
    payload = [v.model_dump(mode="json") for v in observed]
    return SdkObservation(
        target_id=target_id,
        scope_fingerprint=scope_fingerprint,
        context=context,
        definition_fingerprint=definition_fingerprint,
        cohort_fingerprint=cohort_fingerprint,
        features=tuple(observed),
        configuration_fingerprint=evidence_fingerprint(payload),
    )
