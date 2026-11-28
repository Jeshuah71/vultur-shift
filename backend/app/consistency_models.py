"""Observed consistency evidence, never inferred physical event timestamps."""

from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.experiment_models import Digest
from app.scenario_configuration import ScenarioModel
from app.snapshot_models import SnapshotValue


class InstancePolicy(ScenarioModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9-]{0,31}$")
    ttl_ms: int = Field(ge=0, le=1000)


class ConsistencyRequest(ScenarioModel):
    feature: Literal["credit_limit", "policy_label", "lab_switch"] = "credit_limit"
    timeout_ms: int = Field(default=500, ge=20, le=2000)
    poll_ms: int = Field(default=10, ge=5, le=100)
    max_polls: int = Field(default=64, ge=2, le=64)
    instances: tuple[InstancePolicy, ...] = Field(
        default=(
            InstancePolicy(name="uncached", ttl_ms=0),
            InstancePolicy(name="cached", ttl_ms=80),
        ),
        min_length=2,
        max_length=4,
    )

    @model_validator(mode="after")
    def bounds(self):
        if not 2 <= len(self.instances) <= 4:
            raise ValueError("Require two to four instances")
        if len({p.name for p in self.instances}) != len(self.instances):
            raise ValueError("Duplicate instance names")
        if self.poll_ms > self.timeout_ms:
            raise ValueError("Polling exceeds timeout")
        return self


class EffectiveConfiguration(ScenarioModel):
    feature_id: int = Field(gt=0, le=(1 << 53) - 1)
    feature_state_id: int = Field(gt=0, le=(1 << 53) - 1)
    value: SnapshotValue


def configuration_key(values: tuple[EffectiveConfiguration, ...]) -> tuple:
    """Exact typed identity: True never compares equal to integer 1."""
    if not 1 <= len(values) <= 10:
        raise ValueError("Invalid configuration size")
    if len({v.feature_id for v in values}) != len(values):
        raise ValueError("Duplicate configuration")
    return tuple(
        sorted(
            (v.feature_id, v.feature_state_id, v.value.model_dump_json())
            for v in values
        )
    )


class InstanceReading(ScenarioModel):
    instance_id: UUID
    name: str = Field(pattern=r"^[a-z][a-z0-9-]{0,31}$")
    after_ack_ms: float = Field(ge=0, allow_inf_nan=False)
    status: Literal["stale", "unavailable", "inconsistent", "converged", "late"]
    configuration: tuple[EffectiveConfiguration, ...] = Field(max_length=10)
    cache_hit: bool | None = None
    differing_feature_ids: tuple[int, ...] = Field(default=(), max_length=10)

    @model_validator(mode="after")
    def consistent_shape(self):
        if (self.status == "unavailable") != (not self.configuration):
            raise ValueError("Unavailable reading must have no values")
        if self.configuration:
            configuration_key(self.configuration)
        return self


class ObservationFrame(ScenarioModel):
    after_ack_ms: float = Field(ge=0, allow_inf_nan=False)
    readings: tuple[InstanceReading, ...] = Field(min_length=2, max_length=4)
    agreement: Literal[
        "divergent", "converged", "uniform_stale", "uniform_inconsistent", "unknown"
    ]


class ObservedWindow(ScenarioModel):
    first_divergent_ms: float = Field(ge=0, allow_inf_nan=False)
    last_divergent_ms: float = Field(ge=0, allow_inf_nan=False)
    first_later_converged_ms: float | None = Field(default=None, ge=0)
    first_later_agreement_ms: float | None = Field(default=None, ge=0)
    ended_in: Literal["expected", "uniform_stale", "uniform_inconsistent"] | None = None
    censored: bool
    incomplete_observations: bool


class PropagationSample(ScenarioModel):
    instance_id: UUID
    name: str
    ttl_ms: int
    first_expected_ms: float | None = None
    stale_reads: int = Field(ge=0)
    unavailable_reads: int = Field(ge=0)
    late_reads: int = Field(default=0, ge=0)
    censored: bool


