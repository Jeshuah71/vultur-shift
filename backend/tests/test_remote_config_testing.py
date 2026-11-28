"""Typed remote mechanics through real controlled SQLite CAS and ASGI."""

import asyncio
import unittest
from contextlib import closing
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import test_sequence_runner as runner_tests
from pydantic import ValidationError

from app.experiment_manifests import IntelligenceError
from app.remote_config_testing import (
    ControlledRemoteAdapter,
    RemoteCandidate,
    RemoteConfigReport,
    RemoteConfigService,
    diff_remote_reports,
)
from app.restoration_contracts import RestorationAdapterError, RestorationChange
from app.snapshot_models import SnapshotValue


class RemoteConfigTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.fixture = runner_tests.SequenceRunnerTests()
        self.fixture.addCleanup = self.addCleanup
        self.fixture.setUp()
        self.lab = self.fixture.lab
        self.service = RemoteConfigService(self.lab)

    async def test_numeric_string_effective_values_and_restoration(self):
        integers = (1000, 2000, -(1 << 63), (1 << 63) - 1)
        report = await self.service.run(
            "credit_limit",
            tuple(RemoteCandidate(kind="integer", value=n) for n in integers),
        )
        self.assertTrue(
            all(
                case.outcome == "matched" and case.recovery == "verified"
                for case in report.cases
            )
        )
        strings = ("relaxed", "", "🔒")
        labels = await self.service.run(
            "policy_label",
            tuple(RemoteCandidate(kind="string", value=s) for s in strings),
        )
        self.assertTrue(
            all(
                case.requested.fingerprint == case.observed.fingerprint
                for case in labels.cases
            )
        )
        self.assertEqual(
            self.lab.intelligence.get_artifact(
                labels.report_id, "remote_config", RemoteConfigReport
            ),
            labels,
        )
        self.assertNotIn("relaxed", labels.model_dump_json())
        with closing(self.lab.snapshots._connect()) as db:
            rows = db.execute(
                "SELECT value FROM controlled_remote_values_v1"
            ).fetchall()
        values = [SnapshotValue.model_validate_json(row[0]).value for row in rows]
        self.assertCountEqual(values, [1000] * 4 + ["strict"] * 3)
        self.assertEqual(report.live_integration, "unverified")

    async def test_strict_types_limits_and_duplicate_candidates(self):
        for declaration in (
            {"kind": "integer", "value": True},
            {"kind": "integer", "value": 1.0},
            {"kind": "integer", "value": "1"},
            {"kind": "string", "value": None},
            {"kind": "integer", "value": 1 << 63},
            {"kind": "string", "value": "x" * 129},
        ):
            with self.assertRaises(ValidationError):
                RemoteCandidate.model_validate(declaration)
        candidate = RemoteCandidate(kind="integer", value=2000)
        for values in ((), (candidate,) * 2, (candidate,) * 9):
            with self.assertRaises(IntelligenceError):
                await self.service.run("credit_limit", values)
        with self.assertRaises(IntelligenceError):
            await self.service.run("policy_label", (candidate,))

    async def test_typed_cas_rejects_wrong_identity_and_type_without_update(self):
        identifier = uuid4()
        self.lab.reserve_instance(identifier)
        adapter = ControlledRemoteAdapter(self.lab, identifier, "credit_limit")
        scope, target = adapter._scope, self.lab.target.id
        change = RestorationChange(
            feature_id=1001,
            feature_state_id=2001,
            field_name="remote_value",
            expected_current=SnapshotValue(kind="integer", value=1000),
            desired_original=SnapshotValue(kind="integer", value=2000),
        )
        for invalid in (
            change.model_copy(update={"feature_state_id": 2002}),
            change.model_copy(
                update={"expected_current": SnapshotValue(kind="string", value="1000")}
            ),
        ):
            with self.assertRaises(RestorationAdapterError) as caught:
                adapter.compare_and_set(scope, target, invalid)
            self.assertEqual(caught.exception.code, "configuration_conflict")
        self.assertEqual(
            adapter.read(scope, target, (1001,)).features[0].remote_value.value, 1000
        )

    async def test_write_ahead_attempt_precedes_both_remote_writes(self):
        original = ControlledRemoteAdapter.compare_and_set
        kinds = []

        def checked(adapter, scope, target, change):
            history = self.lab.journal.get(
                adapter.identifier, expected_scope=scope, expected_target_id=target
            )
            kinds.append(history.events[-1].kind)
            return original(adapter, scope, target, change)

        with patch.object(ControlledRemoteAdapter, "compare_and_set", checked):
            report = await self.service.run(
                "credit_limit", (RemoteCandidate(kind="integer", value=2000),)
            )
        self.assertEqual(kinds, ["mutation_attempted", "restoration_attempted"])
        self.assertEqual(report.cases[0].recovery, "verified")

    async def test_lost_acknowledgment_is_not_a_matched_case(self):
        original = ControlledRemoteAdapter.compare_and_set

        def lost(adapter, *args):
            original(adapter, *args)
            raise RuntimeError("lost acknowledgment")

        with patch.object(ControlledRemoteAdapter, "compare_and_set", lost):
            report = await self.service.run(
                "credit_limit", (RemoteCandidate(kind="integer", value=2000),)
            )
        self.assertEqual(report.cases[0].outcome, "unresolved")
        self.assertEqual(report.cases[0].recovery, "verified")

    async def test_elapsed_budget_is_enforced_and_admission_released(self):
        async def delayed(*args):
            await asyncio.sleep(0.1)

        with (
            patch("app.remote_config_testing.MAX_REMOTE_SECONDS", 0.01),
            patch.object(self.service, "_case", new=AsyncMock(side_effect=delayed)),
        ):
            with self.assertRaises(IntelligenceError) as caught:
                await self.service.run(
                    "credit_limit", (RemoteCandidate(kind="integer", value=2000),)
                )
        self.assertEqual(caught.exception.code, "remote_deadline_exceeded")
        self.assertTrue(self.lab._busy.acquire(blocking=False))
        self.lab._busy.release()

    async def test_remote_report_diff_preserves_identity_types_and_redaction(self):
        report = await self.service.run(
            "credit_limit",
            (
                RemoteCandidate(kind="integer", value=2000),
                RemoteCandidate(kind="integer", value=4000),
            ),
        )
        diff = diff_remote_reports(report, report, right_case=1)
        self.assertTrue(diff.context_match)
        self.assertTrue(diff.configuration_identity_match)
        self.assertTrue(diff.requested_changed)
        self.assertTrue(diff.observed_changed)
        self.assertNotIn("value", diff.left_requested.model_dump())
        other = report.model_copy(update={"target_id": uuid4()})
        self.assertFalse(diff_remote_reports(report, other).context_match)
        missing = report.model_copy(
            update={
                "cases": (
                    report.cases[0].model_copy(
                        update={"observed": None, "outcome": "unresolved"}
                    ),
                )
            }
        )
        self.assertIsNone(diff_remote_reports(report, missing).observed_changed)
        for index in (-1, 8, True):
            with self.assertRaises(ValueError):
                diff_remote_reports(report, report, left_case=index)


if __name__ == "__main__":
    unittest.main()
