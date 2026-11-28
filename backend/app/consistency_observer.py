"""Bounded monotonic polling with injectable observation and clock dependencies."""

import asyncio
import time
from uuid import uuid4

import httpx
from fastapi import FastAPI

from app.consistency_models import (
    ConsistencyReport,
    EffectiveConfiguration,
    InstanceReading,
    ObservationFrame,
    ObservedWindow,
    PropagationSample,
    configuration_key,
)
from app.experiment_models import evidence_fingerprint
from app.snapshot_models import SnapshotValue


def classify_reading(actual, expected, previous):
    """No reported consistency Boolean is trusted; compare underlying values."""
    if configuration_key(actual) == configuration_key(expected):
        return "converged"
    return (
        "stale"
        if configuration_key(actual) == configuration_key(previous)
        else ("inconsistent")
    )


def frame_agreement(readings):
    available = [r for r in readings if r.status not in {"unavailable", "late"}]
    if len({configuration_key(r.configuration) for r in available}) > 1:
        return "divergent"
    if len(available) != len(readings):
        return "unknown"
    if all(r.status == "converged" for r in readings):
        return "converged"
    return (
        "uniform_stale"
        if all(r.status == "stale" for r in readings)
        else ("uniform_inconsistent")
    )


def observed_windows(frames):
    """An unknown sample cannot prove that an observed disagreement ended."""
    windows, start, last, incomplete = [], None, None, False
    for frame in frames:
        if frame.agreement == "divergent":
            start = frame.after_ack_ms if start is None else start
            last = frame.after_ack_ms
            incomplete |= any(
                r.status in {"unavailable", "late"} for r in frame.readings
            )
        elif start is not None:
            if frame.agreement in {
                "converged",
                "uniform_stale",
                "uniform_inconsistent",
            }:
                windows.append(
                    ObservedWindow(
                        first_divergent_ms=start,
                        last_divergent_ms=last,
                        first_later_converged_ms=frame.after_ack_ms
                        if frame.agreement == "converged"
                        else None,
                        first_later_agreement_ms=frame.after_ack_ms,
                        ended_in="expected"
                        if frame.agreement == "converged"
                        else frame.agreement,
                        censored=False,
                        incomplete_observations=incomplete,
                    )
                )
                start, last, incomplete = None, None, False
            else:
                incomplete = True
    if start is not None:
        windows.append(
            ObservedWindow(
                first_divergent_ms=start,
                last_divergent_ms=last,
                censored=True,
                incomplete_observations=incomplete,
            )
        )
    return tuple(windows)