class ConsistencyReport(ScenarioModel):
    report_id: UUID
    mutation_experiment_id: UUID
    target_id: UUID
    scope_fingerprint: Digest
    context: Literal["environment-default:controlled-scalar-v1"] = (
        "environment-default:controlled-scalar-v1"
    )
    request: ConsistencyRequest
    baseline: tuple[EffectiveConfiguration, ...] = Field(default=(), max_length=10)
    expected: tuple[EffectiveConfiguration, ...] = Field(min_length=1, max_length=10)
    control_outcome: Literal["matched", "mismatch", "unresolved"] = "unresolved"
    control_code: Literal[
        "completed", "authorization_denied", "remote_experiment_failed"
    ] = "remote_experiment_failed"
    acknowledgement: Literal["acknowledged", "not_acknowledged"]
    mutation_ack_elapsed_ms: float | None = Field(
        default=None, ge=0, allow_inf_nan=False
    )
    outcome: Literal["converged", "non_converged", "uncertain", "cancelled"]
    stop_reason: Literal["converged", "timeout", "poll_budget", "cancelled", "error"]
    recovery: Literal[
        "verified", "blocked", "manual_required", "incomplete", "not_required"
    ]
    timeline: tuple[ObservationFrame, ...] = Field(max_length=64)
    propagation: tuple[PropagationSample, ...] = Field(min_length=2, max_length=4)
    windows: tuple[ObservedWindow, ...] = Field(max_length=64)
    mode: Literal["controlled_actual_ttl_cache"] = "controlled_actual_ttl_cache"
    live_flagsmith_sdk: Literal["unverified"] = "unverified"
    limitations: tuple[str, ...] = (
        "In-process ASGI instances with actual TTL caches; not live Flagsmith SDK.",
        "Polling samples bound observations, not exact physical event times.",
        "Cache priming precedes acknowledgement; TTL remaining at ack may be shorter.",
        "Uniform stale values are non-converged, but not inter-instance disagreement.",
        "Configuration restoration does not assert application cache reset.",
        "Instances are sampled sequentially, not as an atomic distributed snapshot.",
    )

    @model_validator(mode="after")
    def validate_observed_evidence(self):
        from app.consistency_observer import (
            classify_reading,
            frame_agreement,
            observed_windows,
        )

        if any(
            identifier.int == 0
            for identifier in (
                self.report_id,
                self.mutation_experiment_id,
                self.target_id,
            )
        ):
            raise ValueError("Invalid evidence identity")
        if self.baseline:
            configuration_key(self.baseline)
        elif self.timeline or self.acknowledgement == "acknowledged":
            raise ValueError("Observations require an independently read baseline")
        configuration_key(self.expected)
        if len(self.propagation) != len(self.request.instances):
            raise ValueError("Missing instance propagation sample")
        mapping = dict(zip((p.name for p in self.request.instances), self.propagation))
        if len({p.instance_id for p in self.propagation}) != len(mapping):
            raise ValueError("Duplicate observation instance")
        if (self.acknowledgement == "acknowledged") != (
            self.mutation_ack_elapsed_ms is not None
        ) or (self.timeline and self.acknowledgement != "acknowledged"):
            raise ValueError("Invalid acknowledgement evidence")
        if len(self.timeline) > self.request.max_polls:
            raise ValueError("Timeline exceeds poll budget")
        prior = 0.0
        for frame in self.timeline:
            if (
                frame.after_ack_ms < prior
                or len(frame.readings) != len(mapping)
                or {r.name for r in frame.readings} != set(mapping)
            ):
                raise ValueError("Invalid timeline order or instance coverage")
            prior = frame.after_ack_ms
            for reading in frame.readings:
                if (
                    reading.instance_id != mapping[reading.name].instance_id
                    or reading.after_ack_ms > frame.after_ack_ms
                ):
                    raise ValueError("Mismatched reading identity or time")
                if reading.status not in {"unavailable", "late"} and (
                    reading.after_ack_ms > self.request.timeout_ms
                ):
                    raise ValueError("Late values cannot establish timely convergence")
                if reading.status == "late" and (
                    reading.after_ack_ms <= self.request.timeout_ms
                ):
                    raise ValueError("Late observation must exceed deadline")
                if reading.status not in {"unavailable", "late"} and reading.status != (
                    classify_reading(
                        reading.configuration, self.expected, self.baseline
                    )
                ):
                    raise ValueError("Reading classification contradicts values")
            if frame.agreement != frame_agreement(frame.readings):
                raise ValueError("Agreement contradicts underlying observations")
        for policy, sample in zip(self.request.instances, self.propagation):
            reads = [
                r
                for f in self.timeline
                for r in f.readings
                if r.instance_id == sample.instance_id
            ]
            first = next(
                (r.after_ack_ms for r in reads if r.status == "converged"), None
            )
            if (
                sample.name != policy.name
                or sample.ttl_ms != policy.ttl_ms
                or sample.first_expected_ms != first
                or sample.censored != (first is None)
                or sample.stale_reads != sum(r.status == "stale" for r in reads)
                or sample.unavailable_reads
                != sum(r.status == "unavailable" for r in reads)
                or sample.late_reads != sum(r.status == "late" for r in reads)
            ):
                raise ValueError("Propagation contradicts underlying observations")
        if self.windows != observed_windows(self.timeline):
            raise ValueError("Window contradicts timeline evidence")
        if self.outcome == "converged" and (
            not self.timeline
            or self.timeline[-1].agreement != "converged"
            or self.stop_reason != "converged"
            or self.control_outcome != "matched"
            or self.control_code != "completed"
        ):
            raise ValueError("Convergence requires independent observations")
        if self.outcome == "non_converged" and (
            not self.timeline
            or any(
                r.status in {"unavailable", "late"}
                for f in self.timeline
                for r in f.readings
            )
            or self.timeline[-1].agreement == "converged"
        ):
            raise ValueError("Incomplete observations cannot establish non-convergence")
        return self
