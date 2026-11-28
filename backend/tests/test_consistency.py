"""Actual independent ASGI caches, typed drift and bounded polling failures."""

import asyncio
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from pydantic import ValidationError

from app.consistency_models import (
    ConsistencyRequest,
    EffectiveConfiguration,
    InstancePolicy,
    InstanceReading,
    ObservationFrame,
    configuration_key,
)
from app.consistency_observer import (
    ConsistencyObserver,
    classify_reading,
    frame_agreement,
    observed_windows,
)
from app.consistency_service import ConsistencyService
from app.experiment_lab import ControlledExperimentLab
from app.experiment_manifests import IntelligenceError
from app.snapshot_models import SnapshotValue


def value(kind="integer", actual=1000):
    return (
        EffectiveConfiguration(
            feature_id=1001,
            feature_state_id=2001,
            value=SnapshotValue(kind=kind, value=actual),
        ),
    )


def reading(status, actual=1000, identifier=None):
    return InstanceReading(
        instance_id=identifier or uuid4(),
        name="instance",
        after_ack_ms=1.0,
        status=status,
        configuration=() if status == "unavailable" else value(actual=actual),
    )


class ConsistencyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lab = ControlledExperimentLab(Path(tmp.name))
        self.service = ConsistencyService(self.lab)

    async def test_real_ttl_vs_uncached_and_restoration(self):
        report = await self.service.run(ConsistencyRequest())
        self.assertEqual((report.outcome, report.recovery), ("converged", "verified"))
        self.assertEqual(report.acknowledgement, "acknowledged")
        uncached, cached = report.propagation
        self.assertIsNotNone(uncached.first_expected_ms)
        self.assertIsNotNone(cached.first_expected_ms)
        self.assertGreater(cached.stale_reads, 0)
        self.assertGreater(cached.first_expected_ms, uncached.first_expected_ms)
        self.assertTrue(report.windows)
        self.assertFalse(report.windows[-1].censored)
        self.assertEqual(self.service.get(report.report_id), report)
        with closing(self.lab.snapshots._connect()) as db:
            payload = db.execute(
                "SELECT value FROM controlled_remote_values_v1"
            ).fetchone()[0]
        self.assertEqual(SnapshotValue.model_validate_json(payload).value, 1000)
        self.assertEqual(report.live_flagsmith_sdk, "unverified")

    async def test_boolean_and_string_observations_are_exact(self):
        for feature, kind, expected in (
            ("lab_switch", "boolean", True),
            ("policy_label", "string", "relaxed"),
        ):
            report = await self.service.run(ConsistencyRequest(feature=feature))
            self.assertEqual(
                report.expected[0].value, SnapshotValue(kind=kind, value=expected)
            )
            self.assertEqual(report.timeline[-1].agreement, "converged")

    async def test_timeout_censors_unconverged_instance_and_window(self):
        report = await self.service.run(
            ConsistencyRequest(
                timeout_ms=20,
                instances=(
                    InstancePolicy(name="fresh", ttl_ms=0),
                    InstancePolicy(name="old", ttl_ms=1000),
                ),
            )
        )
        self.assertIn(report.outcome, {"non_converged", "uncertain"})
        if report.outcome == "uncertain":
            self.assertTrue(
                any(
                    r.status == "unavailable"
                    for frame in report.timeline
                    for r in frame.readings
                )
            )
        self.assertEqual(report.stop_reason, "timeout")
        self.assertTrue(report.propagation[1].censored)
        self.assertTrue(all(window.censored for window in report.windows))
        self.assertEqual(report.recovery, "verified")

    async def test_poll_budget_and_equal_stale_is_not_disagreement(self):
        report = await self.service.run(
            ConsistencyRequest(
                max_polls=2,
                instances=(
                    InstancePolicy(name="one", ttl_ms=1000),
                    InstancePolicy(name="two", ttl_ms=1000),
                ),
            )
        )
        self.assertEqual(report.stop_reason, "poll_budget")
        self.assertTrue(all(f.agreement == "uniform_stale" for f in report.timeline))
        self.assertEqual(report.windows, ())

    async def test_unavailable_is_uncertain_not_passed(self):
        original = ConsistencyObserver.prime

        async def prime(observer, adapter):
            await original(observer, adapter)
            observer.readers[1] = AsyncMock(side_effect=ValueError("private"))

        with patch.object(ConsistencyObserver, "prime", prime):
            report = await self.service.run(ConsistencyRequest(max_polls=2))
        self.assertEqual(report.outcome, "uncertain")
        self.assertEqual(report.timeline[-1].agreement, "unknown")
        self.assertNotIn("private", report.model_dump_json())
        self.assertEqual(report.recovery, "verified")

    async def test_cancellation_persists_evidence_and_restores(self):
        original = ConsistencyObserver.measure

        async def cancel(observer):
            await original(observer)
            raise asyncio.CancelledError()

        with patch.object(ConsistencyObserver, "measure", cancel):
            with self.assertRaises(asyncio.CancelledError):
                await self.service.run(ConsistencyRequest())
        with closing(self.lab.snapshots._connect()) as db:
            row = db.execute(
                "SELECT record_id FROM intelligence_artifacts_v1 "
                "WHERE kind='consistency'"
            ).fetchone()
        from uuid import UUID

        report = self.service.get(UUID(row[0]))
        self.assertEqual(report.outcome, "cancelled")
        self.assertEqual(report.recovery, "verified")
        self.assertTrue(self.lab._busy.acquire(blocking=False))
        self.lab._busy.release()

    async def test_busy_has_no_effects(self):
        self.lab._busy.acquire()
        try:
            with self.assertRaises(IntelligenceError):
                await self.service.run(ConsistencyRequest())
        finally:
            self.lab._busy.release()

    def test_request_bounds_and_types(self):
        for update in (
            {"timeout_ms": True},
            {"timeout_ms": 2001},
            {"poll_ms": 0},
            {"max_polls": 65},
            {"feature": "url"},
            {"instances": ()},
            {"command": "eval"},
            {"instances": (InstancePolicy(name="same", ttl_ms=0),) * 2},
        ):
            with self.assertRaises(ValidationError):
                ConsistencyRequest.model_validate(update)

    def test_type_safe_context_and_config_identity(self):
        self.assertNotEqual(
            configuration_key(value("boolean", True)),
            configuration_key(value("integer", 1)),
        )
        other = (value()[0].model_copy(update={"feature_state_id": 2002}),)
        self.assertEqual(
            classify_reading(other, value(actual=2000), value()), "inconsistent"
        )
        with self.assertRaises(ValueError):
            configuration_key(value() * 2)
        self.assertEqual(
            classify_reading(value(), value(actual=2000), value()), "stale"
        )

    def test_missing_observation_never_ends_window(self):
        def frame(time, reads):
            return ObservationFrame(
                after_ack_ms=time, readings=reads, agreement=frame_agreement(reads)
            )

        frames = (
            frame(1.0, (reading("stale"), reading("converged", 2000))),
            frame(2.0, (reading("unavailable"), reading("converged", 2000))),
            frame(3.0, (reading("converged", 2000), reading("converged", 2000))),
        )
        windows = observed_windows(frames)
        self.assertTrue(windows[0].incomplete_observations)
        self.assertEqual(windows[0].first_later_converged_ms, 3)

    async def test_acknowledgement_and_write_ahead_exist_before_polling(self):
        original = ConsistencyObserver.measure

        async def check(observer):
            history = self.lab.journal.get(
                observer.adapter.identifier,
                expected_scope=observer.adapter._scope,
                expected_target_id=self.lab.target.id,
            )
            self.assertTrue(any(e.kind == "mutation_attempted" for e in history.events))
            self.assertIsNotNone(observer.ack)
            await original(observer)

        with patch.object(ConsistencyObserver, "measure", check):
            report = await self.service.run(ConsistencyRequest())
        self.assertEqual(report.outcome, "converged")

    async def test_both_uncached_converge_without_fabricated_delay(self):
        report = await self.service.run(
            ConsistencyRequest(
                instances=(
                    InstancePolicy(name="one", ttl_ms=0),
                    InstancePolicy(name="two", ttl_ms=0),
                )
            )
        )
        self.assertEqual(report.outcome, "converged")
        self.assertEqual(report.windows, ())
        self.assertTrue(all(sample.stale_reads == 0 for sample in report.propagation))

    def test_fabricated_convergence_and_timeline_identity_are_rejected(self):
        from app.consistency_models import ConsistencyReport

        async def actual():
            return await self.service.run(
                ConsistencyRequest(
                    max_polls=2,
                    instances=(
                        InstancePolicy(name="one", ttl_ms=1000),
                        InstancePolicy(name="two", ttl_ms=1000),
                    ),
                )
            )

        report = asyncio.run(actual())
        with self.assertRaises(ValidationError):
            ConsistencyReport.model_validate(
                report.model_copy(
                    update={"outcome": "converged", "stop_reason": "converged"}
                )
            )
        frame = report.timeline[0]
        reading = frame.readings[0].model_copy(update={"instance_id": uuid4()})
        frame = frame.model_copy(update={"readings": (reading, *frame.readings[1:])})
        with self.assertRaises(ValidationError):
            ConsistencyReport.model_validate(
                report.model_copy(update={"timeline": (frame, *report.timeline[1:])})
            )

    def test_divergence_ends_at_known_uniform_stale_agreement(self):
        frames = (
            ObservationFrame(
                after_ack_ms=1.0,
                readings=(reading("stale"), reading("converged", 2000)),
                agreement="divergent",
            ),
            ObservationFrame(
                after_ack_ms=2.0,
                readings=(reading("stale"), reading("stale")),
                agreement="uniform_stale",
            ),
        )
        window = observed_windows(frames)[0]
        self.assertFalse(window.censored)
        self.assertEqual(window.ended_in, "uniform_stale")
        self.assertIsNone(window.first_later_converged_ms)

    async def test_injected_monotonic_clock_and_polling_are_deterministic(self):
        original = ConsistencyObserver.prime

        class Clock:
            value = 0.0

            def now(self):
                return self.value

            async def sleep(self, seconds):
                self.value += seconds

        async def prime(observer, adapter):
            await original(observer, adapter)
            clock = Clock()
            observer.started = 0.0
            observer.clock, observer.sleep = clock.now, clock.sleep

            async def read():
                return observer.previous, True

            observer.readers = [read, read]

        with patch.object(ConsistencyObserver, "prime", prime):
            report = await self.service.run(ConsistencyRequest(timeout_ms=30))
        self.assertEqual(report.outcome, "non_converged")
        self.assertEqual(report.stop_reason, "timeout")
        self.assertEqual([f.after_ack_ms for f in report.timeline], [0.0, 10.0, 20.0])

    async def test_post_measure_control_verification_failure_is_uncertain(self):
        with patch(
            "app.remote_config_testing.HttpAssertionEngine.execute",
            new=AsyncMock(side_effect=ValueError("private detail")),
        ):
            report = await self.service.run(ConsistencyRequest())
        self.assertEqual(report.timeline[-1].agreement, "converged")
        self.assertEqual(report.outcome, "uncertain")
        self.assertEqual(report.control_outcome, "unresolved")
        self.assertEqual(report.control_code, "remote_experiment_failed")
        self.assertEqual(report.recovery, "verified")
        self.assertNotIn("private detail", report.model_dump_json())

    async def test_prime_source_failure_is_bounded_and_persisted(self):
        with patch.object(
            ConsistencyObserver,
            "_source",
            side_effect=ValueError("private observation failure"),
        ):
            report = await self.service.run(ConsistencyRequest())
        self.assertEqual(report.outcome, "uncertain")
        self.assertEqual(report.acknowledgement, "not_acknowledged")
        self.assertEqual(report.baseline, ())
        self.assertEqual(report.timeline, ())
        self.assertEqual(report.recovery, "verified")
        self.assertEqual(self.service.get(report.report_id), report)

    async def test_late_blocking_read_keeps_values_but_cannot_converge(self):
        original = ConsistencyObserver.prime

        class Clock:
            value = 0.0

            def now(self):
                return self.value

        async def prime(observer, adapter):
            await original(observer, adapter)
            clock = Clock()
            observer.started = 0.0
            observer.clock = clock.now

            async def timely():
                clock.value = 0.001
                return observer.expected, False

            async def late():
                # Simulates synchronous work blocking asyncio timeout dispatch.
                clock.value = 0.101
                return observer.expected, False

            observer.readers = [timely, late]

        with patch.object(ConsistencyObserver, "prime", prime):
            report = await self.service.run(ConsistencyRequest(timeout_ms=20))
        self.assertEqual(report.outcome, "uncertain")
        self.assertEqual(report.stop_reason, "timeout")
        self.assertEqual(report.timeline[0].readings[1].status, "late")
        self.assertEqual(report.timeline[0].readings[1].configuration, report.expected)
        self.assertIsNone(report.propagation[1].first_expected_ms)
        self.assertEqual(report.propagation[1].late_reads, 1)
        self.assertTrue(report.propagation[1].censored)

    async def test_four_actual_instances_with_distinct_ttls(self):
        report = await self.service.run(
            ConsistencyRequest(
                instances=(
                    InstancePolicy(name="fresh", ttl_ms=0),
                    InstancePolicy(name="short", ttl_ms=30),
                    InstancePolicy(name="medium", ttl_ms=60),
                    InstancePolicy(name="long", ttl_ms=120),
                )
            )
        )
        self.assertEqual(report.outcome, "converged")
        self.assertEqual(len({s.instance_id for s in report.propagation}), 4)
        self.assertEqual(report.recovery, "verified")
        self.assertTrue(any(r.cache_hit for f in report.timeline for r in f.readings))
        self.assertTrue(all(len(f.readings) == 4 for f in report.timeline))

    def test_uniform_unexpected_values_are_not_mislabeled_stale(self):
        readings = (reading("inconsistent", 3000), reading("inconsistent", 3000))
        self.assertEqual(frame_agreement(readings), "uniform_inconsistent")
