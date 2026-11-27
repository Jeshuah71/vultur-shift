"""Target and baseline declarations without registry or reset side effects."""

import unittest
from uuid import UUID

from pydantic import ValidationError

from app.scenario_baseline import ScenarioBaseline, ScenarioTarget
from app.scenario_configuration import ScenarioConfiguration
from app.targets import ObservationContract, ResetContract, TargetRegistration

TARGET_ID = UUID("00000000-0000-4000-8000-000000000001")


class ScenarioBaselineTests(unittest.TestCase):
    def registration(self, **overrides: object) -> TargetRegistration:
        return TargetRegistration.model_validate({
            "name": "Bank", "base_url": "http://127.0.0.1:8003",
            "reset": {"path": "/reset"}, "observation": {"path": "/observe"},
            **overrides,
        })

    def baseline(self, **overrides: object) -> ScenarioBaseline:
        return ScenarioBaseline.model_validate({
            "fixture_id": "bank-v1", "configuration": {"assignments": []},
            "observation_expectations": {"assertions": [
                {"kind": "json_value", "assertion_id": "fixture",
                 "path": ["fixture"], "expected": "bank-v1"},
            ]}, **overrides,
        })

    def test_target_round_trip_reuses_contracts(self) -> None:
        result = ScenarioTarget(target_id=TARGET_ID, registration=self.registration())
        self.assertEqual(result.registration.reset, ResetContract(path="/reset"))
        self.assertEqual(
            result.registration.observation, ObservationContract(path="/observe")
        )
        self.assertEqual(
            ScenarioTarget.model_validate_json(result.model_dump_json()), result
        )

    def test_target_id_is_required_non_nil_and_strict(self) -> None:
        for value in (UUID(int=0), str(TARGET_ID), 1, True, None):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                ScenarioTarget(target_id=value, registration=self.registration())
        with self.assertRaises(ValidationError):
            ScenarioTarget(registration=self.registration())

    def test_external_destinations_and_unsafe_paths_rejected(self) -> None:
        for overrides in ({"base_url": "https://example.com"},
                          {"reset": {"path": "/../reset"}},
                          {"observation": {"path": "//example.com"}},
                          {"reset": {"path": "/reset", "method": "GET"}}):
            with self.assertRaises(ValidationError):
                ScenarioTarget(target_id=TARGET_ID, registration={
                    **self.registration().model_dump(), **overrides,
                })

    def test_bypass_constructed_nested_contracts_are_revalidated(self) -> None:
        invalid_reset = ResetContract.model_construct(path="/../reset", method="POST")
        invalid_observation = ObservationContract.model_construct(
            path="/observe", method="POST"
        )
        for invalid in (
            self.registration().model_copy(update={"reset": invalid_reset}),
            self.registration().model_copy(update={"observation": invalid_observation}),
            self.registration().model_copy(update={"base_url": "http://evil.invalid"}),
        ):
            with self.assertRaises(ValidationError):
                ScenarioTarget(target_id=TARGET_ID, registration=invalid)

    def test_baseline_round_trip_and_no_verification_claim(self) -> None:
        result = self.baseline()
        self.assertEqual(result.reset, "required")
        self.assertEqual(result.configuration.to_state().assignments, ())
        self.assertEqual(
            ScenarioBaseline.model_validate_json(result.model_dump_json()), result
        )
        self.assertNotIn("verified", result.model_dump())

    def test_baseline_requires_evidence_and_explicit_configuration(self) -> None:
        for value in ({}, {"assertions": []}, None):
            with self.assertRaises(ValidationError):
                self.baseline(observation_expectations=value)
        for field in ("configuration", "fixture_id", "observation_expectations"):
            payload = self.baseline().model_dump()
            del payload[field]
            with self.assertRaises(ValidationError):
                ScenarioBaseline.model_validate(payload)

    def test_reset_cannot_be_skipped_and_unknown_fields_rejected(self) -> None:
        for value in ("skip", "verified", True, None):
            with self.assertRaises(ValidationError):
                self.baseline(reset=value)
        for field in ("authorized", "verified", "url", "command"):
            with self.assertRaises(ValidationError):
                self.baseline(**{field: "synthetic"})

    def test_nested_configuration_bypass_and_frozen_models(self) -> None:
        invalid = ScenarioConfiguration.model_construct(assignments="invalid")
        with self.assertRaises(ValidationError):
            self.baseline(configuration=invalid)
        result = self.baseline()
        with self.assertRaises(ValidationError):
            result.fixture_id = "other"


if __name__ == "__main__":
    unittest.main()
