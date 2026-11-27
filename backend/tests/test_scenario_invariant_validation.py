"""Invariant relationships checked without HTTP or business evaluation."""

import unittest
from copy import deepcopy
from itertools import permutations

from test_scenario_models import parse, scenario_payload

from app.scenario_invariant_validation import validate_invariant_references


def retry_payload() -> dict:
    payload = scenario_payload()
    observe = payload["program"]["steps"][0]
    transfer = {**deepcopy(observe), "method": "POST", "path": "/transactions",
                "body_fields": [{"name": "idempotency_key", "value": "same"}]}
    payload["program"]["steps"] = [
        {**deepcopy(transfer), "operation_id": "first"},
        {**deepcopy(observe), "operation_id": "before"},
        {**deepcopy(transfer), "operation_id": "retry"},
        {**deepcopy(observe), "operation_id": "after"},
    ]
    payload["invariants"] = [{
        "kind": "idempotency", "invariant_id": "retry-check",
        "first_operation_id": "first", "before_retry_observation_id": "before",
        "retry_operation_id": "retry", "after_retry_observation_id": "after",
    }]
    return payload


class ScenarioInvariantValidationTests(unittest.TestCase):
    def validate(self, payload: dict) -> None:
        validate_invariant_references(parse(payload))

    def test_bank_reference_must_be_verification_observation(self) -> None:
        payload = scenario_payload()
        payload["invariants"] = [{"kind": "bank_consistency", "invariant_id": "bank",
                                  "observation_operation_id": "observe",
                                  "expected_total_cents": 150000}]
        self.validate(payload)
        for override in ({"method": "POST"}, {"path": "/health"},
                         {"purpose": "setup"}):
            changed = deepcopy(payload)
            changed["program"]["steps"][0].update(override)
            with self.assertRaises(ValueError):
                self.validate(changed)

    def test_each_missing_retry_reference_rejected(self) -> None:
        for field in ("first_operation_id", "before_retry_observation_id",
                      "retry_operation_id", "after_retry_observation_id"):
            payload = retry_payload()
            payload["invariants"][0][field] = "missing"
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.validate(payload)

    def test_all_retry_order_permutations(self) -> None:
        payload = retry_payload()
        steps = payload["program"]["steps"]
        for order in permutations(range(4)):
            payload["program"]["steps"] = [steps[i] for i in order]
            if order == (0, 1, 2, 3):
                self.validate(payload)
            else:
                with self.subTest(order=order), self.assertRaises(ValueError):
                    self.validate(payload)

    def test_retry_request_must_match_path_body_and_method(self) -> None:
        for override in ({"path": "/settle"}, {"body_fields": []},
                         {"method": "GET", "body_fields": []}):
            payload = retry_payload()
            payload["program"]["steps"][2].update(override)
            with self.assertRaises(ValueError):
                self.validate(payload)

    def test_retry_body_equality_must_preserve_scalar_types(self) -> None:
        for first, retry in ((True, 1), (1, True), (False, 0), (0, False)):
            payload = retry_payload()
            payload["program"]["steps"][0]["body_fields"] = [
                {"name": "amount", "value": first},
            ]
            payload["program"]["steps"][2]["body_fields"] = [
                {"name": "amount", "value": retry},
            ]
            with self.subTest(first=first, retry=retry), self.assertRaises(ValueError):
                self.validate(payload)

    def test_every_retry_context_must_match_invariant(self) -> None:
        for index in range(4):
            payload = retry_payload()
            payload["program"]["steps"][index]["evaluation"] = {
                "kind": "identity", "cohort_id": "premium",
            }
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.validate(payload)

    def test_mutations_in_measurement_window_rejected(self) -> None:
        for extra in (
            {"kind": "configuration", "step_id": "change", "change": {
                "flag_id": 1, "previous_value": False, "new_value": True}},
            {**retry_payload()["program"]["steps"][0], "operation_id": "extra"},
        ):
            for position in (2, 3):
                payload = retry_payload()
                payload["program"]["steps"].insert(position, extra)
                with self.assertRaises(ValueError):
                    self.validate(payload)

    def test_additional_observation_reads_allowed(self) -> None:
        payload = retry_payload()
        payload["program"]["steps"].insert(2, {
            **deepcopy(payload["program"]["steps"][1]), "operation_id": "extra-read",
        })
        self.validate(payload)

    def test_bank_context_mismatch_and_configuration_reference_rejected(self) -> None:
        payload = scenario_payload()
        payload["invariants"] = [{"kind": "bank_consistency", "invariant_id": "bank",
                                  "observation_operation_id": "observe",
                                  "expected_total_cents": 150000,
                                  "evaluation": {"kind": "identity",
                                                 "cohort_id": "premium"}}]
        with self.assertRaises(ValueError):
            self.validate(payload)
        payload["invariants"][0].pop("evaluation")
        payload["program"]["steps"] = [{"kind": "configuration", "step_id": "observe",
                                          "change": {"flag_id": 1,
                                                     "previous_value": False,
                                                     "new_value": True}}]
        with self.assertRaises(ValueError):
            self.validate(payload)


if __name__ == "__main__":
    unittest.main()