class ConsistencyObserver:
    """Own each cache independently; transport is ASGI, never an external URL."""

    def __init__(
        self, lab, request, desired, *, clock=time.monotonic, sleep=asyncio.sleep
    ):
        self.lab, self.request, self.desired = lab, request, desired
        self.clock, self.sleep = clock, sleep
        self.started = clock()
        self.ack = None
        self.frames = []
        self.identities = tuple(uuid4() for _ in request.instances)
        self.readers = []
        self.recovery = "not_required"
        self.stop_reason = "error"
        self.outcome = "uncertain"
        self.adapter = None
        self.previous = ()
        self.control_outcome = "unresolved"
        self.control_code = "remote_experiment_failed"

    async def prime(self, adapter):
        self.adapter = adapter
        self.previous = self._source()
        self.expected = (
            EffectiveConfiguration(
                feature_id=adapter.spec[0],
                feature_state_id=adapter.spec[1],
                value=self.desired,
            ),
        )
        for policy, identifier in zip(self.request.instances, self.identities):
            self.readers.append(self._make_reader(policy, identifier))
        # Real reads prime caches BEFORE the control-plane write.
        for read in self.readers:
            await read()

    def _source(self):
        feature = self.adapter.read(
            self.adapter._scope, self.lab.target.id, (self.adapter.spec[0],)
        ).features[0]
        return (
            EffectiveConfiguration(
                feature_id=feature.feature_id,
                feature_state_id=feature.feature_state_id,
                value=feature.remote_value,
            ),
        )

    def _make_reader(self, policy, identifier):
        application = FastAPI()
        cached, expires = None, 0.0

        @application.get("/observe")
        async def observe():
            nonlocal cached, expires
            now = self.clock()
            hit = policy.ttl_ms > 0 and cached is not None and now < expires
            if not hit:
                cached, expires = self._source(), now + policy.ttl_ms / 1000
            return {
                "instance_id": str(identifier),
                "context": "environment-default",
                "configuration": [v.model_dump(mode="json") for v in cached],
                "cache_hit": hit,
            }

        async def read():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=application),
                base_url="http://127.0.0.1:8003",
                trust_env=False,
                follow_redirects=False,
                timeout=0.2,
            ) as client:
                async with client.stream("GET", "/observe") as response:
                    if response.status_code != 200:
                        raise ValueError("Unavailable instance")
                    data = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(data) + len(chunk) > 8192:
                            raise ValueError("Oversized observation")
                        data.extend(chunk)
            import json

            raw = json.loads(data)
            if (
                set(raw) != {"instance_id", "context", "configuration", "cache_hit"}
                or raw["instance_id"] != str(identifier)
                or raw["context"] != "environment-default"
                or type(raw["cache_hit"]) is not bool
                or not 1 <= len(raw["configuration"]) <= 10
            ):
                raise ValueError("Mismatched observation context")
            values = tuple(
                EffectiveConfiguration.model_validate_json(json.dumps(v))
                for v in raw["configuration"]
            )
            configuration_key(values)
            return values, raw["cache_hit"]

        return read

    def acknowledged(self):
        # Acknowledgement is a separate control-plane event, not convergence.
        self.ack = self.clock()

    async def measure(self):
        deadline = self.ack + self.request.timeout_ms / 1000
        try:
            for _ in range(self.request.max_polls):
                if self.clock() >= deadline:
                    self.stop_reason = "timeout"
                    break
                readings = []
                for policy, identifier, read in zip(
                    self.request.instances, self.identities, self.readers
                ):
                    remaining = deadline - self.clock()
                    try:
                        if remaining <= 0:
                            raise TimeoutError()
                        values, hit = await asyncio.wait_for(
                            read(), min(0.2, remaining)
                        )
                        observed_time = self.clock()
                        status = (
                            "late"
                            if observed_time > deadline
                            else classify_reading(values, self.expected, self.previous)
                        )
                        expected = {v.feature_id: v for v in self.expected}
                        actual = {v.feature_id: v for v in values}
                        differences = tuple(
                            sorted(
                                k
                                for k in expected.keys() | actual.keys()
                                if expected.get(k) != actual.get(k)
                            )
                        )
                    except (TimeoutError, ValueError, httpx.HTTPError):
                        values, hit, status, differences = (), None, "unavailable", ()
                        observed_time = self.clock()
                    readings.append(
                        InstanceReading(
                            instance_id=identifier,
                            name=policy.name,
                            after_ack_ms=max(0.0, (observed_time - self.ack) * 1000),
                            status=status,
                            configuration=values,
                            cache_hit=hit,
                            differing_feature_ids=differences,
                        )
                    )
                agreement = frame_agreement(readings)
                frame = ObservationFrame(
                    after_ack_ms=max(0.0, (self.clock() - self.ack) * 1000),
                    readings=tuple(readings),
                    agreement=agreement,
                )
                self.frames.append(frame)
                if agreement == "converged":
                    self.stop_reason, self.outcome = "converged", "converged"
                    return
                if self.clock() >= deadline:
                    self.stop_reason = "timeout"
                    break
                await self.sleep(
                    min(self.request.poll_ms / 1000, max(0.0, deadline - self.clock()))
                )
            else:
                self.stop_reason = "poll_budget"
            self.outcome = (
                "uncertain"
                if any(
                    r.status in {"unavailable", "late"}
                    for f in self.frames
                    for r in f.readings
                )
                else "non_converged"
            )
        except asyncio.CancelledError:
            self.stop_reason, self.outcome = "cancelled", "cancelled"
            raise

    def recovered(self, status):
        self.recovery = status

    def report(self, report_id, mutation_id):
        samples = []
        for policy, identifier in zip(self.request.instances, self.identities):
            reads = [
                r
                for f in self.frames
                for r in f.readings
                if r.instance_id == identifier
            ]
            first = next(
                (r.after_ack_ms for r in reads if r.status == "converged"), None
            )
            samples.append(
                PropagationSample(
                    instance_id=identifier,
                    name=policy.name,
                    ttl_ms=policy.ttl_ms,
                    first_expected_ms=first,
                    stale_reads=sum(r.status == "stale" for r in reads),
                    unavailable_reads=sum(r.status == "unavailable" for r in reads),
                    late_reads=sum(r.status == "late" for r in reads),
                    censored=first is None,
                )
            )
        expected = getattr(
            self,
            "expected",
            (
                EffectiveConfiguration(
                    feature_id=self.adapter.spec[0],
                    feature_state_id=self.adapter.spec[1],
                    value=SnapshotValue.model_validate(self.desired),
                ),
            ),
        )
        return ConsistencyReport(
            report_id=report_id,
            mutation_experiment_id=mutation_id,
            target_id=self.lab.target.id,
            scope_fingerprint=evidence_fingerprint(
                self.adapter._scope.model_dump(mode="json")
            ),
            request=self.request,
            baseline=self.previous,
            expected=expected,
            control_outcome=self.control_outcome,
            control_code=self.control_code,
            acknowledgement="acknowledged"
            if self.ack is not None
            else ("not_acknowledged"),
            mutation_ack_elapsed_ms=(self.ack - self.started) * 1000
            if self.ack is not None
            else None,
            outcome=self.outcome,
            stop_reason=self.stop_reason,
            recovery=self.recovery,
            timeline=tuple(self.frames),
            propagation=tuple(samples),
            windows=observed_windows(self.frames),
        )
