"""Safe YAML and F13 compose; no target authorization is inferred."""

import json
import unittest
from pathlib import Path
from uuid import uuid4

from app.scenario_bank_fixtures import BANK_FLAG_NAMES, build_bank_scenarios
from app.scenario_validation import validate_scenario
from app.scenario_yaml import (
    ScenarioYamlError,
    bounded_document,
    dump_yaml_scenario,
    load_yaml_scenario,
    read_bounded_file,
)
from app.target_registry import TargetRegistry
from app.targets import TargetRegistration


class ScenarioYamlTests(unittest.TestCase):
    def setUp(self):
        self.registry = TargetRegistry()
        target = self.registry.register(
            TargetRegistration(
                name="Bank",
                base_url="http://127.0.0.1:8003",
                reset={"path": "/reset"},
                observation={"path": "/observe"},
            )
        )
        self.scenarios = build_bank_scenarios(
            target, dict(zip(BANK_FLAG_NAMES, range(1, 7)))
        )

    def test_matched_fixture_roundtrip_and_registered_validation(self):
        for scenario in self.scenarios:
            parsed = load_yaml_scenario(dump_yaml_scenario(scenario).encode())
            self.assertEqual(parsed, scenario)
            self.assertEqual(
                validate_scenario(parsed, self.registry).scenario, scenario
            )

    def test_json_is_yaml_subset(self):
        self.assertEqual(
            load_yaml_scenario(self.scenarios[0].model_dump_json().encode()),
            self.scenarios[0],
        )

    def test_examples_validate_structure_but_have_no_trusted_binding(self):
        directory = Path(__file__).resolve().parents[2] / "examples/scenarios"
        for path in directory.glob("*.yaml"):
            scenario = load_yaml_scenario(read_bounded_file(path))
            with self.assertRaises(ValueError):
                validate_scenario(scenario, self.registry)

    def test_duplicate_keys_nested_and_merge_rejected(self):
        for raw in (b"x: 1\nx: 2", b"x: {y: 1, y: 2}", b"x: {<<: {a: 1}}"):
            with self.assertRaises(ScenarioYamlError):
                bounded_document(raw)

    def test_tags_and_python_objects_rejected(self):
        for raw in (
            b"!!python/object/apply:os.system ['anything']",
            b"x: !custom y",
            b"x: !!str 1",
        ):
            with self.assertRaises(ScenarioYamlError):
                bounded_document(raw)

    def test_aliases_anchors_and_recursive_documents_rejected(self):
        for raw in (b"x: &a [*a]", b"x: &a [1]\ny: *a", b"x: *undefined"):
            with self.assertRaises(ScenarioYamlError):
                bounded_document(raw)

    def test_depth_nodes_and_bytes_bounded(self):
        for raw in (
            b"x: " + b"[" * 25 + b"0" + b"]" * 25,
            b"x: [" + b"0," * 4097 + b"]",
            b"x: " + b"a" * 65536,
            b"",
        ):
            with self.assertRaises(ScenarioYamlError):
                bounded_document(raw)

    def test_malformed_multidoc_utf8_and_top_level_rejected(self):
        for raw in (b"x: [", b"x: 1\n---\ny: 2", b"\xff", b"[1,2]", b"null"):
            with self.assertRaises(ScenarioYamlError):
                bounded_document(raw)

    def test_boolean_integer_and_null_types_preserved(self):
        raw = json.loads(bounded_document(b"a: true\nb: 1\nc: null\nd: false\ne: yes"))
        self.assertIs(raw["a"], True)
        self.assertIs(type(raw["b"]), int)
        self.assertIsNone(raw["c"])
        self.assertIs(raw["d"], False)
        self.assertEqual(raw["e"], "yes")

    def test_invalid_numeric_and_nonfinite_values_rejected(self):
        for raw in (
            b"x: .nan",
            b"x: .inf",
            b"x: 01",
            b"x: 0xff",
            b"x: 999999999999999999999999999999",
        ):
            with self.assertRaises(ScenarioYamlError):
                bounded_document(raw)

    def test_unknown_fields_and_executable_expressions_rejected(self):
        raw = self.scenarios[0].model_dump(mode="json")
        for key in ("eval", "shell", "unsupported"):
            with self.assertRaises(ScenarioYamlError):
                load_yaml_scenario(json.dumps({**raw, key: "x"}).encode())

    def test_unsafe_path_and_bad_boolean_declaration_rejected(self):
        for path in ("https://example.com", "//evil", "/../observe", "/%2e/observe"):
            raw = self.scenarios[0].model_dump(mode="json")
            raw["program"]["steps"][-1]["path"] = path
            with self.assertRaises(ScenarioYamlError):
                load_yaml_scenario(json.dumps(raw).encode())
        raw = self.scenarios[0].model_dump(mode="json")
        raw["baseline"]["configuration"]["assignments"][0]["value"] = 1
        with self.assertRaises(ScenarioYamlError):
            load_yaml_scenario(json.dumps(raw).encode())

    def test_unregistered_target_and_broken_continuity_not_authorized(self):
        scenario = self.scenarios[0]
        raw = scenario.model_dump(mode="json")
        raw["target"]["target_id"] = str(uuid4())
        parsed = load_yaml_scenario(json.dumps(raw).encode())
        with self.assertRaises(ValueError):
            validate_scenario(parsed, self.registry)
        raw = scenario.model_dump(mode="json")
        raw["program"]["steps"][0]["change"]["previous_value"] = True
        with self.assertRaises(ScenarioYamlError):
            load_yaml_scenario(json.dumps(raw).encode())
