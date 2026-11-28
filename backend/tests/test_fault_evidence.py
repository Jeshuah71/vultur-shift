"""Failure normalization and redacted differences use structured evidence only."""

import unittest
from datetime import timedelta
from unittest.mock import patch
from uuid import UUID, uuid4

from pydantic import ValidationError
from test_experiment_evidence import example_record

from app.experiment_diff import (
    diff_experiments,
    diff_remote_configurations,
    typed_value_diff,
)
from app.experiment_models import HttpEvidence, evidence_fingerprint
from app.failure_fingerprints import fingerprint_experiment, group_failures
from app.invariant_checks import combine_checks, evaluated_check, unevaluable_check
from app.scenario_assertions import ResponseExpectations, StatusAssertion
from app.scenario_identities import EnvironmentEvaluation, IdentityEvaluation
from app.scenario_models import ScenarioDefinition
from app.snapshot_models import FeatureSnapshot, SnapshotValue


def declared_record():
    record = example_record()
    declaration = ScenarioDefinition.model_validate(
        {
            "scenario_id": record.scenario_id,
            "target": {
                "target_id": UUID(int=1),
                "registration": {
                    "name": "Bank",
                    "base_url": "http://127.0.0.1:8003",
                    "reset": {"path": "/reset"},
                    "observation": {"path": "/observe"},
                },
            },
            "baseline": {
                "fixture_id": "bank-v1",
                "configuration": {
                    "assignments": [
                        {"flag_id": 1, "value": False},
                        {"flag_id": 2, "value": False},
                    ]
                },
                "observation_expectations": {
                    "assertions": [
                        {"kind": "status", "assertion_id": "baseline", "expected": 200}
                    ]
                },
            },
            "program": {
                "steps": [
                    {
                        "kind": "configuration",
                        "step_id": f"flag-{flag}",
                        "change": {
                            "flag_id": flag,
                            "previous_value": False,
                            "new_value": True,
                        },
                    }
                    for flag in (1, 2)
                ]
                + [
                    {
                        "kind": "http",
                        "operation_id": "observe",
                        "method": "GET",
                        "path": "/observe",
                        "expectations": {
                            "assertions": [
                                {
                                    "kind": "status",
                                    "assertion_id": "status",
                                    "expected": 200,
                                }
                            ]
                        },
                    }
                ]
            },
            "invariants": [
                {
                    "kind": "bank_consistency",
                    "invariant_id": "integrity",
                    "observation_operation_id": "observe",
                    "expected_total_cents": 150000,
                    "checks": ["ledger_conservation"],
                }
            ],
        }
    )
    operation = declaration.program.steps[-1]
    record = record.model_copy(
        update={
            "workload_fingerprint": evidence_fingerprint(
                [
                    operation.model_dump(
                        mode="json",
                        include={"method", "path", "body_fields", "evaluation"},
                    )
                ]
            ),
            "assertion_spec_fingerprint": evidence_fingerprint(
                [operation.expectations.model_dump(mode="json")]
            ),
            "invariant_spec_fingerprint": evidence_fingerprint(
                [item.model_dump(mode="json") for item in declaration.invariants]
            ),
        }
    )
    return record, declaration


class FaultEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("No network"))
        )
        self.safe, self.failed = example_record(), example_record(unsafe=True)

    def test_success_has_no_structured_failure_fingerprint(self):
        result = fingerprint_experiment(self.safe)
        self.assertEqual(
            (result.fingerprint, result.category, result.tokens), (None, "none", ())
        )

    def test_signature_excludes_random_identity_time_duration_and_business_values(self):
        changed = self.failed.model_copy(
            update={
                "experiment_id": uuid4(),
                "started_at": self.failed.started_at + timedelta(days=1),
                "completed_at": self.failed.completed_at + timedelta(days=1),
                "final_business_fingerprint": "f" * 64,
                "transitions": tuple(
                    t.model_copy(update={"operation_id": uuid4()})
                    for t in self.failed.transitions
                ),
                "http_results": tuple(
                    h.model_copy(update={"duration_seconds": 123.0})
                    for h in self.failed.http_results
                ),
            }
        )
        self.assertEqual(
            fingerprint_experiment(self.failed), fingerprint_experiment(changed)
        )

    def test_assertion_identifiers_and_error_classes_are_meaningful(self):
        failed_http = self.failed.http_results[0].model_copy(
            update={
                "status": "assertion_failed",
                "code": "assertions_failed",
                "failed_assertion_ids": ("status",),
            }
        )
        a = self.failed.model_copy(update={"http_results": (failed_http,)})
        b = self.failed.model_copy(
            update={
                "http_results": (
                    failed_http.model_copy(update={"failed_assertion_ids": ("body",)}),
                )
            }
        )
        self.assertNotEqual(
            fingerprint_experiment(a).fingerprint, fingerprint_experiment(b).fingerprint
        )
        different_status = a.model_copy(
            update={
                "http_results": (failed_http.model_copy(update={"status_code": 500}),)
            }
        )
        self.assertNotEqual(
            fingerprint_experiment(a).fingerprint,
            fingerprint_experiment(different_status).fingerprint,
        )
        self.assertTrue(
            any(t.assertion_id == "status" for t in fingerprint_experiment(a).tokens)
        )

    def test_unevaluable_is_not_an_invariant_violation(self):
        record = self.failed.model_copy(
            update={
                "invariants": (
                    combine_checks(
                        "integrity",
                        EnvironmentEvaluation(),
                        (unevaluable_check("ledger", "missing_field"),),
                    ),
                )
            }
        )
        result = fingerprint_experiment(record)
        self.assertEqual(result.category, "unevaluable")
        self.assertTrue(any(t.kind == "invariant_unevaluable" for t in result.tokens))
        self.assertFalse(any(t.kind == "invariant_violation" for t in result.tokens))
        self.assertNotEqual(
            result.fingerprint, fingerprint_experiment(self.failed).fingerprint
        )

    def test_transport_unknown_and_recovery_failure_are_distinct(self):
        timeout = HttpEvidence(
            operation_id="observe",
            sequence=3,
            status="timeout",
            code="request_timeout",
            request_outcome="unknown",
            duration_seconds=0.0,
        )
        record = self.failed.model_copy(
            update={
                "execution": "unknown",
                "code": "outcome_unknown",
                "recovery": "incomplete",
                "http_results": (timeout,),
            }
        )
        tokens = fingerprint_experiment(record).tokens
        self.assertTrue(
            any(
                t.kind == "http_error" and t.error_class == "request_timeout"
                for t in tokens
            )
        )
        self.assertTrue(any(t.kind == "recovery_error" for t in tokens))

    def test_grouping_is_deterministic_and_context_scoped(self):
        repeat = self.failed.model_copy(update={"experiment_id": uuid4()})
        other = self.failed.model_copy(
            update={"experiment_id": uuid4(), "scope_fingerprint": "f" * 64}
        )
        records = (self.safe, self.failed, repeat, other)
        grouped = group_failures(records)
        self.assertEqual(grouped, group_failures(tuple(reversed(records))))
        self.assertEqual(len(grouped.groups), 2)
        self.assertEqual(sorted(len(g.experiment_ids) for g in grouped.groups), [1, 2])
        self.assertEqual(grouped.without_failure_ids, (self.safe.experiment_id,))

    def test_grouping_rejects_duplicate_or_unbounded_sources(self):
        for records in (
            (self.failed, self.failed),
            [self.failed],
            iter([self.failed]),
            (self.failed,) * 1025,
        ):
            with self.assertRaises(ValueError):
                group_failures(records)

    def test_signature_has_no_raw_private_or_unstable_content(self):
        result = fingerprint_experiment(self.failed).model_dump_json()
        for value in (
            str(self.failed.experiment_id),
            str(self.failed.transitions[0].operation_id),
            "duration_seconds",
            "started_at",
            "request_body",
        ):
            self.assertNotIn(value, result)
        with self.assertRaises(ValidationError):
            fingerprint_experiment(
                self.failed.model_copy(update={"execution": "invented"})
            )

    def test_reordered_check_collections_produce_same_signature(self):
        checks = (
            evaluated_check("a", checked_items=1, violations=1),
            evaluated_check("b", checked_items=1, violations=1),
        )
        a = self.failed.model_copy(
            update={
                "invariants": (
                    combine_checks("integrity", EnvironmentEvaluation(), checks),
                )
            }
        )
        b = a.model_copy(
            update={
                "invariants": (
                    combine_checks(
                        "integrity", EnvironmentEvaluation(), tuple(reversed(checks))
                    ),
                )
            }
        )
        self.assertEqual(
            fingerprint_experiment(a).fingerprint, fingerprint_experiment(b).fingerprint
        )

    def test_cohort_grouping_does_not_merge_same_failure_across_identities(self):
        context = IdentityEvaluation(cohort_id="synthetic-a")
        other = self.failed.model_copy(
            update={
                "experiment_id": uuid4(),
                "cohort": context,
                "identity_fingerprint": "a" * 64,
                "invariants": tuple(
                    i.model_copy(update={"evaluation": context})
                    for i in self.failed.invariants
                ),
            }
        )
        self.assertEqual(
            fingerprint_experiment(other).fingerprint,
            fingerprint_experiment(self.failed).fingerprint,
        )
        self.assertEqual(len(group_failures((self.failed, other)).groups), 2)

    def test_boolean_chain_reconstructs_without_inverting_state_hashes(self):
        result = diff_experiments(self.safe, self.failed)
        self.assertEqual(result.initial.availability, "compared")
        self.assertEqual(result.final.availability, "compared")
        self.assertTrue(all(v.changed is False for v in result.final.values))
        self.assertTrue(result.transition_order_changed)
        self.assertEqual(result.invariant_differences[0].invariant_id, "integrity")

    def test_missing_flag_evidence_is_unavailable_not_invented(self):
        partial = self.failed.model_copy(update={"flag_ids": (1, 2, 3)})
        result = diff_experiments(partial, partial)
        self.assertEqual(result.initial.availability, "unavailable")
        self.assertTrue(
            all(v.changed is None and v.left is None for v in result.initial.values)
        )

    def test_uncertain_or_forged_chain_cannot_claim_final_values(self):
        for transition in (
            self.failed.transitions[0].model_copy(
                update={"status": "uncertain", "observation": "unknown"}
            ),
            self.failed.transitions[0].model_copy(
                update={"target_state_id": self.failed.final_state_id}
            ),
        ):
            record = self.failed.model_copy(
                update={"transitions": (transition, self.failed.transitions[1])}
            )
            result = diff_experiments(self.safe, record)
            self.assertFalse(any(v.right_available for v in result.final.values))

    def test_typed_diff_distinguishes_boolean_integer_null_and_missing(self):
        boolean = SnapshotValue(kind="boolean", value=True)
        integer = SnapshotValue(kind="integer", value=1)
        null = SnapshotValue(kind="null", value=None)
        self.assertFalse(typed_value_diff(boolean, integer).equal)
        self.assertFalse(typed_value_diff(None, null).equal)
        self.assertEqual(typed_value_diff(None, null).left.kind, "missing")
        self.assertEqual(typed_value_diff(None, null).right.kind, "null")
        self.assertTrue(typed_value_diff(integer, integer).equal)
        with self.assertRaises(ValueError):
            typed_value_diff(
                SnapshotValue.model_construct(kind="integer", value=True), integer
            )

    def test_typed_diff_redacts_actual_strings_and_preserves_integer_precision(self):
        secret = SnapshotValue(kind="string", value="private-value")
        result = typed_value_diff(secret, secret)
        self.assertTrue(result.equal)
        self.assertNotIn("private-value", result.model_dump_json())
        self.assertFalse(
            typed_value_diff(
                SnapshotValue(kind="integer", value=(1 << 53)),
                SnapshotValue(kind="integer", value=(1 << 53) + 1),
            ).equal
        )

    def test_diff_is_deterministic_excludes_clocks_and_surfaces_context(self):
        before = self.failed.model_dump_json()
        result = diff_experiments(self.safe, self.failed)
        self.assertEqual(result, diff_experiments(self.safe, self.failed))
        self.assertEqual(before, self.failed.model_dump_json())
        changed = self.failed.model_copy(update={"scope_fingerprint": "f" * 64})
        self.assertFalse(diff_experiments(self.safe, changed).context_match)
        self.assertFalse(
            any(
                m.field_name in {"started_at", "completed_at"}
                for m in result.metadata_differences
            )
        )

    def test_declaration_binding_and_malformed_declared_order(self):
        record, scenario = declared_record()
        self.assertEqual(
            diff_experiments(record, record, scenario, scenario).initial.availability,
            "compared",
        )
        other = scenario.model_copy(update={"scenario_id": "different"})
        with self.assertRaises(ValueError):
            diff_experiments(record, record, other, scenario)
        changed_program = scenario.program.model_copy(
            update={
                "steps": (
                    scenario.program.steps[1],
                    scenario.program.steps[0],
                    scenario.program.steps[2],
                )
            }
        )
        with self.assertRaises(ValueError):
            diff_experiments(
                record,
                record,
                scenario.model_copy(update={"program": changed_program}),
                scenario,
            )

    def test_metadata_and_http_errors_are_compared_without_duration_noise(self):
        changed = self.failed.model_copy(
            update={
                "recovery": "manual_required",
                "http_results": (
                    self.failed.http_results[0].model_copy(
                        update={
                            "status": "assertion_failed",
                            "code": "assertions_failed",
                            "failed_assertion_ids": ("status",),
                        }
                    ),
                ),
            }
        )
        result = diff_experiments(self.safe, changed)
        self.assertEqual(result.http_differences[0].operation_id, "observe")
        self.assertTrue(
            any(item.field_name == "recovery" for item in result.metadata_differences)
        )
        duration = self.safe.model_copy(
            update={
                "http_results": tuple(
                    h.model_copy(update={"duration_seconds": 999.0})
                    for h in self.safe.http_results
                )
            }
        )
        self.assertEqual(diff_experiments(self.safe, duration).http_differences, ())

    def test_remote_configuration_identity_missing_and_typed_values(self):
        left = FeatureSnapshot(
            feature_id=1,
            feature_state_id=11,
            enabled=True,
            remote_value=SnapshotValue(kind="integer", value=1),
        )
        right = left.model_copy(
            update={"remote_value": SnapshotValue(kind="boolean", value=True)}
        )
        result = diff_remote_configurations((left,), (right,)).features[0]
        self.assertTrue(result.changed)
        self.assertTrue(result.identity_match)
        self.assertFalse(result.remote_value.equal)
        changed_id = diff_remote_configurations(
            (left,), (left.model_copy(update={"feature_state_id": 12}),)
        ).features[0]
        self.assertFalse(changed_id.identity_match)
        self.assertTrue(changed_id.changed)
        missing = diff_remote_configurations((left,), ()).features[0]
        self.assertEqual(missing.remote_value.right.kind, "missing")

    def test_remote_configuration_revalidates_and_bounds_inputs(self):
        feature = FeatureSnapshot(
            feature_id=1,
            feature_state_id=11,
            enabled=True,
            remote_value=SnapshotValue(kind="null", value=None),
        )
        for values in ([feature], iter([feature]), (feature, feature), (feature,) * 11):
            with self.assertRaises(ValueError):
                diff_remote_configurations(values, ())
        with self.assertRaises(ValueError):
            diff_remote_configurations((feature.model_copy(update={"enabled": 1}),), ())

    def test_assertion_definition_differences_are_explicit_and_redacted(self):
        left, declaration = declared_record()
        operation = declaration.program.steps[-1]
        expectations = ResponseExpectations(
            assertions=(StatusAssertion(assertion_id="status", expected=201),)
        )
        operation = operation.model_copy(update={"expectations": expectations})
        changed = declaration.model_copy(
            update={
                "program": declaration.program.model_copy(
                    update={
                        "steps": (*declaration.program.steps[:-1], operation),
                    }
                )
            }
        )
        right = left.model_copy(
            update={
                "execution": "failed",
                "code": "http_failed",
                "assertion_spec_fingerprint": evidence_fingerprint(
                    [expectations.model_dump(mode="json")]
                ),
                "http_results": (
                    left.http_results[0].model_copy(
                        update={
                            "status": "assertion_failed",
                            "code": "assertions_failed",
                            "failed_assertion_ids": ("status",),
                        }
                    ),
                ),
            }
        )
        result = diff_experiments(left, right, declaration, changed)
        self.assertTrue(result.assertion_definitions_available)
        self.assertEqual(result.assertion_differences[0].assertion_id, "status")
        assertion = result.assertion_differences[0]
        self.assertEqual(assertion.left.expected.kind, "integer")
        self.assertNotEqual(
            assertion.left.expected.fingerprint, assertion.right.expected.fingerprint
        )
        self.assertFalse(diff_experiments(left, right).assertion_definitions_available)

    def test_invariant_diagnostic_count_changes_are_compared(self):
        changed = self.failed.model_copy(
            update={
                "invariants": (
                    combine_checks(
                        "integrity",
                        EnvironmentEvaluation(),
                        (evaluated_check("ledger", checked_items=2, violations=2),),
                    ),
                )
            }
        )
        result = diff_experiments(self.failed, changed)
        check = result.invariant_differences[0].checks[0]
        self.assertEqual((check.left_violations, check.right_violations), (1, 2))


if __name__ == "__main__":
    unittest.main()
