"""Compatibility reports must distinguish evidence from untested permissions."""

import unittest

from pydantic import ValidationError

from app.compatibility_models import (
    CapabilityResult,
    CompatibilityReport,
    VersionResult,
)


class CompatibilityModelTests(unittest.TestCase):
    def test_unknown_version_and_untested_writes(self) -> None:
        report = CompatibilityReport(
            project_id=1, environment_id=1,
            capabilities=(CapabilityResult(
                capability="configuration_write", status="untested",
                reason="not_probed_read_only",
            ),),
        )
        self.assertIsNone(report.version.value)
        self.assertEqual(report.version.status, "untested")
        self.assertEqual(report.capabilities[0].status, "untested")

    def test_all_evidence_statuses_are_representable(self) -> None:
        for status, reason in (
            ("verified", "read_succeeded"), ("unsupported", "explicitly_unsupported"),
            ("untested", "prerequisite_not_verified"), ("failed", "timeout"),
        ):
            with self.subTest(status=status):
                result = CapabilityResult(
                    capability="projects_read", status=status, reason=reason
                )
                self.assertEqual(result.status, status)

    def test_arbitrary_evidence_and_asserted_version_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            CapabilityResult(
                capability="projects_read", status="failed",
                reason="synthetic-private-upstream-body",
            )
        with self.assertRaises(ValidationError):
            VersionResult(value="v1")
        with self.assertRaises(ValidationError):
            VersionResult(status="verified")

    def test_frozen_report_and_immutable_collection(self) -> None:
        report = CompatibilityReport(project_id=1, environment_id=1)
        self.assertIsInstance(report.capabilities, tuple)
        with self.assertRaises(ValidationError):
            report.read_status = "verified"
