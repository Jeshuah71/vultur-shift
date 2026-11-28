"""History/comparison/coverage use recorded evidence, never planned success."""

import sqlite3
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID, uuid4

from pydantic import ValidationError

from app.experiment_comparison import compare_experiments
from app.experiment_history import ExperimentHistoryError, ExperimentHistoryStore
from app.experiment_models import (
    ChronologyEvent,
    ExperimentRecord,
    HttpEvidence,
    TransitionEvidence,
    evidence_fingerprint,
)
from app.invariant_checks import combine_checks, evaluated_check, unevaluable_check
from app.scenario_identities import EnvironmentEvaluation, IdentityEvaluation
from app.snapshot_store import SnapshotStore
from app.state_generator import BooleanStateSpace, ConfigurationState
from app.state_graph import build_state_graph
from app.transition_coverage import summarize_transition_coverage


def example_record(*, unsafe=False, experiment_id=None):
    values = {1: False, 2: False}
    initial = ConfigurationState(tuple(values.items())).state_id
    transitions = []
    for sequence, flag in enumerate((2, 1) if unsafe else (1, 2), 1):
        source = ConfigurationState(tuple(values.items())).state_id
        values[flag] = True
        target = ConfigurationState(tuple(values.items())).state_id
        transitions.append(
            TransitionEvidence(
                step_id=f"flag-{flag}",
                sequence=sequence,
                operation_id=uuid4(),
                source_state_id=source,
                target_state_id=target,
                flag_id=flag,
                previous_value=False,
                new_value=True,
                status="confirmed",
                observation=("failed" if unsafe else "passed")
                if sequence == 2
                else "unknown",
            )
        )
    invariant = combine_checks(
        "integrity",
        EnvironmentEvaluation(),
        (evaluated_check("ledger", checked_items=1, violations=int(unsafe)),),
    )
    return ExperimentRecord(
        experiment_id=experiment_id or uuid4(),
        scenario_id="engine-first" if unsafe else "schema-first",
        target_id=UUID(int=1),
        scope_fingerprint="a" * 64,
        started_at=datetime(2026, 11, 28, tzinfo=timezone.utc),
        completed_at=datetime(2026, 11, 28, 0, 0, 1, tzinfo=timezone.utc),
        flag_ids=(1, 2),
        initial_state_id=initial,
        final_state_id=target,
        baseline_verified=True,
        baseline_fingerprint="b" * 64,
        workload_fingerprint="c" * 64,
        assertion_spec_fingerprint="d" * 64,
        invariant_spec_fingerprint="e" * 64,
        workload_completed=True,
        program_completed=True,
        final_configuration_verified=True,
        final_business_fingerprint=evidence_fingerprint(
            {"ledger_rows": 1 if unsafe else 2}
        ),
        execution="failed" if unsafe else "completed",
        code="invariant_failed" if unsafe else "completed",
        recovery="verified",
        application_reset="verified",
        transitions=tuple(transitions),
        http_results=(
            HttpEvidence(
                operation_id="observe",
                sequence=3,
                status="completed",
                code="completed",
                request_outcome="response_received",
                status_code=200,
                duration_seconds=0.01,
            ),
        ),
        invariants=(invariant,),
        chronology=(
            ChronologyEvent(sequence=1, kind="run_started", elapsed_seconds=0.0),
        ),
    )


class ExperimentEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("No network"))
        )
        self.safe, self.unsafe = example_record(), example_record(unsafe=True)
        self.graph = build_state_graph(BooleanStateSpace((1, 2)))

    def test_strict_record_roundtrip_and_no_raw_response_fields(self):
        restored = ExperimentRecord.model_validate_json(self.safe.model_dump_json())
        self.assertEqual(restored, self.safe)
        self.assertNotIn("expected", self.safe.model_dump_json())
        with self.assertRaises(ValidationError):
            ExperimentRecord.model_validate(
                self.safe.model_copy(update={"flag_ids": (True, 2)})
            )
        with self.assertRaises(ValidationError):
            ExperimentRecord.model_validate(
                self.safe.model_copy(update={"baseline_fingerprint": None})
            )

    def test_completed_record_requires_complete_verified_evidence(self):
        for update in (
            {"workload_completed": False},
            {"program_completed": False},
            {"final_configuration_verified": False},
            {"code": "internal_error"},
            {"invariants": self.unsafe.invariants},
        ):
            with self.subTest(update=update), self.assertRaises(ValidationError):
                ExperimentRecord.model_validate(self.safe.model_copy(update=update))

    def test_record_uniqueness_chronology_and_bounds(self):
        for update in (
            {"transitions": (self.safe.transitions[0],) * 2},
            {"http_results": self.safe.http_results * 33},
            {"invariants": self.safe.invariants * 2},
            {
                "chronology": (
                    ChronologyEvent(
                        sequence=2, kind="run_started", elapsed_seconds=0.0
                    ),
                )
            },
            {
                "chronology": (
                    ChronologyEvent(
                        sequence=1, kind="run_started", elapsed_seconds=1.0
                    ),
                    ChronologyEvent(
                        sequence=2, kind="run_finished", elapsed_seconds=0.0
                    ),
                )
            },
        ):
            with self.subTest(update=update), self.assertRaises(ValidationError):
                ExperimentRecord.model_validate(self.safe.model_copy(update=update))

    def test_matched_comparison_observes_divergence_despite_http_success(self):
        result = compare_experiments(self.safe, self.unsafe)
        self.assertTrue(result.comparable)
        self.assertEqual(result.status, "observed_divergence")
        self.assertEqual(result.different_invariant_ids, ("integrity",))
        self.assertTrue(result.business_diverged)
        self.assertEqual(result, compare_experiments(self.safe, self.unsafe))

    def test_comparison_binds_controlled_identity_cohort_evidence(self):
        # Synthetic trusted capture tests comparison, not live SDK evaluation.
        def cohort_record(record, cohort_id):
            cohort = IdentityEvaluation(cohort_id=cohort_id)
            return ExperimentRecord.model_validate(
                record.model_copy(
                    update={
                        "cohort": cohort,
                        "identity_fingerprint": evidence_fingerprint(
                            {"identifier": cohort_id, "traits": {}}
                        ),
                        "invariants": tuple(
                            item.model_copy(update={"evaluation": cohort})
                            for item in record.invariants
                        ),
                    }
                )
            )

        left = cohort_record(self.safe, "cohort-a")
        right = cohort_record(self.unsafe, "cohort-a")
        self.assertEqual(compare_experiments(left, right).status, "observed_divergence")
        self.assertIn(
            "context_mismatch",
            compare_experiments(
                left, right.model_copy(update={"identity_fingerprint": "f" * 64})
            ).reasons,
        )
        self.assertIn(
            "context_mismatch",
            compare_experiments(left, cohort_record(self.unsafe, "cohort-b")).reasons,
        )
        with self.assertRaises(ValidationError):
            ExperimentRecord.model_validate(
                self.safe.model_copy(
                    update={"cohort": IdentityEvaluation(cohort_id="cohort-a")}
                )
            )

    def test_same_outcomes_different_orders_have_no_observed_divergence(self):
        other = self.unsafe.model_copy(
            update={
                "execution": "completed",
                "code": "completed",
                "invariants": self.safe.invariants,
                "final_business_fingerprint": self.safe.final_business_fingerprint,
                "transitions": tuple(
                    item.model_copy(update={"observation": "unknown"})
                    for item in self.unsafe.transitions
                ),
            }
        )
        self.assertEqual(
            compare_experiments(self.safe, other).status, "no_observed_divergence"
        )

    def test_comparison_rejects_mismatched_context_workload_specs_and_baseline(self):
        for field, value, reason in (
            ("target_id", uuid4(), "context_mismatch"),
            ("scope_fingerprint", "f" * 64, "context_mismatch"),
            ("initial_state_id", self.safe.final_state_id, "selection_mismatch"),
            ("baseline_fingerprint", "f" * 64, "baseline_mismatch"),
            ("workload_fingerprint", "f" * 64, "workload_mismatch"),
            ("assertion_spec_fingerprint", "f" * 64, "assertion_spec_mismatch"),
            ("invariant_spec_fingerprint", "f" * 64, "invariant_spec_mismatch"),
            (
                "final_state_id",
                self.safe.initial_state_id,
                "final_configuration_mismatch",
            ),
        ):
            with self.subTest(field=field):
                result = compare_experiments(
                    self.safe, self.unsafe.model_copy(update={field: value})
                )
                self.assertEqual(result.status, "incomparable")
                self.assertIn(reason, result.reasons)

    def test_comparison_retains_http_only_divergence_without_latency_noise(self):
        other = self.unsafe.model_copy(
            update={
                "code": "http_failed",
                "invariants": self.safe.invariants,
                "final_business_fingerprint": self.safe.final_business_fingerprint,
                "http_results": (
                    self.safe.http_results[0].model_copy(
                        update={
                            "status": "assertion_failed",
                            "code": "assertions_failed",
                            "status_code": 201,
                            "failed_assertion_ids": ("status",),
                        }
                    ),
                ),
                "transitions": tuple(
                    item.model_copy(update={"observation": "unknown"})
                    for item in self.unsafe.transitions
                ),
            }
        )
        result = compare_experiments(self.safe, other)
        self.assertEqual(result.status, "observed_divergence")
        self.assertFalse(result.business_diverged)
        self.assertTrue(result.http_diverged)
        self.assertEqual(result.different_invariant_ids, ())
        latency_only = other.model_copy(
            update={
                "execution": "completed",
                "code": "completed",
                "http_results": (
                    self.safe.http_results[0].model_copy(
                        update={"duration_seconds": 999.0}
                    ),
                ),
            }
        )
        self.assertEqual(
            compare_experiments(self.safe, latency_only).status,
            "no_observed_divergence",
        )

    def test_comparison_rejects_missing_incomplete_and_unevaluable_evidence(self):
        for update, reason in (
            (
                {"baseline_verified": False, "baseline_fingerprint": None},
                "baseline_unverified",
            ),
            ({"workload_completed": False}, "incomplete_execution"),
            ({"program_completed": False}, "incomplete_execution"),
            ({"final_configuration_verified": False}, "final_configuration_unverified"),
            ({"final_business_fingerprint": None}, "incomplete_business_evidence"),
            (
                {
                    "invariants": (
                        combine_checks(
                            "integrity",
                            EnvironmentEvaluation(),
                            (unevaluable_check("ledger", "missing_field"),),
                        ),
                    )
                },
                "incomplete_business_evidence",
            ),
        ):
            result = compare_experiments(
                self.safe, self.unsafe.model_copy(update=update)
            )
            self.assertEqual(result.status, "incomparable")
            self.assertIn(reason, result.reasons)

    def test_same_order_same_record_and_different_change_sets_reject(self):
        self.assertIn(
            "same_experiment", compare_experiments(self.safe, self.safe).reasons
        )
        same_order = self.unsafe.model_copy(
            update={"transitions": self.safe.transitions}
        )
        self.assertIn(
            "same_transition_order", compare_experiments(self.safe, same_order).reasons
        )
        subset = self.unsafe.model_copy(
            update={"transitions": self.unsafe.transitions[:1]}
        )
        self.assertIn(
            "transition_set_mismatch", compare_experiments(self.safe, subset).reasons
        )

    def test_equal_http_workload_at_different_stage_is_incomparable(self):
        moved = self.unsafe.model_copy(
            update={
                "http_results": (
                    self.unsafe.http_results[0].model_copy(update={"sequence": 4}),
                ),
            }
        )
        self.assertIn(
            "workload_mismatch", compare_experiments(self.safe, moved).reasons
        )

    def test_http_summary_cannot_contradict_its_outcome(self):
        valid = self.safe.http_results[0]
        for update in (
            {"code": "request_timeout"},
            {"request_outcome": "unknown"},
            {"failed_assertion_ids": ("unexpected",)},
        ):
            with self.assertRaises(ValidationError):
                HttpEvidence.model_validate(valid.model_copy(update=update))

    def test_coverage_distinguishes_confirmed_from_business_checkpoint_labels(self):
        coverage = summarize_transition_coverage(self.graph, (self.safe, self.unsafe))
        self.assertEqual(coverage.denominator, 8)
        self.assertEqual(len(coverage.attempted_edge_ids), 4)
        self.assertEqual(len(coverage.confirmed_edge_ids), 4)
        self.assertEqual(coverage.passed_edge_ids, (self.safe.transitions[-1].edge_id,))
        self.assertEqual(
            coverage.failed_edge_ids, (self.unsafe.transitions[-1].edge_id,)
        )
        self.assertEqual(len(coverage.untested_edge_ids), 4)
        self.assertEqual(coverage.confirmed_percentage, 50.0)

    def test_uncertain_attempt_is_not_confirmed_or_passed(self):
        pending = self.unsafe.model_copy(
            update={
                "transitions": (
                    self.unsafe.transitions[0].model_copy(
                        update={"status": "uncertain"}
                    ),
                ),
                "program_completed": False,
                "workload_completed": False,
            }
        )
        coverage = summarize_transition_coverage(self.graph, (pending,))
        self.assertEqual(coverage.confirmed_edge_ids, ())
        self.assertEqual(coverage.passed_edge_ids, ())
        self.assertEqual(len(coverage.uncertain_edge_ids), 1)
        self.assertEqual(len(coverage.untested_edge_ids), 7)

    def test_coverage_rejects_mixed_context_duplicate_records_and_forged_edges(self):
        for records in (
            (self.safe, self.safe),
            (self.safe, self.unsafe.model_copy(update={"target_id": uuid4()})),
            (
                self.safe.model_copy(
                    update={
                        "transitions": (
                            self.safe.transitions[0].model_copy(update={"flag_id": 2}),
                        )
                    }
                ),
            ),
        ):
            with self.assertRaises(ValueError):
                summarize_transition_coverage(self.graph, records)

    def test_empty_denominator_is_null_not_one_hundred_percent(self):
        empty = build_state_graph(
            BooleanStateSpace((1, 2)), included_state_ids=frozenset()
        )
        result = summarize_transition_coverage(empty, ())
        self.assertEqual(result.denominator, 0)
        self.assertIsNone(result.confirmed_percentage)


class ExperimentHistoryTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory(prefix="vultur-history-"))
        self.path = Path(directory) / "recovery.sqlite3"
        self.snapshots = SnapshotStore(self.path)
        self.store = ExperimentHistoryStore(self.snapshots)
        self.safe, self.unsafe = example_record(), example_record(unsafe=True)

    def test_immutable_idempotent_save_and_reopen(self):
        self.assertEqual(self.store.save(self.safe), self.safe.experiment_id)
        self.store.save(self.safe)
        reopened = ExperimentHistoryStore(SnapshotStore(self.path))
        self.assertEqual(reopened.get(self.safe.experiment_id), self.safe)
        with self.assertRaises(ExperimentHistoryError) as caught:
            self.store.save(self.safe.model_copy(update={"scenario_id": "changed"}))
        self.assertEqual(caught.exception.code, "history_conflict")

    def test_keyset_pages_have_no_missing_or_duplicate_records(self):
        records = [
            example_record(experiment_id=UUID(int=number)) for number in (4, 1, 3, 2)
        ]
        for record in records:
            self.store.save(record)
        first = self.store.list(limit=2)
        second = self.store.list(limit=2, after=first.next_after)
        self.assertEqual(
            [record.experiment_id.int for record in (*first.records, *second.records)],
            [1, 2, 3, 4],
        )
        self.assertIsNone(second.next_after)
        self.assertEqual(self.store.list(after=UUID(int=10)).records, ())

    def test_invalid_selectors_and_missing_records_are_fixed(self):
        for identifier in (UUID(int=0), "private-input", 1):
            with self.assertRaises(ExperimentHistoryError) as caught:
                self.store.get(identifier)
            self.assertEqual(str(caught.exception), "invalid_history_selector")
        for limit in (True, 0, 51):
            with self.assertRaises(ExperimentHistoryError):
                self.store.list(limit=limit)
        with self.assertRaises(ExperimentHistoryError) as caught:
            self.store.get(uuid4())
        self.assertEqual(str(caught.exception), "experiment_not_found")

    def test_comparison_metadata_is_verified_persisted_and_retrieved(self):
        for record in (self.safe, self.unsafe):
            self.store.save(record)
        comparison = compare_experiments(self.safe, self.unsafe)
        self.store.save_comparison(comparison)
        self.assertEqual(
            self.store.get_comparison(comparison.comparison_id), comparison
        )
        with self.assertRaises(ExperimentHistoryError):
            self.store.save_comparison(
                comparison.model_copy(update={"business_diverged": False})
            )

    def test_history_capacity_and_failed_insert_are_atomic(self):
        self.store.save(self.safe)
        with patch("app.experiment_history.MAX_EXPERIMENTS", 1):
            with self.assertRaises(ExperimentHistoryError) as caught:
                self.store.save(self.unsafe)
        self.assertEqual(caught.exception.code, "history_capacity_exceeded")
        self.assertEqual(len(self.store.list().records), 1)

    def test_sql_update_delete_and_replace_guards(self):
        self.store.save(self.safe)
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT * FROM experiment_results_v1").fetchone()
            for sql, parameters in (
                ("UPDATE experiment_results_v1 SET checksum=?", ("f" * 64,)),
                ("DELETE FROM experiment_results_v1", ()),
                ("INSERT OR REPLACE INTO experiment_results_v1 VALUES (?,?,?)", row),
            ):
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(sql, parameters)
                db.rollback()
        self.assertEqual(self.store.get(self.safe.experiment_id), self.safe)

    def test_corrupted_payload_fails_closed(self):
        self.store.save(self.safe)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("DROP TRIGGER experiment_results_v1_no_update")
            db.execute("UPDATE experiment_results_v1 SET checksum=?", ("f" * 64,))
            db.commit()
        with self.assertRaises(ExperimentHistoryError) as caught:
            self.store.get(self.safe.experiment_id)
        self.assertEqual(str(caught.exception), "history_corrupt")


if __name__ == "__main__":
    unittest.main()
