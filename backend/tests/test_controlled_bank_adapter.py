"""Real temporary Bank storage behind controlled runner/F31 contracts."""

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from app.controlled_bank_adapter import ControlledBankAdapter, ControlledBankFlag
from app.restoration_contracts import RestorationAdapterError, RestorationChange
from app.runner_contracts import RunnerChange
from app.safety_models import EnvironmentScope
from app.scenario_bank_fixtures import BANK_FLAG_NAMES
from app.scenario_baseline import ScenarioTarget
from app.snapshot_models import SnapshotValue
from app.target_registry import TargetRegistry
from app.targets import TargetRegistration


class ControlledBankAdapterTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[2]
        self.enterContext(patch("sys.path", [str(root / "sandbox-app"), *sys.path]))
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("No network"))
        )
        from bank_sandbox.store import BankStore

        temporary = self.enterContext(TemporaryDirectory(prefix="vultur-adapter-"))
        self.store = BankStore(Path(temporary) / "bank.sqlite3")
        self.registry = TargetRegistry()
        registered = self.registry.register(
            TargetRegistration(
                name="Bank",
                base_url="http://127.0.0.1:8003",
                reset={"path": "/reset"},
                observation={"path": "/observe"},
            )
        )
        self.target = ScenarioTarget(
            target_id=registered.id, registration=registered.registration
        )
        self.scope = EnvironmentScope(
            instance_id=uuid4(),
            instance_url="http://127.0.0.1:8000",
            project_id=1,
            environment_id=1,
        )
        self.flags = tuple(
            ControlledBankFlag(name=name, feature_id=i, feature_state_id=i + 100)
            for i, name in enumerate(BANK_FLAG_NAMES, 1)
        )
        self.dependencies = dict(
            store=self.store,
            registry=self.registry,
            target=self.target,
            scope=self.scope,
            flags=self.flags,
        )
        self.adapter = ControlledBankAdapter(**self.dependencies)

    def change(self, identifier=1, before=False, after=True):
        return RunnerChange(
            feature_state_id=identifier + 100,
            change={
                "flag_id": identifier,
                "previous_value": before,
                "new_value": after,
            },
        )

    def restore(self, **updates):
        return RestorationChange(
            **(
                dict(
                    feature_id=1,
                    feature_state_id=101,
                    field_name="enabled",
                    expected_current=SnapshotValue(kind="boolean", value=True),
                    desired_original=SnapshotValue(kind="boolean", value=False),
                )
                | updates
            )
        )

    def assert_code(self, expected, function, *args):
        with self.assertRaises(RestorationAdapterError) as caught:
            function(*args)
        self.assertEqual(caught.exception.code, expected)

    def test_fresh_canonical_reads_and_forward_restore(self):
        started = datetime.now(timezone.utc)
        initial = self.adapter.read(self.scope, self.target.target_id, (2, 1))
        self.assertEqual(tuple(f.feature_id for f in initial.features), (1, 2))
        self.assertTrue(all(f.remote_value.kind == "null" for f in initial.features))
        self.assertLessEqual(started, initial.observed_at)
        self.adapter.apply_change(self.scope, self.target.target_id, self.change())
        self.assertTrue(
            self.adapter.read(self.scope, self.target.target_id, (1,))
            .features[0]
            .enabled
        )
        self.adapter.compare_and_set(self.scope, self.target.target_id, self.restore())
        self.assertFalse(
            self.adapter.read(self.scope, self.target.target_id, (1,))
            .features[0]
            .enabled
        )
        self.assertFalse(initial.features[0].enabled)

    def test_binding_rejects_wrong_scope_target_and_registry_restart(self):
        before = self.store.observe()
        for scope, target in (
            (self.scope, uuid4()),
            (
                self.scope.model_copy(update={"environment_id": 2}),
                self.target.target_id,
            ),
            (self.scope.model_copy(update={"project_id": True}), self.target.target_id),
        ):
            self.assert_code(
                "adapter_unavailable",
                self.adapter.apply_change,
                scope,
                target,
                self.change(),
            )
        with patch.object(
            self.registry, "get", side_effect=ValueError("lost registry")
        ):
            self.assert_code(
                "adapter_unavailable",
                self.adapter.read,
                self.scope,
                self.target.target_id,
                (1,),
            )
        self.assertEqual(self.store.observe(), before)

    def test_constructor_rejects_incomplete_duplicate_and_bypass_mappings(self):
        for flags in (
            self.flags[:-1],
            list(self.flags),
            (self.flags[0], *self.flags[:-1]),
            (
                self.flags[0].model_copy(update={"feature_state_id": 102}),
                *self.flags[1:],
            ),
            (self.flags[0].model_copy(update={"feature_id": True}), *self.flags[1:]),
        ):
            with self.assertRaises(RestorationAdapterError):
                ControlledBankAdapter(**(self.dependencies | {"flags": flags}))

    def test_read_selections_are_bounded_and_strict(self):
        for selection in ((), (1, 1), (True,), (99,), [1], iter([1]), tuple(range(7))):
            self.assert_code(
                "adapter_unavailable",
                self.adapter.read,
                self.scope,
                self.target.target_id,
                selection,
            )
        with patch.object(
            self.store, "observe", return_value={"flags": {"unexpected": True}}
        ):
            self.assert_code(
                "adapter_unavailable",
                self.adapter.read,
                self.scope,
                self.target.target_id,
                (1,),
            )

    def test_conflicts_and_unsupported_remote_write_have_no_effect(self):
        before = self.store.observe()
        self.assert_code(
            "configuration_conflict",
            self.adapter.apply_change,
            self.scope,
            self.target.target_id,
            self.change().model_copy(update={"feature_state_id": 999}),
        )
        self.assert_code(
            "configuration_conflict",
            self.adapter.apply_change,
            self.scope,
            self.target.target_id,
            self.change(before=True, after=False),
        )
        self.assert_code(
            "conditional_write_unsupported",
            self.adapter.compare_and_set,
            self.scope,
            self.target.target_id,
            self.restore(field_name="remote_value"),
        )
        self.assertEqual(self.store.observe(), before)

    def test_failed_write_is_unknown_redacted_and_not_retried(self):
        with patch.object(
            self.store,
            "compare_and_set_flag",
            side_effect=RuntimeError("private detail"),
        ) as write:
            with self.assertRaises(RestorationAdapterError) as caught:
                self.adapter.apply_change(
                    self.scope, self.target.target_id, self.change()
                )
        self.assertEqual(str(caught.exception), "outcome_unknown")
        self.assertEqual(write.call_count, 1)

    def test_bypass_change_revalidation(self):
        invalid = self.restore().model_copy(
            update={
                "expected_current": SnapshotValue.model_construct(
                    kind="boolean", value=1
                ),
            }
        )
        self.assert_code(
            "adapter_unavailable",
            self.adapter.compare_and_set,
            self.scope,
            self.target.target_id,
            invalid,
        )
        self.assert_code(
            "adapter_unavailable",
            self.adapter.apply_change,
            self.scope,
            self.target.target_id,
            self.change().model_copy(update={"feature_state_id": True}),
        )

    def test_matched_histories_use_real_adapter_and_preserve_defect(self):
        from bank_sandbox.models import Transfer

        outcomes = []
        for order in ((2, 1, 3, 4, 5, 6), (1, 2, 3, 4, 5, 6)):
            # Test-only setup reset, not an example of runner authorization.
            self.store.reset()
            for identifier in order:
                self.adapter.apply_change(
                    self.scope, self.target.target_id, self.change(identifier)
                )
            self.store.transfer(
                Transfer(
                    source="alice",
                    destination="bob",
                    amount_cents=1000,
                    idempotency_key="matched",
                )
            )
            outcomes.append(self.store.observe())
        self.assertEqual(outcomes[0]["flags"], outcomes[1]["flags"])
        self.assertEqual(
            [sum(row["delta"] for row in outcome["ledger"]) for outcome in outcomes],
            [0, 1000],
        )


if __name__ == "__main__":
    unittest.main()
