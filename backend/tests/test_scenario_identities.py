"""Synthetic identity declarations never evaluate or persist SDK identities."""

import unittest

from pydantic import TypeAdapter, ValidationError

from app.scenario_identities import (
    MAX_IDENTITIES,
    MAX_TRAITS_PER_IDENTITY,
    EnvironmentEvaluation,
    EvaluationContext,
    IdentityEvaluation,
    ScenarioIdentities,
    ScenarioIdentity,
    TraitDeclaration,
)


class ScenarioIdentityTests(unittest.TestCase):
    def identity(self, index: int = 0) -> dict:
        return {"cohort_id": f"cohort-{index}", "identifier": f"test-user-{index}"}

    def test_traits_canonicalize_and_json_round_trip(self) -> None:
        result = ScenarioIdentity(**self.identity(), traits=[
            {"name": "tier", "value": "premium"}, {"name": "age", "value": 3},
        ])
        self.assertEqual(tuple(t.name for t in result.traits), ("age", "tier"))
        self.assertEqual(
            ScenarioIdentity.model_validate_json(result.model_dump_json()), result
        )

    def test_duplicates_rejected(self) -> None:
        first = self.identity()
        for second in (first, {**self.identity(1), "cohort_id": first["cohort_id"]},
                       {**self.identity(1), "identifier": first["identifier"]}):
            with self.assertRaises(ValidationError):
                ScenarioIdentities(identities=[first, second])
        for value in (1, 2):
            with self.assertRaises(ValidationError):
                ScenarioIdentity(**first, traits=[
                    {"name": "age", "value": 1}, {"name": "age", "value": value},
                ])

    def test_collection_limits(self) -> None:
        self.assertEqual(ScenarioIdentities().identities, ())
        items = [self.identity(i) for i in range(MAX_IDENTITIES + 1)]
        self.assertEqual(
            len(ScenarioIdentities(identities=items[:-1]).identities), MAX_IDENTITIES
        )
        with self.assertRaises(ValidationError):
            ScenarioIdentities(identities=items)
        traits = [{"name": f"t{i}", "value": i}
                  for i in range(MAX_TRAITS_PER_IDENTITY + 1)]
        self.assertEqual(
            len(ScenarioIdentity(**self.identity(), traits=traits[:-1]).traits),
            MAX_TRAITS_PER_IDENTITY,
        )
        with self.assertRaises(ValidationError):
            ScenarioIdentity(**self.identity(), traits=traits)

    def test_identifiers_and_unknown_fields(self) -> None:
        for field, invalid in (("cohort_id", "x" * 65),
                               ("identifier", "x" * 129)):
            for value in (invalid, "", "a b", "a@example.com", 1, True):
                with self.subTest(field=field), self.assertRaises(ValidationError):
                    ScenarioIdentity(**{**self.identity(), field: value})
        for field in ("url", "command", "authorized", "persist"):
            with self.assertRaises(ValidationError):
                ScenarioIdentity(**self.identity(), **{field: True})

    def test_scalar_traits_preserve_types_and_reject_objects(self) -> None:
        for value in (None, True, 1, "1"):
            trait = TraitDeclaration(name="trait", value=value)
            restored = TraitDeclaration.model_validate_json(trait.model_dump_json())
            self.assertIs(type(restored.value), type(value))
        for value in ([], {}, 1.5, float("nan")):
            with self.assertRaises(ValidationError):
                TraitDeclaration(name="trait", value=value)

    def test_discriminated_evaluation_context(self) -> None:
        adapter = TypeAdapter(EvaluationContext)
        self.assertIsInstance(
            adapter.validate_python({"kind": "environment"}), EnvironmentEvaluation
        )
        self.assertIsInstance(
            adapter.validate_json('{"kind":"identity","cohort_id":"premium"}'),
            IdentityEvaluation,
        )
        for value in ({}, {"kind": "segment"}, {"kind": "identity"},
                      {"kind": "environment", "cohort_id": "premium"}):
            with self.assertRaises(ValidationError):
                adapter.validate_python(value)

    def test_aliasing_immutability_and_nested_bypass(self) -> None:
        traits = [{"name": "tier", "value": "premium"}]
        identity = ScenarioIdentity(**self.identity(), traits=traits)
        traits[0]["value"] = "standard"
        self.assertEqual(identity.traits[0].value, "premium")
        with self.assertRaises(ValidationError):
            identity.traits[0].value = "standard"
        invalid = TraitDeclaration.model_construct(name="tier", value={})
        with self.assertRaises(ValidationError):
            ScenarioIdentity(**self.identity(), traits=(invalid,))
        invalid_identity = ScenarioIdentity.model_construct(**self.identity(),
                                                           traits=(invalid,))
        with self.assertRaises(ValidationError):
            ScenarioIdentities(identities=(invalid_identity,))

    def test_iterators_are_not_consumed(self) -> None:
        def forbidden():
            raise AssertionError("Iterator must not be consumed")
            yield  # pragma: no cover

        for value in (None, {}, "[]", forbidden()):
            with self.assertRaises(ValidationError):
                ScenarioIdentity(**self.identity(), traits=value)
            with self.assertRaises(ValidationError):
                ScenarioIdentities(identities=value)


if __name__ == "__main__":
    unittest.main()
