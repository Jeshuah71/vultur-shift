"""Whole-document structural limits, not execution or semantic validation."""

import unittest

from pydantic import ValidationError

from app.scenario_models import MAX_SCENARIO_BYTES, ScenarioDefinition


def scenario_payload() -> dict:
    """Synthetic reusable input; registry binding is deliberately separate."""
    return {
        "scenario_id": "bank-demo",
        "target": {
            "target_id": "00000000-0000-4000-8000-000000000001",
            "registration": {"name": "Bank", "base_url": "http://127.0.0.1:8003",
                             "reset": {"path": "/reset"},
                             "observation": {"path": "/observe"}},
        },
        "baseline": {"fixture_id": "bank-v1", "configuration": {"assignments": []},
                     "observation_expectations": {"assertions": [
                         {"kind": "status", "assertion_id": "ok", "expected": 200},
                     ]}},
        "program": {"steps": [{"kind": "http", "operation_id": "observe",
                               "method": "GET", "path": "/observe",
                               "expectations": {"assertions": [
                                   {"kind": "status", "assertion_id": "ok",
                                    "expected": 200},
                               ]}}]},
    }


def parse(payload: dict) -> ScenarioDefinition:
    # JSON is an explicit input boundary: UUID strings become UUID objects.
    import json
    return ScenarioDefinition.model_validate_json(json.dumps(payload))


class ScenarioModelTests(unittest.TestCase):
    def test_composition_defaults_and_round_trip(self) -> None:
        result = parse(scenario_payload())
        self.assertEqual(result.schema_version, "scenario-v1")
        self.assertEqual(result.identities.identities, ())
        self.assertEqual(result.invariants, ())
        self.assertEqual(
            ScenarioDefinition.model_validate_json(result.model_dump_json()), result
        )

    def test_invariant_ids_definitions_and_limit(self) -> None:
        payload = scenario_payload()
        invariant = {"kind": "bank_consistency", "invariant_id": "i",
                     "observation_operation_id": "observe",
                     "expected_total_cents": 150000}
        for second in ({**invariant, "expected_total_cents": 0},
                       {**invariant, "invariant_id": "other"}):
            payload["invariants"] = [invariant, second]
            with self.assertRaises(ValidationError):
                parse(payload)
        payload["invariants"] = [
            {**invariant, "invariant_id": f"i{i}", "observation_operation_id": f"o{i}"}
            for i in range(16)
        ]
        self.assertEqual(len(parse(payload).invariants), 16)
        payload["invariants"].append({**invariant, "invariant_id": "extra"})
        with self.assertRaises(ValidationError):
            parse(payload)

    def test_aggregate_assertion_boundary_includes_baseline(self) -> None:
        payload = scenario_payload()
        template = payload["program"]["steps"][0]
        payload["program"]["steps"] = [
            {**template, "operation_id": f"o{i}", "expectations": {"assertions": [
                {"kind": "status", "assertion_id": f"a{j}", "expected": 100 + j}
                for j in range(count)
            ]}} for i, count in enumerate((32, 32, 32, 31))
        ]
        parse(payload)
        payload["program"]["steps"][-1]["expectations"]["assertions"].append(
            {"kind": "status", "assertion_id": "a31", "expected": 131}
        )
        with self.assertRaisesRegex(ValidationError, "assertion budget"):
            parse(payload)

    def test_serialized_document_size(self) -> None:
        payload = scenario_payload()
        template = payload["program"]["steps"][0]
        payload["program"]["steps"] = [
            {**template, "operation_id": f"o{i}", "expectations": {"assertions": [
                {"kind": "json_value", "assertion_id": f"a{j}", "path": [j],
                 "expected": "x" * 3000} for j in range(24)
            ]}} for i in range(4)
        ]
        with self.assertRaisesRegex(ValidationError, "byte limit"):
            parse(payload)
        payload["program"]["steps"] = payload["program"]["steps"][:2]
        self.assertLess(
            len(parse(payload).model_dump_json().encode()), MAX_SCENARIO_BYTES
        )

    def test_unknown_version_and_execution_fields_rejected(self) -> None:
        for overrides in ({"schema_version": "scenario-v2"}, {"authorized": True},
                          {"command": "synthetic"}, {"credentials": "synthetic"}):
            with self.assertRaises(ValidationError):
                parse({**scenario_payload(), **overrides})

    def test_required_composition_parts(self) -> None:
        for field in ("scenario_id", "target", "baseline", "program"):
            payload = scenario_payload()
            del payload[field]
            with self.assertRaises(ValidationError):
                parse(payload)

    def test_input_aliases_and_outer_revalidation(self) -> None:
        payload = scenario_payload()
        result = parse(payload)
        payload["program"]["steps"].clear()
        self.assertEqual(len(result.program.steps), 1)
        invalid = result.model_copy(update={"invariants": "invalid"})
        with self.assertRaises(ValidationError):
            ScenarioDefinition.model_validate(invalid)
        with self.assertRaises(ValidationError):
            result.scenario_id = "changed"

    def test_invariant_iterators_not_consumed(self) -> None:
        def forbidden():
            raise AssertionError("Iterator must not be consumed")
            yield  # pragma: no cover

        result = parse(scenario_payload())
        with self.assertRaises(ValidationError):
            ScenarioDefinition.model_validate({**result.model_dump(),
                                               "invariants": forbidden()})


if __name__ == "__main__":
    unittest.main()
